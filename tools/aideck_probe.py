#!/usr/bin/env python3
"""
Diagnose voor het AI-deck (beta). Alleen de standaardbibliotheek plus dezelfde ontvangercode als het paneel.

    python3 tools/aideck_probe.py                      # 192.168.4.1, poort 5000, 10 seconden
    python3 tools/aideck_probe.py 192.168.4.1 5000 20  # eigen IP, poort en duur in seconden

Sluit eerst de viewer (plt_viewer) en zet het camerabeeld in het paneel uit: het deck praat met
één client tegelijk. Het programma meet TCP en UDP (de viewer luistert op allebei).
"""

import os
import socket
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gui.aideck_nc import PORT, Assembler, decode_frame, tcp_packets, udp_packet   # zelfde parser als het paneel


def main():
    host = sys.argv[1] if len(sys.argv) > 1 else "192.168.4.1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else PORT
    secs = float(sys.argv[3]) if len(sys.argv) > 3 else 10.0
    print(f"Verbinden met {host}:{port} ...")
    try:
        s = socket.create_connection((host, port), timeout=5)
    except OSError as e:
        print(f"GEEN VERBINDING: {e}")
        return 1
    print("TCP-verbinding gelukt")
    try:
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        u.bind(("0.0.0.0", s.getsockname()[1]))
        u.connect((host, port))
        u.setblocking(False)
    except OSError as e:
        u = None
        print(f"(UDP niet te openen: {e})")
    s.settimeout(0.2)
    first = b""
    buf, asm, uasm = bytearray(), Assembler(), Assembler()
    sizes, nbytes, udp_bytes, frames, bad_frame, error = [], {}, 0, 0, "", ""
    t0 = time.time()
    while time.time() - t0 < secs:
        try:
            chunk = s.recv(65536)
            if not chunk:
                print("De deck heeft de verbinding gesloten")
                break
            if len(first) < 64:
                first += chunk[:64 - len(first)]
            sec = int(time.time() - t0)
            nbytes[sec] = nbytes.get(sec, 0) + len(chunk)
            buf += chunk
            try:
                for function, payload in tcp_packets(buf):
                    if len(sizes) < 10:
                        sizes.append((function, len(payload)))
                    data = asm.push(function, payload)
                    if data is not None:
                        try:
                            decode_frame(data)
                            frames += 1
                        except ValueError as e:
                            bad_frame = bad_frame or str(e)
            except ValueError as e:
                error = str(e)
                break
        except socket.timeout:
            pass
        except OSError as e:
            print(f"Fout bij lezen: {e}")
            break
        if u is not None:
            try:
                while True:
                    d = u.recv(4096)
                    udp_bytes += len(d)
                    p = udp_packet(d)
                    if p:
                        data = uasm.push(*p)
                        if data is not None:
                            try:
                                decode_frame(data)
                                frames += 1
                            except ValueError as e:
                                bad_frame = bad_frame or str(e)
            except (BlockingIOError, OSError):
                pass
    total = sum(nbytes.values())
    print(f"\nTCP-bytes in totaal: {total} ({total / max(secs, 1):.0f} per seconde)")
    print("Per seconde:", [nbytes.get(i, 0) for i in range(int(secs))])
    print(f"UDP-bytes in totaal: {udp_bytes}")
    print("Eerste 64 bytes (hex):", first.hex(" ") or "(niets ontvangen)")
    print("Eerste 10 pakketten (functie, lengte):", sizes or "(geen)")
    if error:
        print("Stream niet te volgen:", error)
    print(f"Complete, geldige beelden: {frames}")
    if bad_frame:
        print("Beeld dat niet te lezen was:", bad_frame)
    bad = asm.first_bad or uasm.first_bad
    if bad:
        print("Eerste mislukte pakket:", bad)
    if frames:
        print("RESULTAAT: de ontvanger kan beelden opbouwen.")
    elif total == 0 and udp_bytes == 0:
        print("RESULTAAT: verbonden, maar het deck stuurt niets. Staat de viewer nog open? Is de GAP8 geflasht?")
    else:
        print("RESULTAAT: er komt data binnen, maar geen geldig beeld. Stuur deze uitvoer door.")
    return 0 if frames else 2


if __name__ == "__main__":
    sys.exit(main())
