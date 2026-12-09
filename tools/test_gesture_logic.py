"""
Tests voor tools/gesture_logic.py met nagemaakte handpunten (geen camera, geen MediaPipe).

    python tools/test_gesture_logic.py
"""

import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gesture_logic as g

OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {name}")
    else:
        FAIL += 1
        print(f"  FOUT  {name} {extra}")


def hand(fingers=(1, 1, 1, 1), thumb="in", point=None, cx=0.5, cy=0.6, scale=0.2, aspect=4 / 3):
    """
    Een rechterhand met de vingers omhoog, in beeldcoördinaten. fingers = wijs, middel, ring, pink (1 gestrekt);
    thumb = in, side of up; point = (dx, dy) draait de hele hand (richting van de middelvinger) voor wijzen opzij.
    scale = palmlengte als deel van de beeldhoogte.
    """
    pal = scale
    def pos(ox, oy):            # ox, oy in palmlengtes ten opzichte van de pols; omhoog is negatief y
        return (ox, oy)
    raw = [None] * 21
    raw[0] = pos(0, 0)
    xs = {5: -0.30, 9: -0.10, 13: 0.10, 17: 0.30}
    for k, (mcp, pip, tip) in enumerate(g.FINGERS.values()):
        x = xs[mcp]
        ext = fingers[k]
        raw[mcp] = pos(x, -1.0 if mcp == 9 else -0.95)
        raw[pip] = pos(x, -1.45 if ext else -1.25)
        raw[tip] = pos(x, -2.0 if ext else -0.80)
        if mcp == 5:
            raw[mcp] = pos(x, -0.95)
    for dip, pip, tip in ((7, 6, 8), (11, 10, 12), (15, 14, 16), (19, 18, 20)):   # het derde kootje ligt ertussen
        raw[dip] = ((raw[pip][0] + raw[tip][0]) / 2, (raw[pip][1] + raw[tip][1]) / 2)
    raw[1] = pos(-0.45, -0.25)
    raw[2] = pos(-0.55, -0.50)
    if thumb == "in":
        raw[3], raw[4] = pos(-0.35, -0.60), pos(-0.20, -0.65)
    elif thumb == "side":
        raw[3], raw[4] = pos(-0.95, -0.55), pos(-1.35, -0.60)
    else:  # up
        raw[3], raw[4] = pos(-0.60, -1.05), pos(-0.62, -1.55)
    if point is not None:
        ang = math.atan2(point[1], point[0]) - math.atan2(-1, 0)    # draai de hand: omhoog (0, -1) wordt point
        c, s = math.cos(ang), math.sin(ang)
        raw = [(x * c - y * s, x * s + y * c) for x, y in raw]
    return [(cx + x * pal / aspect, cy + y * pal) for x, y in raw]


def gesture(pts, **kw):
    return g.classify(pts, **kw).gesture


print("Gebaren")
check("open hand", gesture(hand((1, 1, 1, 1), "side")) == g.OPEN)
check("open hand met duim tegen de hand", gesture(hand((1, 1, 1, 1), "in")) == g.OPEN)
check("vuist", gesture(hand((0, 0, 0, 0), "in")) == g.FIST)
check("duim omhoog", gesture(hand((0, 0, 0, 0), "up")) == g.THUMB_UP)
check("vuist met duim opzij is geen duim omhoog", gesture(hand((0, 0, 0, 0), "side")) == g.FIST)
check("wijzen omhoog", gesture(hand((1, 0, 0, 0), "in")) == g.POINT_UP)
check("wijzen omlaag", gesture(hand((1, 0, 0, 0), "in", point=(0, 1))) == g.POINT_DOWN)
check("wijzen naar rechts", gesture(hand((1, 0, 0, 0), "in", point=(1, 0))) == g.POINT_RIGHT)
check("wijzen naar links", gesture(hand((1, 0, 0, 0), "in", point=(-1, 0))) == g.POINT_LEFT)
check("wijzen met duim uit blijft wijzen", gesture(hand((1, 0, 0, 0), "side")) == g.POINT_UP)
check("twee vingers is geen bekend gebaar", gesture(hand((1, 1, 0, 0), "in")) == g.UNKNOWN)
check("drie vingers is geen bekend gebaar", gesture(hand((1, 1, 1, 0), "in")) == g.UNKNOWN)
check("alleen pink is geen bekend gebaar", gesture(hand((0, 0, 0, 1), "in")) == g.UNKNOWN)

