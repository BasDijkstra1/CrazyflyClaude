"""
Nep-AI-deck: stuurt testbeelden via TCP, in het NanoCockpit-protocol van het echte AI-deck.
Wordt gestart in simulatie. Verbind de camera dan met 127.0.0.1 en poort PORT.
"""

import binascii
import socket
import struct
import threading
import time

import numpy as np

PORT = 5055
WIDTH, HEIGHT = 324, 244
_started = False


def _frame(t):
    """Grijs beeld: kleurvlakken met een bewegende balk."""
    y, x = np.mgrid[0:HEIGHT, 0:WIDTH]
    img = ((x * 255 // WIDTH) ^ (y * 255 // HEIGHT)).astype(np.uint8)
    bar = int((t * 60) % WIDTH)
    img[:, max(bar - 6, 0):bar + 6] = 255
    return img.tobytes()


def _packet(payload):
    """TCP-pakket van NanoCockpit: lengte van de payload, CPX-kop (functie 6 = streamer), payload."""
    return struct.pack("<HBB", len(payload), 0x23, 0x06) + payload


def _serve(conn):
    n = 0
    try:
        while True:
            data = struct.pack("<BHHBBB", 10, WIDTH, HEIGHT, 1, 0, n & 0xFF) + bytes(148 - 8) + _frame(time.time())
            first, rest = data[:1000], data[1000:]
            begin = struct.pack("<BBII", 0x10, 0x01, len(data), binascii.crc32(data)) + bytes(2)
            conn.sendall(_packet(begin + first))
            for i in range(0, len(rest), 1000):
                conn.sendall(_packet(bytes([0x11, 0, 0, 0]) + rest[i:i + 1000]))
            n += 1
            time.sleep(0.1)
    except OSError:
        pass
    finally:
        conn.close()


def start():
    """Start de nepserver één keer. Geeft de poort terug."""
    global _started
    if _started:
        return PORT
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", PORT))
    srv.listen(4)
    _started = True

    def accept():
        while True:
            conn, _ = srv.accept()
            threading.Thread(target=_serve, args=(conn,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    return PORT
