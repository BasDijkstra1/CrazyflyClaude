"""
BETA, prototype: van handlandmarkpunten naar een gebaar. Alleen herkennen, niets met de drone.

Dit bestand kent geen camera en importeert geen MediaPipe of OpenCV, zodat het met nagemaakte punten te testen is
(zie tools/test_gesture_logic.py). tools/gesture_probe.py levert de punten.

Invoer: 21 punten (x, y), genormaliseerd 0 tot 1 over het beeld, in de volgorde van MediaPipe Hands
(0 pols, 1-4 duim, 5-8 wijsvinger, 9-12 middelvinger, 13-16 ringvinger, 17-20 pink; 4/8/12/16/20 zijn de toppen).
Het beeld wordt gezien zoals de gebruiker het ziet (spiegelbeeld, zoals een selfie). Heb je het ruwe, niet
gespiegelde camerabeeld, geef dan mirror=True mee.

Gebaren: open_hand (5 vingers), fist, thumb_up, thumb_down, one_finger (wijsvinger omhoog), two_fingers, three_fingers,
four_fingers (duim tegen de hand), point_left, point_right, point_down (wijsvinger opzij of omlaag), unknown (een hand
maar geen herkenbaar gebaar) en none (geen hand). "Links" en "rechts" zijn die van het beeld (zie mirror).
Wijsvinger alleen: binnen ONE_ANGLE graden van recht omhoog is het one_finger, binnen SIDE_ANGLE graden van horizontaal
is het point_left/right, binnen DOWN_ANGLE graden van recht omlaag point_down; ertussen is het unknown, dus de zones
overlappen nooit (ONE_ANGLE + SIDE_ANGLE < 90). Het aantal gestrekte vingers krijgt hysterese via `memo`.
"""

import math

NONE, UNKNOWN = "none", "unknown"
OPEN, FIST, THUMB_UP, THUMB_DOWN = "open_hand", "fist", "thumb_up", "thumb_down"
ONE, TWO, THREE, FOUR = "one_finger", "two_fingers", "three_fingers", "four_fingers"
POINT_LEFT, POINT_RIGHT, POINT_DOWN = "point_left", "point_right", "point_down"

NAMES_NL = {
    NONE: "geen hand", UNKNOWN: "onbekend gebaar", OPEN: "open hand", FIST: "vuist", THUMB_UP: "duim omhoog",
    POINT_LEFT: "wijzen naar links", POINT_RIGHT: "wijzen naar rechts", POINT_DOWN: "wijzen omlaag",
    THUMB_DOWN: "duim omlaag", ONE: "1 vinger", TWO: "2 vingers", THREE: "3 vingers", FOUR: "4 vingers",
}

# Alle drempels staan hier. Afstanden zijn gedeeld door de lengte van de handpalm (pols tot middelvinger-knokkel).
FINGER_MARGIN = 0.10      # een vinger is gestrekt als zijn top zoveel palm verder van de pols zit dan zijn eerste kootje
THUMB_OUT = 0.85          # duim is "uit" als zijn top zo ver van de knokkel van de pink zit
THUMB_LEN = 0.68          # duimgebaar: vier vingers gebogen en duimlengte (ratio) boven dit = duim omhoog/omlaag/onbekend, anders vuist
THUMB_UP_RISE = 0.65      # duimhoogte (in palmlengtes) boven +dit = duim omhoog, onder -dit = duim omlaag, ertussen onbekend
FINGER_HYST = 0.05        # hysterese: een gestrekte vinger blijft gestrekt tot hij FINGER_MARGIN - dit onderschrijdt
THUMB_HYST = 0.10         # idem voor de duim (THUMB_OUT - dit)
ONE_ANGLE = 25.0          # graden: wijsvinger zo dicht bij verticaal omhoog is "1 vinger"
SIDE_ANGLE = 35.0         # graden: zo dicht bij horizontaal is het wijzen naar links of rechts
DOWN_ANGLE = 35.0         # graden: zo dicht bij recht omlaag is het wijzen omlaag
CLOSE_SIZE, FAR_SIZE = 0.22, 0.10   # palmlengte (deel van de beeldhoogte): groter is dichtbij, kleiner is ver weg

WRIST, THUMB_MCP, THUMB_IP, THUMB_TIP = 0, 2, 3, 4
FINGERS = {"index": (5, 6, 8), "middle": (9, 10, 12), "ring": (13, 14, 16), "pinky": (17, 18, 20)}  # knokkel, kootje, top


