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
    elif thumb == "down":
        raw[3], raw[4] = pos(-0.60, -0.05), pos(-0.62, 0.35)
    else:  # up
        raw[3], raw[4] = pos(-0.60, -1.05), pos(-0.62, -1.55)
    if point is not None:
        ang = math.atan2(point[1], point[0]) - math.atan2(-1, 0)    # draai de hand: omhoog (0, -1) wordt point
        c, s = math.cos(ang), math.sin(ang)
        raw = [(x * c - y * s, x * s + y * c) for x, y in raw]
    return [(cx + x * pal / aspect, cy + y * pal) for x, y in raw]


import gesture_profiles as P


def rot(deg):
    """Richting van de wijsvinger, deg graden rechts van recht omhoog (0 = omhoog, 90 = rechts), als (dx, dy) met y omlaag."""
    return (math.sin(math.radians(deg)), -math.cos(math.radians(deg)))


def gesture(pts, **kw):
    return g.classify(pts, **kw).gesture


print("Gebaren")
check("open hand", gesture(hand((1, 1, 1, 1), "side")) == g.OPEN)
check("4 vingers: duim tegen de hand", gesture(hand((1, 1, 1, 1), "in")) == g.FOUR)
check("vuist", gesture(hand((0, 0, 0, 0), "in")) == g.FIST)
check("duim omhoog", gesture(hand((0, 0, 0, 0), "up")) == g.THUMB_UP)
check("vingers gebogen en duim opzij (lang, niet omhoog of omlaag) is onbekend, geen duimgebaar en geen vuist", gesture(hand((0, 0, 0, 0), "side")) == g.UNKNOWN)
check("1 vinger omhoog", gesture(hand((1, 0, 0, 0), "in")) == g.ONE)
check("wijzen omlaag", gesture(hand((1, 0, 0, 0), "in", point=(0, 1))) == g.POINT_DOWN)
check("wijzen naar rechts", gesture(hand((1, 0, 0, 0), "in", point=(1, 0))) == g.POINT_RIGHT)
check("wijzen naar links", gesture(hand((1, 0, 0, 0), "in", point=(-1, 0))) == g.POINT_LEFT)
check("1 vinger met duim uit blijft 1 vinger", gesture(hand((1, 0, 0, 0), "side")) == g.ONE)
check("alleen pink is geen bekend gebaar", gesture(hand((0, 0, 0, 1), "in")) == g.UNKNOWN)

print("Nieuwe gebaren")
check("2 vingers", gesture(hand((1, 1, 0, 0), "in")) == g.TWO)
check("2 vingers met duim uit", gesture(hand((1, 1, 0, 0), "side")) == g.TWO)
check("3 vingers", gesture(hand((1, 1, 1, 0), "in")) == g.THREE)
check("4 vingers", gesture(hand((1, 1, 1, 1), "in")) == g.FOUR)
check("5 vingers is open hand", gesture(hand((1, 1, 1, 1), "side")) == g.OPEN)
check("duim omlaag", gesture(hand((0, 0, 0, 0), "down")) == g.THUMB_DOWN)
check("duim omlaag is geen duim omhoog en omgekeerd", gesture(hand((0, 0, 0, 0), "down")) != g.THUMB_UP and gesture(hand((0, 0, 0, 0), "up")) != g.THUMB_DOWN)
check("vreemde combinatie (alleen pink) blijft onbekend", gesture(hand((0, 0, 0, 1), "in")) == g.UNKNOWN)
check("wijs en ring zonder middel blijft onbekend", gesture(hand((1, 0, 1, 0), "in")) == g.UNKNOWN)
st = g.classify(hand((1, 1, 0, 0), "in"))
check("vingertelling staat in de uitkomst", st.fingers == 2 and st.thumb_out is False, str(st.fingers))
check("tekst toont vingers", "vingers=2" in g.describe(g.TWO, st))

