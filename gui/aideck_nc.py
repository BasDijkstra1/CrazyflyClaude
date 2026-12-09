"""
BETA: camerabeeld van het AI-deck (NanoCockpit) via wifi.

Het AI-deck maakt zelf het wifi-netwerk "aideck-nanocockpit" (standaard IP 192.168.4.1, poort 5000,
zonder internet). De drone blijft gewoon via de Crazyradio gaan; het beeld komt los daarvan binnen.

Dit is een minimale ontvanger voor het NanoCockpit-streamerprotocol (CPX over TCP), nagebouwd naar
aideck_cpx_streamer van Bitcraze / IDSIA (aideck-gap8-examples/nanocockpit/client). Die viewer wil
Python 3.14, dit bestand niet. Alleen het protocol is overgenomen, geen code. De bronbestanden staan
onder Apache-2.0 (pyproject.toml van de viewer); zie README, sectie "AI deck (beta)".

Protocol (alles little-endian):
  TCP-pakket   u16 lengte van de payload, 2 bytes CPX-kop (byte 1, bit 0-5 = functie), payload
  UDP-pakket   u16 volgnummer, 2 bytes CPX-kop, payload (de viewer luistert ook op UDP, op dezelfde
               lokale poort als de TCP-verbinding; zo doen wij het ook)
  functie 6    streamer: payload[0] = commando
  0x10 begin   u8 type, u32 grootte, u32 crc32 (0 = geen controle), 2 bytes vulling, en DAN al het
               eerste stuk beeldbytes in hetzelfde pakket (dit stuk ging in versie 1 verloren)
  0x11 data    3 bytes vulling, daarna beeldbytes
  Een beeld = metadata (versie 10, 148 bytes) gevolgd door width*height*bpp pixels.
  Metadata: u8 versie, u16 breedte, u16 hoogte, u8 bytes per pixel, u8 formaat, u8 beeldteller, ...

De ontvanger bewaart alleen het laatste beeld. Het draait in een eigen thread en raakt de
radioverbinding, de 3D-weergave en de vluchtbesturing nooit aan.
"""

import binascii
import io
import os
import socket
import struct
import threading
import time

import numpy as np
from PIL import Image

import config
from gui.aideck_wifi import WifiManager

PORT = 5000
METADATA_VERSION = 10
METADATA_SIZE = 148           # bytes, StreamerMetadata v10 (zonder padding)
FUNCTION_STREAMER = 0x06
CMD_BEGIN, CMD_DATA = 0x10, 0x11
TYPE_IMAGE = 0x01
BEGIN_SIZE, DATA_SIZE = 12, 4  # kop van een begin- en een datapakket (commando + vulling)
MAX_PAYLOAD = 4092 - 4        # grootste CPX-pakket min de kop (zelfde grens als de viewer)
JPEG_MAX_FPS = 25             # het paneel krijgt hoogstens zoveel beelden per seconde
STALE = 2.0                   # s: een beeld dat ouder is telt voor scripts niet meer mee
NO_FRAMES_AFTER = 5.0         # s verbonden zonder beeld: melden
STUCK_AFTER = 10.0            # s verbonden zonder beeld: de verbinding is vastgelopen, helemaal sluiten en opnieuw maken
SILENT_RECONNECT = 6.0        # s zonder een enkele byte nadat er beeld was: het deck is weg (een stroom stuurt de hele tijd)
FIRST_RETRY = 3.0             # s, eerste poging na een sluiting: het deck kan nog aan het opstarten zijn (wifi eerder klaar dan de GAP8)
BACKOFF = (5, 10, 20, 30)     # s, daarna oplopende wachttijden (het deck heeft tijd nodig om een oude verbinding los te laten)
KEEPALIVE = (("TCP_KEEPIDLE", 3), ("TCP_KEEPINTVL", 2), ("TCP_KEEPCNT", 3))   # een weggevallen deck valt na ~9 s op


# ------------------------------------------------------------ protocol (ook gebruikt door tools/aideck_probe.py)