class HandState:
    """Wat er in één beeld te zien is: gebaar, positie (x, y van 0 tot 1) en een grove afstandsmaat."""

    def __init__(self, gesture=NONE, x=None, y=None, size=None, distance=None, fingers=None, thumb_out=None, metrics=None):
        self.gesture, self.x, self.y, self.size, self.distance = gesture, x, y, size, distance
        self.metrics = metrics      # debug: de ruwe waarden achter de beslissing (zie classify)
        self.fingers, self.thumb_out = fingers, thumb_out      # aantal gestrekte vingers (zonder duim) en of de duim uit is

    def __repr__(self):
        return f"HandState({self.gesture}, x={self.x}, y={self.y}, size={self.size}, distance={self.distance})"


def _d(a, b, aspect):
    return math.hypot((a[0] - b[0]) * aspect, a[1] - b[1])


def distance_label(size, close=None, far=None):
    """Grove afstand tot de camera uit de palmlengte: dichtbij, midden of ver. Geen echte meting."""
    if size is None:
        return None
    close = CLOSE_SIZE if close is None else close
    far = FAR_SIZE if far is None else far
    return "dichtbij" if size >= close else "ver" if size <= far else "midden"


def classify(points, mirror=False, aspect=4 / 3, cfg=None, memo=None):
    """
    Gebaar uit 21 punten. aspect is breedte / hoogte van het beeld, nodig omdat x en y elk over hun eigen as
    van 0 tot 1 lopen. cfg (dict) overschrijft drempels (FINGER_MARGIN, THUMB_OUT, THUMB_LEN, THUMB_UP_RISE, CLOSE_SIZE,
    FAR_SIZE, FINGER_HYST, THUMB_HYST, ONE_ANGLE, SIDE_ANGLE, DOWN_ANGLE), bijv. voor het deckbeeld; memo (een dict die de
    aanroeper bewaart tussen beelden) geeft hysterese op de vingers; wis hem als er geen hand is; zonder cfg gelden de webcamwaarden hierboven. Geeft altijd een HandState; ongeldige of ontbrekende invoer geeft "none".
    """
    c = cfg or {}
    margin, t_out, t_rise = c.get("FINGER_MARGIN", FINGER_MARGIN), c.get("THUMB_OUT", THUMB_OUT), c.get("THUMB_UP_RISE", THUMB_UP_RISE)
    try:
        pts = [(float(p[0]), float(p[1])) for p in points]
    except (TypeError, ValueError, IndexError):
        return HandState()
    if len(pts) != 21 or any(not math.isfinite(v) for p in pts for v in p):
        return HandState()
    if mirror:
        pts = [(1.0 - x, y) for x, y in pts]
    palm = _d(pts[WRIST], pts[9], aspect)
    if palm < 1e-4:
        return HandState()

    cx = sum(pts[i][0] for i in (0, 5, 9, 13, 17)) / 5
    cy = sum(pts[i][1] for i in (0, 5, 9, 13, 17)) / 5
    state = HandState(UNKNOWN, round(cx, 3), round(cy, 3), round(palm, 3), distance_label(palm, c.get("CLOSE_SIZE"), c.get("FAR_SIZE")))   # palm in beeldhoogtes

    memo = {} if memo is None else memo
    hyst, t_hyst = c.get("FINGER_HYST", FINGER_HYST), c.get("THUMB_HYST", THUMB_HYST)
    ext, diffs = {}, {}
    for name, (mcp, pip, tip) in FINGERS.items():
        diff = (_d(pts[tip], pts[WRIST], aspect) - _d(pts[pip], pts[WRIST], aspect)) / palm
        diffs[name] = diff
        ext[name] = diff > (margin - hyst if memo.get(name) else margin)
        memo[name] = ext[name]
    ratio = _d(pts[THUMB_TIP], pts[17], aspect) / palm
    thumb_out = ratio > (t_out - t_hyst if memo.get("thumb") else t_out)
    memo["thumb"] = thumb_out
    dx = (pts[THUMB_TIP][0] - pts[THUMB_MCP][0]) * aspect
    dy = pts[THUMB_MCP][1] - pts[THUMB_TIP][1]      # y wijst omlaag: boven de knokkel is positief
    n = sum(ext.values())
    pattern = (ext["index"], ext["middle"], ext["ring"], ext["pinky"])
    state.fingers, state.thumb_out = n, thumb_out
    ivx, ivy = (pts[8][0] - pts[5][0]) * aspect, pts[8][1] - pts[5][1]
    state.metrics = {      # waarde per vinger = (tip-pols minus middelste gewricht-pols) in palmlengtes; gestrekt als > drempel
        "diff": {k: round(v, 3) for k, v in diffs.items()}, "ext": dict(ext),
        "thumb_ratio": round(ratio, 3), "thumb_dy": round(dy / palm, 3),
        "index_angle": round(math.degrees(math.atan2(-ivy, ivx)), 1),   # 90 = recht omhoog, 0 = rechts, 180 = links
        "margin": margin, "margin_off": round(margin - hyst, 3), "thumb_out_at": t_out,
    }

    if n == 4:
        state.gesture = OPEN if thumb_out else FOUR
    elif pattern == (True, True, True, False):
        state.gesture = THREE
    elif pattern == (True, True, False, False):
        state.gesture = TWO
    elif pattern == (True, False, False, False):
        vx = (pts[8][0] - pts[5][0]) * aspect
        vy = pts[8][1] - pts[5][1]
        ang = math.degrees(math.atan2(-vy, vx))          # 90 = recht omhoog, 0 = rechts, 180 = links, -90 = omlaag
        if abs(ang - 90) <= c.get("ONE_ANGLE", ONE_ANGLE):
            state.gesture = ONE
        elif abs(ang) <= c.get("SIDE_ANGLE", SIDE_ANGLE):
            state.gesture = POINT_RIGHT
        elif 180 - abs(ang) <= c.get("SIDE_ANGLE", SIDE_ANGLE):
            state.gesture = POINT_LEFT
        elif abs(ang + 90) <= c.get("DOWN_ANGLE", DOWN_ANGLE):
            state.gesture = POINT_DOWN
    elif n == 0:
        # de duimlengte scheidt een duimgebaar van een vuist (duim tegen de vingers is kort); de hoogte bepaalt omhoog of omlaag
        if ratio > c.get("THUMB_LEN", THUMB_LEN):
            rise = dy / palm
            state.gesture = THUMB_UP if rise > t_rise else THUMB_DOWN if rise < -t_rise else UNKNOWN
        else:
            state.gesture = FIST
    return state