print("Verwarring: 1 vinger, wijzen en duim")
check("1 vinger omhoog is niet wijzen", gesture(hand((1, 0, 0, 0), "in")) == g.ONE)
check("wijzen links is niet 1 vinger", gesture(hand((1, 0, 0, 0), "in", point=(-1, 0))) == g.POINT_LEFT)
check("wijsvinger op 45 graden (tussen omhoog en opzij) is onbekend, niet fout", gesture(hand((1, 0, 0, 0), "in", point=rot(45))) == g.UNKNOWN)
check("duim omhoog met gesloten vingers is geen 1 vinger", gesture(hand((0, 0, 0, 0), "up")) == g.THUMB_UP)
check("wijsvinger met duim omhoog (pistool) is 1 vinger, geen duim omhoog", gesture(hand((1, 0, 0, 0), "up")) == g.ONE)
for prof in ("webcam", "aideck"):
    import gesture_profiles as P
    c = P.PROFILES[prof]
    check(f"profiel {prof}: de hoekzones overlappen niet", c["ONE_ANGLE"] + c["SIDE_ANGLE"] < 90 and c["SIDE_ANGLE"] + c["DOWN_ANGLE"] < 90)
sweep = {}
for deg in range(0, 360, 5):
    sweep[deg] = gesture(hand((1, 0, 0, 0), "in", point=rot(deg)))
check("rondje draaien geeft elke hoek hooguit één gebaar en geen vreemde sprongen",
      sweep[0] == g.ONE and sweep[90] == g.POINT_RIGHT and sweep[180] == g.POINT_DOWN and sweep[270] == g.POINT_LEFT, str({k: v for k, v in sweep.items() if k % 90 == 0}))
check("de overgang van omhoog naar rechts gaat via onbekend", [sweep[d] for d in range(0, 95, 5)][0] == g.ONE and g.UNKNOWN in [sweep[d] for d in range(20, 70, 5)])
check("deckprofiel: 30 graden naast omhoog is nog 1 vinger (ruimer)", g.classify(hand((1, 0, 0, 0), "in", point=rot(30)), cfg=P.PROFILES["aideck"]).gesture == g.ONE)
check("webcamprofiel: 30 graden naast omhoog is al onbekend", g.classify(hand((1, 0, 0, 0), "in", point=rot(30)), cfg=P.PROFILES["webcam"]).gesture == g.UNKNOWN)

print("Hysterese op de vingers")
memo = {}
a = hand((1, 1, 0, 0), "in")
check("begin: 2 vingers", g.classify(a, memo=memo).fingers == 2)
# middelvinger net onder de aan-drempel, maar nog boven de uit-drempel: blijft gestrekt met memo, valt af zonder
wob = [list(p) for p in a]
tip, pip = 12, 10
# trek de top van de middelvinger terug tot het verschil net onder FINGER_MARGIN valt (gemeten in palmlengtes)
import copy
def with_mid_diff(diff):
    pts = [list(p) for p in a]
    wr = pts[0]
    palm = math.hypot((pts[0][0] - pts[9][0]) * 4 / 3, pts[0][1] - pts[9][1])
    ux, uy = (pts[10][0] - wr[0]), (pts[10][1] - wr[1])
    d0 = math.hypot(ux * 4 / 3, uy)
    k = (d0 + diff * palm) / d0
    pts[12] = [wr[0] + ux * k, wr[1] + uy * k]
    return [tuple(p) for p in pts]
mid = with_mid_diff((g.FINGER_MARGIN + g.FINGER_MARGIN - g.FINGER_HYST) / 2)
check("tussen uit- en aandrempel blijft het aantal staan (geen flikkering)", g.classify(mid, memo=memo).fingers == 2)
check("zonder geheugen telt de vinger daar niet mee", g.classify(mid).fingers == 1)
low = with_mid_diff(0.0)
check("ver onder de uitdrempel valt de vinger af", g.classify(low, memo=memo).fingers == 1)
check("en komt pas terug boven de aandrempel", g.classify(mid, memo=memo).fingers == 1 and g.classify(a, memo=memo).fingers == 2)
seq = [mid, a, mid, mid, a]
memo = {}
g.classify(a, memo=memo)
check("ruis rond de drempel geeft vanaf het geheugen een stabiel aantal", len({g.classify(x, memo=memo).fingers for x in seq}) == 1)