print("Grenzen")
check("schuin wijzen: iets meer omhoog dan opzij is omhoog", gesture(hand((1, 0, 0, 0), "in", point=(0.8, -1))) == g.POINT_UP)
check("schuin wijzen: iets meer opzij is rechts", gesture(hand((1, 0, 0, 0), "in", point=(1, -0.8))) == g.POINT_RIGHT)
check("andere beeldverhouding (16:9) geeft hetzelfde", gesture(hand((1, 0, 0, 0), aspect=16 / 9), aspect=16 / 9) == g.POINT_UP)
check("spiegelen draait links en rechts om",
      gesture(hand((1, 0, 0, 0), "in", point=(1, 0)), mirror=True) == g.POINT_LEFT)
check("hand aan de rand van het beeld werkt", gesture(hand((0, 0, 0, 0), cx=0.1, cy=0.2)) == g.FIST)
check("kleine hand (ver weg) wordt nog herkend", gesture(hand((1, 1, 1, 1), "side", scale=0.07)) == g.OPEN)
check("hand ondersteboven gedraaid (vingers omlaag, open) blijft open", gesture(hand((1, 1, 1, 1), "side", point=(0, 1))) == g.OPEN)

print("Positie en afstand")
st = g.classify(hand((1, 1, 1, 1), "side", cx=0.3, cy=0.7, scale=0.2))
check("x en y liggen tussen 0 en 1 en kloppen ongeveer", 0 < st.x < 1 and 0 < st.y < 1 and abs(st.x - 0.3) < 0.1 and abs(st.y - 0.7 + 0.1) < 0.15, str(st))
check("dichtbij", g.classify(hand(scale=0.3)).distance == "dichtbij")
check("midden", g.classify(hand(scale=0.16)).distance == "midden")
check("ver", g.classify(hand(scale=0.07)).distance == "ver")
check("grotere hand geeft grotere maat", g.classify(hand(scale=0.3)).size > g.classify(hand(scale=0.1)).size)

print("Geen hand en ongeldige invoer")
for name, bad in (("None", None), ("lege lijst", []), ("te weinig punten", [(0.5, 0.5)] * 20),
                  ("te veel punten", [(0.5, 0.5)] * 22), ("NaN", [(float("nan"), 0.5)] * 21),
                  ("tekst", [("a", "b")] * 21), ("alle punten op één plek", [(0.5, 0.5)] * 21)):
    check(f"geen hand bij {name}", g.classify(bad).gesture == g.NONE)
check("geen hand heeft geen positie", g.classify(None).x is None and g.classify(None).distance is None)

print("Debouncing (6 beelden)")
d = g.Debouncer(6)
out = [d.update(g.OPEN) for _ in range(5)]
check("5 beelden is nog niet genoeg", out == [g.NONE] * 5)
check("het 6e beeld zet het gebaar", d.update(g.OPEN) == g.OPEN)
d = g.Debouncer(6)
for _ in range(6):
    d.update(g.OPEN)
check("één verkeerd beeld verandert niets", d.update(g.FIST) == g.OPEN and d.update(g.OPEN) == g.OPEN)
for _ in range(5):
    d.update(g.FIST)
check("5 beelden vuist is nog open hand", d.current == g.OPEN)
check("het 6e beeld vuist wisselt", d.update(g.FIST) == g.FIST)
d = g.Debouncer(6)
for _ in range(6):
    d.update(g.OPEN)
seq = [g.FIST, g.FIST, g.THUMB_UP, g.FIST, g.FIST, g.THUMB_UP, g.FIST]
check("wisselende beelden halen de teller telkens terug", all(d.update(x) == g.OPEN for x in seq))
d = g.Debouncer(6)
for _ in range(6):
    d.update(g.POINT_UP)
for _ in range(6):
    d.update(g.NONE)
check("geen hand telt ook pas na 6 beelden", d.current == g.NONE)
d = g.Debouncer(6)
for _ in range(6):
    d.update(g.OPEN)
for _ in range(100):
    d.update(g.OPEN)