class Debouncer:
    """
    Een gebaar telt pas als het `frames` beelden achter elkaar gelijk is (standaard 6, ongeveer 0,4 s bij 15
    beelden per seconde) en blijft actief tot een ander gebaar zo lang stabiel is. Eén afwijkend beeld verandert niets.
    """

    def __init__(self, frames=6, start=NONE):
        self.frames = max(1, int(frames))
        self.current = start
        self._cand, self._count = None, 0

    def update(self, gesture):
        """Geef het gebaar van dit beeld; krijg het stabiele gebaar terug."""
        if gesture == self.current:
            self._cand, self._count = None, 0
        elif gesture == self._cand:
            self._count += 1
            if self._count >= self.frames:
                self.current, self._cand, self._count = gesture, None, 0
        else:
            self._cand, self._count = gesture, 1
            if self.frames <= 1:
                self.current, self._cand, self._count = gesture, None, 0
        return self.current


def step(pts, aspect, cfg, memo, deb):
    """Eén beeld van punten (of None) -> (HandState, stabiel gebaar). Gedeeld door de probe en de worker van de app,
    zodat beide voor dezelfde hand dezelfde naam geven."""
    if not pts:
        memo.clear()
        st = HandState()
    else:
        st = classify(pts, aspect=aspect, cfg=cfg, memo=memo)
    return st, deb.update(st.gesture)


def debug_text(state):
    """Eén regel met de ruwe waarden achter een beslissing, om drempels af te stellen. Leeg zonder hand.
    Per vinger: waarde en + (gestrekt) of - (niet). Gestrekt als de waarde boven 'aan' komt, en blijft het tot onder 'uit'."""
    m = getattr(state, "metrics", None)
    if not m:
        return ""
    return debug_from_metrics(m)


def debug_from_metrics(m):
    names = (("index", "wijs"), ("middle", "middel"), ("ring", "ring"), ("pinky", "pink"))
    vingers = " ".join(f"{n} {m['diff'][k]:+.2f}{'+' if m['ext'][k] else '-'}" for k, n in names)
    return (f"{vingers} | aan>{m['margin']:.2f} uit<{m['margin_off']:.2f} | duim {m['thumb_ratio']:.2f} (uit>{m['thumb_out_at']:.2f}) "
            f"hoogte {m['thumb_dy']:+.2f} | wijsvinger hoek {m['index_angle']:.0f} graden")


def describe(gesture, state=None):
    """Tekst voor het venster en de terminal."""
    text = NAMES_NL.get(gesture, gesture)
    if state is not None and state.x is not None:
        text += f"  x={state.x:.2f} y={state.y:.2f}  afstand={state.distance} (hand {state.size:.2f})"
        if state.fingers is not None:
            text += f"  vingers={state.fingers} duim={'uit' if state.thumb_out else 'in'}"
    return text