print("Debugwaarden en deckmarge")
st = g.classify(hand((1, 1, 0, 0), "in"))
mt = st.metrics
check("debugwaarden: per vinger een waarde en gestrekt ja/nee", set(mt["diff"]) == {"index", "middle", "ring", "pinky"} and mt["ext"]["index"] and not mt["ext"]["ring"], str(mt))
check("debugwaarden: hoek van de wijsvinger is ongeveer 90 bij omhoog", abs(g.classify(hand((1, 0, 0, 0), "in")).metrics["index_angle"] - 90) < 10)
check("debugtekst noemt vingers, drempels, duim en hoek", all(w in g.debug_text(st) for w in ("wijs", "middel", "aan>", "duim", "hoek")))
check("debugtekst is leeg zonder hand", g.debug_text(g.HandState()) == "")
check("de worker stuurt de debugwaarden mee", "debug" in open(os.path.join(os.path.dirname(__file__), "gesture_worker.py"), encoding="utf-8").read())
# vinger die iets naar de camera wijst: kleinere tip-pols afstand. Met de oude deckmarge (0,16) telde hij niet.
a2 = hand((1, 1, 0, 0), "in")
def mid_diff(diff):
    pts = [list(p) for p in a2]
    wr = pts[0]
    palm = math.hypot((pts[0][0] - pts[9][0]) * 4 / 3, pts[0][1] - pts[9][1])
    ux, uy = pts[10][0] - wr[0], pts[10][1] - wr[1]
    d0 = math.hypot(ux * 4 / 3, uy)
    k = (d0 + diff * palm) / d0
    pts[12] = [wr[0] + ux * k, wr[1] + uy * k]
    return [tuple(p) for p in pts]
short = mid_diff(0.14)
check("deck: een iets korter gestrekte middelvinger (0,14) telt nu mee: 2 vingers", g.classify(short, cfg=P.PROFILES["aideck"]).gesture == g.TWO)
check("deck: een gebogen vinger (-0,2) telt niet mee", g.classify(mid_diff(-0.2), cfg=P.PROFILES["aideck"]).fingers == 1)
check("deck: een halfgebogen vinger (0,0) telt niet mee", g.classify(mid_diff(0.0), cfg=P.PROFILES["aideck"]).fingers == 1)
check("deckprofiel: alle zes nieuwe gebaren herkend (2, 3, 4 vingers, 1 vinger, duim omlaag)",
      [g.classify(hand(f, t), cfg=P.PROFILES["aideck"]).gesture for f, t in (((1, 0, 0, 0), "in"), ((1, 1, 0, 0), "in"), ((1, 1, 1, 0), "in"), ((1, 1, 1, 1), "in"), ((0, 0, 0, 0), "down"))]
      == [g.ONE, g.TWO, g.THREE, g.FOUR, g.THUMB_DOWN])
check("deckprofiel: open hand en vuist en wijzen links/rechts blijven werken",
      [g.classify(hand(f, t, point=p), cfg=P.PROFILES["aideck"]).gesture for f, t, p in (((1, 1, 1, 1), "side", None), ((0, 0, 0, 0), "in", None), ((1, 0, 0, 0), "in", (-1, 0)), ((1, 0, 0, 0), "in", (1, 0)))]
      == [g.OPEN, g.FIST, g.POINT_LEFT, g.POINT_RIGHT])

print("Duim omhoog en omlaag, meetstand")
for prof in ("webcam", "aideck"):
    c = P.PROFILES[prof]
    check(f"{prof}: duim omhoog", g.classify(hand((0, 0, 0, 0), "up"), cfg=c).gesture == g.THUMB_UP)
    check(f"{prof}: duim omlaag", g.classify(hand((0, 0, 0, 0), "down"), cfg=c).gesture == g.THUMB_DOWN)
    check(f"{prof}: duim omhoog is geen vuist en geen 1 vinger", g.classify(hand((0, 0, 0, 0), "up"), cfg=c).gesture not in (g.FIST, g.ONE))
    check(f"{prof}: vuist met duim tegen de vingers blijft vuist", g.classify(hand((0, 0, 0, 0), "in"), cfg=c).gesture == g.FIST)
check("omhoog en omlaag lopen niet in elkaar over (andere kant op is nooit hetzelfde gebaar)",
      g.classify(hand((0, 0, 0, 0), "up")).gesture != g.classify(hand((0, 0, 0, 0), "down")).gesture)