check("blijft actief zolang het gebaar blijft", d.current == g.OPEN)
d = g.Debouncer(1)
check("met 1 beeld wisselt het meteen", d.update(g.FIST) == g.FIST)
check("onzin voor frames wordt 1", g.Debouncer(0).frames == 1 and g.Debouncer(-3).frames == 1)

print("Tekst")
check("Nederlandse namen", g.describe(g.THUMB_UP) == "duim omhoog" and g.describe(g.NONE) == "geen hand")
check("tekst met positie", "x=" in g.describe(g.OPEN, g.classify(hand())))

import binascii
import socket
import struct
import threading

import face_logic as fl
import gesture_profiles as prof
import gesture_sources as src

print("Gezicht")
check("geen boxen is geen gezicht", not fl.face_from_boxes([], 320, 240).present and not fl.face_from_boxes(None, 320, 240).present)
f = fl.face_from_boxes([(100, 60, 80, 100)], 320, 240)
check("positie en grootte", f.present and abs(f.x - 0.4375) < 1e-3 and abs(f.y - 110 / 240) < 1e-3 and abs(f.size - 100 / 240) < 1e-3, f"{f.x} {f.y} {f.size}")
check("grootste gezicht wint", fl.face_from_boxes([(0, 0, 20, 20), (100, 50, 60, 60)], 320, 240).size == 0.25)
check("gezicht half buiten beeld blijft binnen 0 tot 1", 0 <= fl.face_from_boxes([(-30, -30, 100, 100)], 320, 240).x <= 1)
check("rommel geeft geen gezicht", not fl.face_from_boxes([("a", 1, 2, 3)], 320, 240).present and not fl.face_from_boxes([(1, 1, 0, 5)], 320, 240).present
      and not fl.face_from_boxes([(float("nan"), 1, 5, 5)], 320, 240).present and not fl.face_from_boxes([(1, 1, 5, 5)], 0, 240).present)
tr = fl.FaceTracker(6)
face, none = fl.FaceState(True, .5, .5, .3), fl.FaceState()
check("begint zonder gezicht", not tr.present)
res = [tr.update(face) for _ in range(5)]
check("5 beelden gezicht is nog niet genoeg", res == [False] * 5)
check("6e beeld: gezicht aanwezig", tr.update(face) is True)
check("één beeld zonder gezicht verandert niets", tr.update(none) is True and tr.update(face) is True)
for _ in range(5):
    tr.update(none)
check("5 beelden zonder gezicht: nog aanwezig", tr.present)
check("6e beeld zonder gezicht: weg", tr.update(none) is False)
tr = fl.FaceTracker(6)
for _ in range(6):
    tr.update(face)
flips = [tr.update(x) for x in (none, face, none, face, none, none, face)]
check("wisselen tussen gezicht en geen gezicht blijft stabiel", all(flips))
check("tekst", "x=0.50" in fl.face_text(True, face) and fl.face_text(False, none) == "geen gezicht")

print("Beeldsnelheid")
t = [0.0]
fc = fl.FpsCounter(2.0, clock=lambda: t[0])
for _ in range(60):
    fc.tick()
    t[0] += 1 / 59
check("ongeveer 59 beelden per seconde", abs(fc.fps - 59) < 2, f"{fc.fps:.1f}")
check("een enkel beeld is 0", fl.FpsCounter(clock=lambda: 0.0).tick() == 0.0)

print("Profielen")
big = hand((1, 1, 1, 1), "side", scale=0.2)
check("zonder profiel: webcamdrempels", g.classify(big).distance == "midden")
check("deckprofiel verandert alleen de deckdrempels", g.classify(big, cfg=prof.PROFILES["aideck"]).distance == "dichtbij")
check("webcamdrempels bleven gelijk", g.FINGER_MARGIN == 0.10 and g.CLOSE_SIZE == 0.22)
check("deckprofiel herkent nog steeds open hand en vuist", g.classify(big, cfg=prof.PROFILES["aideck"]).gesture == g.OPEN
      and g.classify(hand((0, 0, 0, 0)), cfg=prof.PROFILES["aideck"]).gesture == g.FIST)
