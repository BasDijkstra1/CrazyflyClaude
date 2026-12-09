"""
BETA: beeldbronnen voor tools/gesture_probe.py. Geen opslag van beelden.

DeckSource leest het camerabeeld van het AI deck met de bestaande NanoCockpit-ontvanger uit gui/aideck_nc.py
(tcp_packets, udp_packet, Assembler, decode_frame, close_socket; die worden alleen gebruikt, niet gewijzigd).
Het deck laat maar één verbinding tegelijk toe. Dit script wisselt geen wifi.
"""

import os
import select
import socket
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gui.aideck_nc import Assembler, PORT, close_socket, decode_frame, tcp_packets, udp_packet   # noqa: E402

DECK_HINT = ("Het deck laat maar één verbinding tegelijk toe: zet de camera in de app uit (knop Uit) en sluit andere "
             "kijkers. Controleer dat de pc op de wifi van het deck zit (aideck-nanocockpit, IP 192.168.4.x) en dat de drone aanstaat.")


class SourceError(Exception):
    """Een bron werkt niet; de tekst zegt wat de gebruiker moet doen."""


def gray_to_rgb(gray, scale=1.0):
    """Grijs beeld (h x w) -> 3 kanalen (h' x w' x 3), eventueel vergroot (scale >= 1). Voor MediaPipe."""
    a = np.asarray(gray)
    if a.ndim == 3:
        a = a[:, :, 0]
    if scale and scale != 1.0:
        import cv2
        a = cv2.resize(a, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    return np.ascontiguousarray(np.stack([a, a, a], axis=-1), dtype=np.uint8)


class DeckSource:
    """Leest frames van het deck (TCP, en UDP als het deck daar naartoe stuurt). read() geeft het nieuwste grijze beeld."""

    def __init__(self, host="192.168.4.1", port=PORT, first_frame_timeout=10.0, silent_timeout=5.0):
        self.host, self.port = host, port
        self.first_frame_timeout, self.silent_timeout = first_frame_timeout, silent_timeout
        self.s = self.u = None
        self.buf = bytearray()
        self.tcp_asm, self.udp_asm = Assembler(), Assembler()
        self.t0 = self.last_frame = self.last_rx = time.monotonic()
        self.frames = 0

    def open(self):
        try:
            self.s = socket.create_connection((self.host, self.port), timeout=4)
        except OSError as e:
            raise SourceError(f"geen verbinding met het AI deck op {self.host}:{self.port} ({e}). {DECK_HINT}")
        self.s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try:      # het deck kan ook per UDP naar dezelfde lokale poort sturen, net als in de app
            self.u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.u.bind(("0.0.0.0", self.s.getsockname()[1]))
            self.u.connect((self.host, self.port))
        except OSError:
            self.u = None
        self.t0 = self.last_frame = self.last_rx = time.monotonic()

    def _frame(self, data):
        try:
            pixels, _ = decode_frame(data)
        except ValueError as e:
            raise SourceError(f"het deck stuurt een beeldformaat dat dit script niet kent ({e})")
        return pixels

    def read(self):
        """Wacht op beeld en geeft het nieuwste (oudere, nog niet gelezen beelden worden overgeslagen)."""
        newest = None
        while newest is None:
            now = time.monotonic()
            if self.frames == 0 and now - self.t0 > self.first_frame_timeout:
                raise SourceError(f"verbonden met het AI deck, maar na {self.first_frame_timeout:.0f} s geen beeld. {DECK_HINT}")
            if self.frames and now - self.last_rx > self.silent_timeout:
                raise SourceError(f"het AI deck stuurt al {self.silent_timeout:.0f} s niets meer (drone uit of wifi weg?). {DECK_HINT}")
            socks = [x for x in (self.s, self.u) if x is not None]
            ready, _, _ = select.select(socks, [], [], 0.5)
            for sock in ready:
                if sock is self.s:
                    try:
                        chunk = self.s.recv(65536)
                    except OSError as e:
                        raise SourceError(f"verbinding met het AI deck verbroken ({e}). {DECK_HINT}")
                    if not chunk:
                        raise SourceError(f"het AI deck heeft de verbinding gesloten. {DECK_HINT}")
                    self.last_rx = now
                    self.buf += chunk
                    try:
                        packets = tcp_packets(self.buf)
                    except ValueError as e:
                        raise SourceError(f"de stroom van het deck is niet te volgen ({e}). Probeer: python tools/aideck_probe.py")
                    for function, payload in packets:
                        data = self.tcp_asm.push(function, payload)
                        if data is not None:
                            newest = self._frame(data)
                else:
                    try:
                        d = self.u.recv(4096)
                    except OSError:
                        continue
                    self.last_rx = now
                    p = udp_packet(d)
                    data = self.udp_asm.push(*p) if p else None
                    if data is not None:
                        newest = self._frame(data)
        self.frames += 1
        return newest

    def close(self):
        close_socket(self.u)
        close_socket(self.s)      # shutdown en close: een halve verbinding zou het deck blokkeren
        self.s = self.u = None


class WebcamSource:
    """Webcam via OpenCV. read() geeft een BGR-beeld."""

    def __init__(self, index=0):
        self.index, self.cap = index, None

    def open(self):
        import cv2
        dev = f"/dev/video{self.index}"
        if sys.platform.startswith("linux"):
            if not os.path.exists(dev):
                raise SourceError(f"{dev} bestaat niet. Is er een webcam aangesloten? Probeer een ander nummer met --camera, bekijk: ls /dev/video*")
            if not os.access(dev, os.R_OK | os.W_OK):
                raise SourceError(f"geen rechten op {dev}. Voeg jezelf toe aan de groep video: sudo usermod -aG video $USER en log opnieuw in "
                                  f"(tijdelijk testen kan met: sudo chmod a+rw {dev})")
        self.cap = cv2.VideoCapture(self.index)
        if not self.cap.isOpened():
            raise SourceError(f"camera {self.index} gaat niet open. Mogelijk gebruikt een ander programma hem (browser, Zoom, Cheese). "
                              f"Sluit dat programma, of kijk met: fuser -v {dev}")

    def read(self):
        ok, frame = self.cap.read()
        if not ok:
            raise SourceError(f"camera {self.index} geeft geen beeld (in gebruik door een ander programma, losgekoppeld, of geen videoapparaat?). "
                              f"Probeer --camera {self.index + 1}")
        return frame

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None