import gesture_calibrate as C
NL = chr(10)
cases = {g.OPEN: ((1, 1, 1, 1), "side", None), g.FIST: ((0, 0, 0, 0), "in", None), g.ONE: ((1, 0, 0, 0), "in", None), g.TWO: ((1, 1, 0, 0), "in", None),
         g.THREE: ((1, 1, 1, 0), "in", None), g.FOUR: ((1, 1, 1, 1), "in", None), g.THUMB_UP: ((0, 0, 0, 0), "up", None),
         g.THUMB_DOWN: ((0, 0, 0, 0), "down", None), g.POINT_LEFT: ((1, 0, 0, 0), "in", (-1, 0)), g.POINT_RIGHT: ((1, 0, 0, 0), "in", (1, 0))}
gu = C.Guided(countdown=1, measure=1, settle=0)
t, memo, texts = 0.0, {}, set()
while not gu.done and t < 100:
    f, th, p = cases[gu.steps[gu.i][0]]
    texts.add(gu.update(t, g.classify(hand(f, th, point=p), memo=memo)))
    t += 0.1
out = NL.join(gu.pop_output())
check("meetstand loopt alle 10 stappen af", gu.done and out.count("== Stap") == 10)
check("de meetstand vraagt per gebaar om het gebaar (aftellen en meten)", any(x.startswith("Toon straks") for x in texts) and any(x.startswith("MEET") for x in texts))
check("per gebaar min, mediaan, max en hoe vaak herkend", "mediaan" in out and "herkend als verwacht: " in out and "100%" in out)
check("overzichtstabel en voorstel aanwezig", "== Overzicht" in out and "== Voorstel" in out and "THUMB_UP_RISE=" in out and "FINGER_MARGIN=" in out)
check("het voorstel wordt nergens toegepast", g.FINGER_MARGIN == 0.10)
gu2 = C.Guided(steps=C.STEPS[:1], countdown=0.5, measure=0.5, settle=0)
gu2.update(0.0, None); gu2.update(0.6, None); gu2.update(1.2, None)
check("geen hand gezien: duidelijke melding, geen crash", gu2.done and "geen hand gezien" in NL.join(gu2.pop_output()))
gu3 = C.Guided(steps=C.STEPS[:1], countdown=0.0, measure=1.0, settle=0)
hs = g.classify(hand((1, 1, 1, 1), "side"))
for i in range(5):
    gu3.update(i * 0.1, hs if i != 2 else g.classify(hand((0, 0, 0, 0)))) 
gu3.update(1.5, None)
check("verkeerd herkende beelden worden genoemd (anders: ...)", "anders: vuist 1x" in NL.join(gu3.pop_output()))
src = open(os.path.join(os.path.dirname(__file__), "gesture_probe.py"), encoding="utf-8").read()
check("de probe kent --kalibreer", "--kalibreer" in src and "cal.Guided" in src)
check("de meetstand slaat niets op (geen open/write in het bestand)", "open(" not in open(os.path.join(os.path.dirname(__file__), "gesture_calibrate.py"), encoding="utf-8").read())

print("Duimgebaren met de deck-meetwaarden")
DECK = P.PROFILES["aideck"]


def thumb_hand(ratio, rise, fingers=(0, 0, 0, 0)):
    """Hand met vier vingers volgens `fingers` en een duim met precies deze duimlengte (ratio) en duimhoogte (rise, in palmlengtes)."""
    base = hand(fingers, "in")
    pts = [list(p) for p in base]
    palm = math.hypot((pts[0][0] - pts[9][0]) * 4 / 3, pts[0][1] - pts[9][1])
    lo, hi = 0.0, 3.0                       # bisectie op de zijwaartse uitwijking tot de ratio klopt (hoogte ligt vast)
    for _ in range(60):
        dx = (lo + hi) / 2
        tip = [pts[2][0] + dx * palm * 3 / 4, pts[2][1] - rise * palm]
        pts[4] = tip
        r = math.hypot((tip[0] - pts[17][0]) * 4 / 3, tip[1] - pts[17][1]) / palm
        lo, hi = (dx, hi) if r < ratio else (lo, dx)
    return [tuple(p) for p in pts]