check("overschrijven met --drempel", prof.parse_overrides(["finger_margin=0,2"], prof.PROFILES["aideck"])["FINGER_MARGIN"] == 0.2)
check("overschrijven verandert het profiel zelf niet", prof.PROFILES["aideck"]["FINGER_MARGIN"] == 0.16)
for bad in ("ONZIN=1", "FINGER_MARGIN", "FINGER_MARGIN=abc"):
    try:
        prof.parse_overrides([bad], {})
        check(f"foute drempel '{bad}' geeft een fout", False)
    except ValueError:
        check(f"foute drempel '{bad}' geeft een fout", True)

print("Deckbeeld")
gray = (np.arange(320 * 320) % 256).astype(np.uint8).reshape(320, 320) if (np := __import__("numpy")) else None
rgb = src.gray_to_rgb(gray)
check("drie kanalen, zelfde grootte", rgb.shape == (320, 320, 3) and (rgb[:, :, 0] == gray).all() and (rgb[:, :, 2] == gray).all())
check("2x vergroot", src.gray_to_rgb(gray, 2.0).shape == (640, 640, 3))
check("al drie kanalen mag ook", src.gray_to_rgb(rgb).shape == (320, 320, 3))


def cpx_frame(pixels, fid):
    """Een beeld als NanoCockpit-pakketten (begin + data), met de kop van het deck."""
    h, w = pixels.shape
    meta = bytearray(148)
    meta[0] = 10
    struct.pack_into("<HHB", meta, 1, w, h, 1)
    meta[7] = fid
    data = bytes(meta) + pixels.tobytes()
    out, first, pos, chunk = b"", True, 0, 1000
    while pos < len(data) or first:
        part = data[pos:pos + chunk]
        pos += chunk
        if first:
            payload = struct.pack("<BBII", 0x10, 0x01, len(data), binascii.crc32(data)) + b"\0\0" + part
            first = False
        else:
            payload = bytes([0x11, 0, 0, 0]) + part
        out += struct.pack("<H", len(payload)) + bytes([0, 0x06]) + payload
    return out


def fake_deck(frames, hold=0.0, silent=False):
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)

    def serve():
        c, _ = srv.accept()
        try:
            if not silent:
                for i, f in enumerate(frames):
                    c.sendall(cpx_frame(f, i))
            time.sleep(hold)
        except OSError:
            pass                      # de lezer is al klaar en heeft gesloten
        c.close()
        srv.close()
    threading.Thread(target=serve, daemon=True).start()
    return srv.getsockname()[1]


print("Deckbron met een nagebootst deck (lokale socket)")
imgs = [np.full((320, 320), 40 * (i + 1), np.uint8) for i in range(3)]
port = fake_deck(imgs, hold=0.5)
d = src.DeckSource("127.0.0.1", port, first_frame_timeout=3, silent_timeout=2)
d.open()
got = d.read()
check("leest een beeld van 320x320 grijs", got.shape == (320, 320) and got.dtype == np.uint8)
check("geeft het nieuwste beeld", int(got[0, 0]) in (40, 80, 120))
d.close()
check("sluiten laat geen socket open", d.s is None)
port = fake_deck([], hold=0.2)
d = src.DeckSource("127.0.0.1", port, first_frame_timeout=3, silent_timeout=2)
d.open()
try:
    d.read()
    check("deck sluit de verbinding: duidelijke fout", False)
except src.SourceError as e:
    check("deck sluit de verbinding: duidelijke fout", "gesloten" in str(e) and "één verbinding" in str(e), str(e))
d.close()
port = fake_deck([], hold=3, silent=True)
d = src.DeckSource("127.0.0.1", port, first_frame_timeout=0.6, silent_timeout=2)
d.open()
try:
    d.read()
    check("geen beelden: duidelijke fout met tip", False)
except src.SourceError as e:
    check("geen beelden: duidelijke fout met tip", "geen beeld" in str(e) and "app uit" in str(e) and "wifi" in str(e), str(e))
d.close()
s0 = socket.socket()
s0.bind(("127.0.0.1", 0))
dead = s0.getsockname()[1]
s0.close()
try:
    src.DeckSource("127.0.0.1", dead).open()
    check("geen deck: duidelijke fout", False)
except src.SourceError as e:
    check("geen deck: duidelijke fout", "geen verbinding" in str(e) and "app uit" in str(e), str(e))

print(f"\n{OK} van {OK + FAIL} gelukt")
sys.exit(1 if FAIL else 0)
