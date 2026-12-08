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
  functie 6    streamer: payload[0] = commando
  0x10 begin   u8 type, u32 grootte, u32 crc32 (0 = geen controle), 2 bytes vulling
  0x11 data    3 bytes vulling, daarna beeldbytes
  Een beeld = metadata (versie 10, 148 bytes) gevolgd door width*height*bpp pixels.
  Metadata: u8 versie, u16 breedte, u16 hoogte, u8 bytes per pixel, u8 formaat, u8 beeldteller, ...

De ontvanger bewaart alleen het laatste beeld. Het draait in een eigen thread en raakt de
radioverbinding, de 3D-weergave en de vluchtbesturing nooit aan.
"""

import binascii
import io
import socket
import struct
import threading
import time

import numpy as np
from PIL import Image

PORT = 5000
METADATA_VERSION = 10
METADATA_SIZE = 148           # bytes, StreamerMetadata v10 (zonder padding)
FUNCTION_STREAMER = 0x06
CMD_BEGIN, CMD_DATA = 0x10, 0x11
MAX_PAYLOAD = 4092            # grootste CPX-pakket (zelfde grens als de viewer)
JPEG_MAX_FPS = 25             # het paneel krijgt hoogstens zoveel beelden per seconde
STALE = 2.0                   # s: een beeld dat ouder is telt voor scripts niet meer mee
BACKOFF = (2, 4, 8, 15, 30)   # s, oplopende wachttijd tussen verbindpogingen


class NanoCamera:
    """Optioneel camerabeeld. Standaard uit; configure() zet het aan of uit en stelt het IP-adres in."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._stop = threading.Event()
        self.enabled = False
        self.host = "192.168.4.1"
        self.state = "off"        # off, connecting, connected, no_deck
        self.note = ""
        self.frame = None         # laatste beeld als numpy-array (hoogte, breedte), uint8, grijs
        self.jpeg = None
        self.seq = 0
        self.stamp = 0.0
        self.fps = 0.0
        self.missed = 0
        self._last_id = None
        self._last_jpeg = 0.0

    # ------------------------------------------------------------ beheer

    def configure(self, enabled, host):
        host = (host or "").strip() or "192.168.4.1"
        with self._lock:
            changed = enabled != self.enabled or host != self.host
            self.enabled, self.host = bool(enabled), host
        if not changed:
            return
        self._halt()
        if enabled:
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._run, args=(self._stop, host), daemon=True,
                                            name="aideck-camera")
            self._thread.start()
        else:
            self.state, self.note = "off", ""

    def stop(self):
        self._halt()

    def _halt(self):
        self._stop.set()
        self._thread = None
        with self._lock:
            self.frame = self.jpeg = None
            self.fps, self.missed, self._last_id = 0.0, 0, None

    def status(self):
        return {"beta": True, "enabled": self.enabled, "host": self.host, "state": self.state, "note": self.note,
                "fps": round(self.fps, 1), "missed": self.missed, "seq": self.seq,
                "size": list(self.frame.shape[::-1]) if self.frame is not None else None}

    def latest(self):
        """(numpy-array, teller) van het laatste beeld, of (None, 0) als er geen recent beeld is."""
        with self._lock:
            if self.frame is None or time.time() - self.stamp > STALE:
                return None, 0
            return self.frame, self.seq

    # ------------------------------------------------------------ ontvangen (eigen thread)

    def _run(self, stop, host):
        tries = 0
        while not stop.is_set():
            self.state, self.note = "connecting", ""
            try:
                with socket.create_connection((host, PORT), timeout=3) as s:
                    s.settimeout(5)
                    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    self.state = "connected"
                    got = self._receive(s, stop)
                    tries = 0 if got else tries
            except OSError:
                pass
            if stop.is_set():
                break
            self.state, self.fps = "no_deck", 0.0
            self.note = "Geen AI deck verbinding"
            wait = BACKOFF[min(tries, len(BACKOFF) - 1)]
            tries += 1
            stop.wait(wait)

    def _receive(self, s, stop):
        """Leest tot de verbinding wegvalt. Geeft True als er minstens één beeld is binnengekomen."""
        buf = bytearray()
        frame, size, crc, got = None, 0, 0, False
        times = []
        while not stop.is_set():
            chunk = s.recv(65536)
            if not chunk:
                return got
            buf += chunk
            while len(buf) >= 4:
                length = struct.unpack_from("<H", buf)[0]
                if length > MAX_PAYLOAD:
                    return got                       # niet te volgen: opnieuw verbinden
                if len(buf) < 4 + length:
                    break
                function = buf[3] & 0x3F
                payload = bytes(buf[4:4 + length])
                del buf[:4 + length]
                if function != FUNCTION_STREAMER or not payload:
                    continue
                if payload[0] == CMD_BEGIN and len(payload) >= 11:
                    _, size, crc = struct.unpack_from("<BII", payload, 1)
                    frame = bytearray()
                elif payload[0] == CMD_DATA and frame is not None:
                    frame += payload[4:]
                    if len(frame) >= size:
                        data, frame = bytes(frame[:size]), None
                        if crc and binascii.crc32(data) != crc:
                            continue                 # beschadigd beeld: weggooien
                        if self._publish(data):
                            got = True
                            now = time.time()
                            times = [t for t in times if now - t < 2.0] + [now]
                            self.fps = (len(times) - 1) / max(now - times[0], 0.5) if len(times) > 1 else 0.0
        return got

    def _publish(self, data):
        if len(data) < 8 or data[0] != METADATA_VERSION:
            self.note = "Onbekende versie van het beeldformaat"
            return False
        w, h, bpp = struct.unpack_from("<HHB", data, 1)
        fid = data[7]
        if bpp != 1 or w * h == 0 or len(data) < METADATA_SIZE + w * h:
            self.note = "Beeldformaat wordt niet ondersteund"
            return False
        pixels = np.frombuffer(data, dtype=np.uint8, count=w * h, offset=METADATA_SIZE).reshape(h, w)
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
            if jpeg:
                self.jpeg = jpeg
        return True