def dg(ratio, rise, fingers=(0, 0, 0, 0)):
    return g.classify(thumb_hand(ratio, rise, fingers), cfg=DECK).gesture


check("meetwaarden vuist (lengte 0,57, hoogte +0,40) is vuist", dg(0.57, 0.40) == g.FIST)
check("vuist randgevallen: lengte 0,52 en 0,66, hoogte +0,37 en +0,46", all(dg(l, h) == g.FIST for l in (0.52, 0.66) for h in (0.37, 0.46)))
check("duim omhoog (lengte 1,28, hoogte +0,48)", dg(1.28, 0.48) == g.THUMB_UP)
check("duim omhoog randgevallen: lengte 1,11 en 1,38, hoogte +0,33 en +0,54", all(dg(l, h) == g.THUMB_UP for l in (1.11, 1.38) for h in (0.33, 0.54)))
check("duim omlaag (lengte 1,54, hoogte -0,51)", dg(1.54, -0.51) == g.THUMB_DOWN)
check("duim omlaag randgevallen: lengte 1,48 en 1,60, hoogte -0,47 en -0,55", all(dg(l, h) == g.THUMB_DOWN for l in (1.48, 1.60) for h in (-0.47, -0.55)))
check("lange duim op ongeveer gelijke hoogte (0,0) is een onbekend duimgebaar, geen vuist", dg(1.3, 0.0) == g.UNKNOWN and dg(1.3, 0.15) == g.UNKNOWN and dg(1.3, -0.15) == g.UNKNOWN)
check("korte duim met hoogte -0,1 blijft vuist (duim tegen de vingers)", dg(0.57, -0.1) == g.FIST)
check("open hand (vier vingers gestrekt, duimlengte 1,51) blijft open hand", dg(1.51, 0.1, (1, 1, 1, 1)) == g.OPEN)
check("4 vingers met duim tegen de hand (duimlengte 0,20) blijft 4 vingers", dg(0.20, 0.1, (1, 1, 1, 1)) == g.FOUR)
check("wijzen (1 vinger, duimlengte 0,47) blijft 1 vinger, ook met lange duim blijft het 1 vinger", dg(0.47, 0.1, (1, 0, 0, 0)) == g.ONE and dg(1.3, 0.5, (1, 0, 0, 0)) == g.ONE)
check("webcam: duimgebaar met dezelfde logica, drempels apart (THUMB_LEN 0,68)", g.classify(hand((0, 0, 0, 0), "up"), cfg=P.PROFILES["webcam"]).gesture == g.THUMB_UP and P.PROFILES["webcam"]["THUMB_LEN"] == 0.68)

print("Meetstand: wachten, verspringen, gespiegeld")
one = C.STEPS[:1]
gs = C.Guided(steps=one, countdown=0.0, measure=1.0, settle=1.0)
hs = g.classify(hand((1, 1, 1, 1), "side"))
msgs = [gs.update(i * 0.25, hs) for i in range(9)]
check("na het aftellen eerst wachten (Houd vast), dan meten", msgs[0].startswith("Houd vast") and msgs[4].startswith("MEET"))
gs.update(2.5, None)
check("beelden tijdens het wachten tellen niet mee (4 van 4 beelden in de meting)", gs.data[g.OPEN]["frames"] <= 5 and len(gs.data[g.OPEN]["samples"]) == gs.data[g.OPEN]["frames"])
def at(x):
    st = g.classify(hand((1, 1, 1, 1), "side", cx=x)); return st
gj = C.Guided(steps=one, countdown=0.0, measure=1.0, settle=0.0)
for i, x in enumerate((0.3, 0.3, 0.8, 0.8, 0.8)):
    gj.update(i * 0.1, at(x))