def tcp_packets(buf):
    """Haalt complete CPX-pakketten uit bytearray buf (en verwijdert ze). Geeft [(functie, payload)].
    Gooit ValueError als de lengte niet klopt: dan loopt de stream niet in de maat."""
    out = []
    while len(buf) >= 4:
        length = struct.unpack_from("<H", buf)[0]
        if length > MAX_PAYLOAD:
            raise ValueError(f"pakketlengte {length} is te groot (max {MAX_PAYLOAD}); eerste bytes {bytes(buf[:16]).hex(' ')}")
        if len(buf) < 4 + length:
            break
        out.append((buf[3] & 0x3F, bytes(buf[4:4 + length])))
        del buf[:4 + length]
    return out


def udp_packet(data):
    """Een UDP-datagram (volgnummer, CPX-kop, payload): (functie, payload), of None als het te kort is."""
    return (data[3] & 0x3F, data[4:]) if len(data) >= 4 else None


class Assembler:
    """Zet streamer-pakketten (begin + data) weer in hele buffers, zoals StreamerClient.receive() in de viewer."""

    def __init__(self):
        self.reset()
        self.packets = 0
        self.first_bad = ""       # beschrijving van het eerste pakket dat niet te volgen was
        self.sizes = []           # lengtes van de eerste pakketten (voor de diagnose)

    def reset(self):
        self.expect = CMD_BEGIN
        self.buf = None
        self.size = self.crc = self.type = 0

    def _bad(self, why, payload):
        if not self.first_bad:
            self.first_bad = f"{why}: {len(payload)} bytes, begin {payload[:16].hex(' ')}"

    def push(self, function, payload):
        """Voert een pakket in. Geeft de complete buffer (bytes) als er een af is, anders None."""
        self.packets += 1
        if len(self.sizes) < 10:
            self.sizes.append(len(payload))
        if function != FUNCTION_STREAMER:
            return None
        if not payload:
            self._bad("leeg streamer-pakket", payload)
            return None
        cmd = payload[0]
        if cmd != self.expect:
            self.reset()                              # zoals de viewer: terug naar wachten op begin
        if cmd != self.expect:
            self._bad(f"commando 0x{cmd:02x} terwijl begin (0x10) verwacht werd", payload)
            return None
        if cmd == CMD_BEGIN:
            if len(payload) < BEGIN_SIZE:
                self._bad("beginpakket te kort", payload)
                return None
            self.type, self.size, self.crc = struct.unpack_from("<BII", payload, 1)
            self.buf = bytearray(payload[BEGIN_SIZE:])
            self.expect = CMD_DATA
        else:
            if len(payload) < DATA_SIZE:
                self._bad("datapakket te kort", payload)
                return None
            self.buf += payload[DATA_SIZE:]
        if len(self.buf) < self.size:
            return None
        data, kind, crc = bytes(self.buf[:self.size]), self.type, self.crc
        self.reset()
        if crc and binascii.crc32(data) != crc:
            self._bad(f"crc32 klopt niet (verwacht {crc:#x})", data)
            return None
        return data if kind == TYPE_IMAGE else None   # andere typen (bijv. antwoorden) overslaan


def decode_frame(data):
    """Metadata + pixels -> (numpy-array hoogte x breedte, beeldteller). Gooit ValueError bij een vreemd formaat."""
    if len(data) < 8 or data[0] != METADATA_VERSION:
        raise ValueError(f"onbekende metadata-versie {data[0] if data else None} (verwacht {METADATA_VERSION})")
    w, h, bpp = struct.unpack_from("<HHB", data, 1)
    if bpp != 1 or w * h == 0 or len(data) < METADATA_SIZE + w * h:
        raise ValueError(f"beeldformaat {w}x{h} met {bpp} byte(s) per pixel en {len(data)} bytes wordt niet ondersteund")
    return np.frombuffer(data, dtype=np.uint8, count=w * h, offset=METADATA_SIZE).reshape(h, w), data[7]


def close_socket(s):
    """Netjes afsluiten (shutdown en close): een half-open verbinding (FIN-WAIT) blokkeert het deck voor de volgende."""
    if s is None:
        return
    try:
        s.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    try:
        s.close()
    except OSError:
        pass


# ------------------------------------------------------------ de camera