check("een hand die sterk verspringt telt niet mee", gj.data[g.OPEN]["skipped"] == 1 and len(gj.data[g.OPEN]["samples"]) == 4)
gj.update(1.5, None)
check("de overgeslagen beelden staan in de tabel", "1 overgeslagen" in NL.join(gj.pop_output()))
steps2 = [s for s in C.STEPS if s[0] in (g.POINT_LEFT, g.POINT_RIGHT)]
gm = C.Guided(steps=steps2, countdown=0.0, measure=0.5, settle=0.0, mirror=True)
right_hand = g.classify(hand((1, 0, 0, 0), "in", point=(1, 0)))
left_hand = g.classify(hand((1, 0, 0, 0), "in", point=(-1, 0)))
t = 0.0
while not gm.done and t < 20:
    gm.update(t, right_hand if gm.steps[gm.i][0] == g.POINT_LEFT else left_hand); t += 0.1
out = NL.join(gm.pop_output())
check("deck: vraag bij wijzen noemt dat het gespiegeld is", "vanuit jouw kant; het deck ziet dit gespiegeld" in out)
check("deck: omgedraaide uitkomst is verwacht (100%), geen fout", "gespiegeld, dus dit is goed" in out and out.count("100%") >= 2 and "(0%)" not in out, out[:400])
gn = C.Guided(steps=steps2, countdown=0.0, measure=0.5, settle=0.0, mirror=False)
check("webcam: geen gespiegelde tekst", "gespiegeld" not in gn._label(steps2[0]))
check("worker en probe delen de stap (g.step) en geven voor dezelfde hand dezelfde naam",
      all(g.step(hand(f, th), 4 / 3, P.PROFILES["aideck"], {}, g.Debouncer(1))[1] == g.classify(hand(f, th), cfg=P.PROFILES["aideck"]).gesture
          for f, th in (((1, 0, 0, 0), "in"), ((1, 1, 0, 0), "in"), ((1, 1, 1, 0), "in"), ((1, 1, 1, 1), "in"))))
here = os.path.dirname(__file__)
wsrc = open(os.path.join(here, "gesture_worker.py"), encoding="utf-8").read()
psrc = open(os.path.join(here, "gesture_probe.py"), encoding="utf-8").read()
check("zowel worker als probe gebruiken g.step met het deckprofiel", "g.step(" in wsrc and "g.step(" in psrc and 'PROFILES["aideck"]' in wsrc)
for key in ("one_finger", "two_fingers", "three_fingers", "four_fingers"):
    sc = open(os.path.join(here, "..", "standaard_scripts", "18_vliegen_op_gebaren.py"), encoding="utf-8").read()
    check(f"script 18 gebruikt de naam {key}", f'"{key}"' in sc and key in (g.ONE, g.TWO, g.THREE, g.FOUR))
res = __import__("gesture_worker").build_result(g.TWO, g.classify(hand((1, 1, 0, 0), "in")), [0, 0, 1, 1], False, False, None, None, 10, 640, 640) if False else None

import gesture_worker as W
names = (g.ONE, g.TWO, g.THREE, g.FOUR, g.THUMB_UP, g.THUMB_DOWN, g.FIST, g.OPEN, g.POINT_LEFT, g.POINT_RIGHT)
check("de worker geeft de gebaarnamen ongewijzigd door (spelling zoals het script ze verwacht)",
      all(W.build_result(n, g.HandState(n, 0.5, 0.5, 0.2, "midden", 2, False, {"diff": {}}), None, False, False, None, None, 10, 320, 320)["gesture"] == n for n in names))
check("de namen zijn exact die van script 18", names[:6] == ("one_finger", "two_fingers", "three_fingers", "four_fingers", "thumb_up", "thumb_down"))
check("de worker meldt zijn versie en profiel bij het starten", "version_info" in open(os.path.join(os.path.dirname(__file__), "gesture_worker.py"), encoding="utf-8").read())

print("Grenzen")
check("schuin 20 graden naast omhoog is nog 1 vinger", gesture(hand((1, 0, 0, 0), "in", point=rot(20))) == g.ONE)
check("schuin 30 graden onder horizontaal... rechts", gesture(hand((1, 0, 0, 0), "in", point=rot(90 - 30))) == g.POINT_RIGHT)
check("andere beeldverhouding (16:9) geeft hetzelfde", gesture(hand((1, 0, 0, 0), aspect=16 / 9), aspect=16 / 9) == g.ONE)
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
    d.update(g.ONE)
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
check("overschrijven verandert het profiel zelf niet", prof.PROFILES["aideck"]["FINGER_MARGIN"] == 0.12)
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