class NanoCamera:
    """Optioneel camerabeeld. Standaard uit; configure() zet het aan of uit en stelt het IP-adres in."""

    def __init__(self, log_fn=None):
        self._lock = threading.Lock()
        self._trans = threading.Lock()   # één omschakeling tegelijk (stoppen, wifi terugzetten, starten)
        self._gen = 0                    # telt de verzoeken aan/uit: een oud verzoek start niets meer
        self._thread = None
        self._stop = threading.Event()
        self._log = log_fn or (lambda text, level="info": None)
        self.enabled = False
        self.wifi_auto = True     # BETA: zelf met het wifi van het deck verbinden (alleen Linux)
        self.wifi = WifiManager(log=lambda text, level="info": self._log(text, level),
                                state_path=os.path.join(config.DATA_DIR, "aideck_wifi_vorige.json"))
        self.host, self.port = "192.168.4.1", PORT
        self.state = "off"        # off, connecting, linked (verbonden, nog geen beeld), connected, no_deck
        self.note = ""
        self.frame = None         # laatste beeld als numpy-array (hoogte, breedte), uint8, grijs
        self.jpeg = None
        self.seq = 0
        self.stamp = 0.0
        self.fps = 0.0
        self.missed = 0
        self.rx = {"tcp": 0, "udp": 0}
        self.total_frames = 0
        self._last_id = None
        self._last_jpeg = 0.0

    # ------------------------------------------------------------ beheer

    def configure(self, enabled, host, port=PORT, wifi_auto=None):
        """
        Aan of uit. Komt altijd meteen terug: de status verandert direct, het sluiten van de verbinding en het
        terugzetten van de wifi (nmcli kan lang duren) gebeuren op de achtergrond in _finish.
        """
        host = (host or "").strip() or "192.168.4.1"
        with self._lock:
            if wifi_auto is not None:
                self.wifi_auto = bool(wifi_auto)
            changed = (enabled, host, port) != (self.enabled, self.host, self.port)
            self.enabled, self.host, self.port = bool(enabled), host, int(port)
        if changed or (not enabled and self.wifi.pending):   # ook Uit als er nog wifi terug moet (bijv. na een herstart)
            self._transition(bool(enabled), host, int(port))

    def _transition(self, enabled, host, port):
        self._gen += 1
        old_stop, old_thread = self._stop, self._thread
        old_stop.set()
        self._thread = None
        self._clear()
        if enabled:
            self._set("connecting", "Verbinden met het AI deck…")
        else:
            self._set("off", "")
        threading.Thread(target=self._finish, args=(self._gen, enabled, host, port, old_thread), daemon=True,
                         name="aideck-transition").start()

    def _finish(self, gen, enabled, host, port, old_thread):
        with self._trans:
            if old_thread is not None:
                old_thread.join(10)
                self._log("Verbinding met het AI deck gesloten" if not old_thread.is_alive() else
                          "AI deck: de ontvanger stopt niet op tijd (nog bezig met sluiten)",
                          "info" if not old_thread.is_alive() else "warn")
            if gen != self._gen:
                return                     # er kwam een nieuw verzoek: dat doet de rest
            if enabled:
                self._stop = threading.Event()
                self._thread = threading.Thread(target=self._run, args=(self._stop, host, port), daemon=True,
                                                name="aideck-camera")
                self._thread.start()
            else:
                self.wifi.restore()

    def stop(self):
        """Alles dicht (ontvanger, TCP, UDP) en het eigen wifi terug. Ook voor het stoppen van de service."""
        self.enabled = False
        self._gen += 1
        self._halt()
        self._set("off", "")
        self.wifi.restore()

    def _set(self, state, note):
        """Zet de status en schrijft elke wijziging van de status in het logboek."""
        if not self.enabled and state != "off":
            return                         # een ontvanger die nog afsluit mag "uit" niet overschrijven
        if state != self.state:
            self._log({"off": "AI deck: camera uit", "connecting": f"AI deck: verbinden met {self.host}:{self.port}",
                       "linked": "AI deck: verbonden, wacht op beeld", "connected": "AI deck: beeld ontvangen",
                       "no_deck": "AI deck: geen verbinding"}[state], "warn" if state == "no_deck" else "info")
        self.state, self.note = state, note

    def _clear(self):
        with self._lock:
            self.frame = self.jpeg = None
            self.fps, self.missed, self._last_id, self.total_frames = 0.0, 0, None, 0
            self.rx = {"tcp": 0, "udp": 0}

    def _halt(self):
        """Stopt de ontvanger en wacht tot de verbinding echt dicht is (alleen voor stop(): die mag wachten)."""
        self._stop.set()
        t, self._thread = self._thread, None
        if t is not None and t is not threading.current_thread():
            t.join(8)
            self._log("Verbinding met het AI deck gesloten" if not t.is_alive() else
                      "AI deck: de ontvanger stopt niet op tijd (nog bezig met sluiten)",
                      "info" if not t.is_alive() else "warn")
        self._clear()

    def status(self):
        return {"beta": True, "enabled": self.enabled, "host": self.host, "port": self.port, "state": self.state,
                "note": self.note, "wifi_note": self.wifi.note, "no_internet": self.wifi.no_internet, "fps": round(self.fps, 1), "missed": self.missed, "seq": self.seq,
                "bytes": self.rx["tcp"] + self.rx["udp"],
                "size": list(self.frame.shape[::-1]) if self.frame is not None else None}

    def latest(self):
        """(numpy-array, teller) van het laatste beeld, of (None, 0) als er geen recent beeld is."""
        with self._lock:
            if not self.enabled or self.frame is None or time.time() - self.stamp > STALE:
                return None, 0
            return self.frame, self.seq

    # ------------------------------------------------------------ ontvangen (eigen thread)

    def _run(self, stop, host, port):
        if self.wifi_auto and self.wifi.linux:
            self._set("connecting", "Wifi van het AI deck verbinden…")
            self.wifi.join(stop)     # mislukt het, dan staat de reden in wifi.note en proberen we toch (handmatig verbinden)
        fails = attempt = 0
        while not stop.is_set():
            attempt += 1
            self._set("connecting", "Verbinden met het AI deck…")
            self._log(f"AI deck: poging {attempt} naar {host}:{port}")
            got = False
            s = None
            try:
                s = socket.create_connection((host, port), timeout=3)
            except OSError as e:
                self._log(f"AI deck: poging {attempt} mislukt ({e})", "warn")
            else:
                try:
                    got = self._session(s, stop, host, port)
                finally:
                    close_socket(s)     # altijd dicht voor de volgende poging: nooit twee verbindingen tegelijk
            if stop.is_set():
                break
            self.fps = 0.0
            self._set("no_deck", "Geen AI deck verbinding" if not got else "Verbinding met het AI deck weggevallen")
            fails = 0 if got else fails + 1
            # na een sluiting snel nog eens (het deck kan nog opstarten), daarna oplopend
            wait = FIRST_RETRY if fails <= 1 else BACKOFF[min(fails - 2, len(BACKOFF) - 1)]
            self._log(f"AI deck: opnieuw verbinden over {wait:.0f} s", "info")
            stop.wait(wait)

    def _session(self, s, stop, host, port):
        """Eén verbinding. Geeft True als er minstens één beeld is binnengekomen."""
        for opt, val in ((socket.SOL_SOCKET, socket.SO_KEEPALIVE), (socket.IPPROTO_TCP, socket.TCP_NODELAY)):
            s.setsockopt(opt, val, 1)
        for name, val in KEEPALIVE:       # alleen op Linux aanwezig; elders blijven de standaardwaarden
            if hasattr(socket, name):
                try:
                    s.setsockopt(socket.IPPROTO_TCP, getattr(socket, name), val)
                except OSError:
                    pass
        s.settimeout(0.5)
        self._set("linked", "Verbonden met het AI deck, wachten op beeld…")
        tcp_asm, udp_asm = Assembler(), Assembler()
        self._log(f"AI deck: TCP-verbinding met {host}:{port} is open")
        udp = self._open_udp(s, host, port, udp_asm, stop)
        t0 = last_rx = time.time()
        times, frames, warned = [], 0, False
        buf = bytearray()
        try:
            while not stop.is_set():
                now = time.time()
                try:
                    chunk = s.recv(65536)
                except socket.timeout:
                    chunk = None
                except OSError as e:
                    self._log(f"AI deck: verbinding verbroken ({e})", "warn")
                    break
                if chunk == b"":
                    self._log("AI deck: de deck heeft de verbinding gesloten", "warn")
                    break
                if chunk:
                    last_rx = now
                    self.rx["tcp"] += len(chunk)
                    buf += chunk
                    try:
                        packets = tcp_packets(buf)
                    except ValueError as e:
                        tcp_asm._bad(str(e), b"")
                        break                        # niet te volgen: opnieuw verbinden
                    for function, payload in packets:
                        data = tcp_asm.push(function, payload)
                        if data is not None and self._publish(data):
                            frames += 1
                            times = [x for x in times if now - x < 2.0] + [now]
                            self.fps = (len(times) - 1) / max(now - times[0], 0.5) if len(times) > 1 else 0.0
                if self.total_frames and self.state == "linked":
                    self._set("connected", "")
                if not frames and not warned and now - t0 > NO_FRAMES_AFTER:
                    warned = True
                    self.note = "Verbonden met het AI deck, maar geen beeld ontvangen"
                    self._log(f"AI deck: verbonden maar na {NO_FRAMES_AFTER:.0f} s geen beeld. Bytes TCP {self.rx['tcp']}, "
                              f"UDP {self.rx['udp']}, pakketten {tcp_asm.packets}. "
                              f"Eerste mislukte pakket: {tcp_asm.first_bad or udp_asm.first_bad or 'geen (er kwam niets bruikbaars)'}. "
                              f"Probeer: python tools/aideck_probe.py", "warn")
                if not frames and now - t0 > STUCK_AFTER:
                    self._log(f"AI deck: verbonden maar na {STUCK_AFTER:.0f} s nog geen beeld: de verbinding is "
                              "vastgelopen, wordt helemaal gesloten en opnieuw gemaakt", "warn")
                    break
                if frames and now - last_rx > SILENT_RECONNECT:   # zonder beeld geldt STUCK_AFTER hierboven
                    self._log(f"AI deck: {SILENT_RECONNECT:.0f} s geen data, verbinding wordt gesloten en opnieuw gemaakt", "warn")
                    break
        finally:
            close_socket(udp)
        if frames:
            self._log(f"AI deck: verbinding voorbij, {frames} beelden ontvangen")
        return frames > 0

    def _open_udp(self, tcp, host, port, asm, stop):
        """De viewer luistert ook op UDP, op dezelfde lokale poort als de TCP-verbinding."""
        try:
            u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            u.bind(("0.0.0.0", tcp.getsockname()[1]))
            u.connect((host, port))
            u.settimeout(0.5)
        except OSError:
            return None
        threading.Thread(target=self._udp_loop, args=(u, asm, stop), daemon=True, name="aideck-udp").start()
        return u

    def _udp_loop(self, u, asm, stop):
        while not stop.is_set():
            try:
                d = u.recv(4096)
            except socket.timeout:
                continue
            except OSError:
                return
            self.rx["udp"] += len(d)
            p = udp_packet(d)
            if p:
                data = asm.push(*p)
                if data is not None:
                    self._publish(data)

    def _publish(self, data):
        try:
            pixels, fid = decode_frame(data)
        except ValueError as e:
            self.note = "Beeldformaat wordt niet ondersteund"
            self._log(f"AI deck: {e}", "warn")
            return False
        if self._last_id is not None:
            gap = (fid - self._last_id - 1) & 0xFF
            if 0 < gap < 128:
                self.missed += gap
        self._last_id = fid
        now = time.time()
        jpeg = None
        if now - self._last_jpeg >= 1.0 / JPEG_MAX_FPS:
            out = io.BytesIO()
            Image.fromarray(pixels).save(out, format="JPEG", quality=80)
            jpeg, self._last_jpeg = out.getvalue(), now
        with self._lock:
            self.frame, self.stamp = pixels, now
            self.seq += 1
            self.total_frames += 1
            if jpeg:
                self.jpeg = jpeg
        return True


shared = NanoCamera()   # één ontvanger voor het hele paneel: het deck praat met één client tegelijk
