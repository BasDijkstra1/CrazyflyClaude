"""
BETA, prototype: van handlandmarkpunten naar een gebaar. Alleen herkennen, niets met de drone.

Dit bestand kent geen camera en importeert geen MediaPipe of OpenCV, zodat het met nagemaakte punten te testen is
(zie tools/test_gesture_logic.py). tools/gesture_probe.py levert de punten.

Invoer: 21 punten (x, y), genormaliseerd 0 tot 1 over het beeld, in de volgorde van MediaPipe Hands
(0 pols, 1-4 duim, 5-8 wijsvinger, 9-12 middelvinger, 13-16 ringvinger, 17-20 pink; 4/8/12/16/20 zijn de toppen).
Het beeld wordt gezien zoals de gebruiker het ziet (spiegelbeeld, zoals een selfie). Heb je het ruwe, niet
gespiegelde camerabeeld, geef dan mirror=True mee.

Gebaren: open_hand, fist, thumb_up, point_left, point_right, point_up, point_down, unknown (een hand maar geen
herkenbaar gebaar) en none (geen hand). "Links" en "rechts" zijn die van de gebruiker.
"""

import math

NONE, UNKNOWN = "none", "unknown"
OPEN, FIST, THUMB_UP = "open_hand", "fist", "thumb_up"
POINT_LEFT, POINT_RIGHT, POINT_UP, POINT_DOWN = "point_left", "point_right", "point_up", "point_down"

NAMES_NL = {
    NONE: "geen hand", UNKNOWN: "onbekend gebaar", OPEN: "open hand", FIST: "vuist", THUMB_UP: "duim omhoog",
    POINT_LEFT: "wijzen naar links", POINT_RIGHT: "wijzen naar rechts", POINT_UP: "wijzen omhoog",
    POINT_DOWN: "wijzen omlaag",
}

# Alle drempels staan hier. Afstanden zijn gedeeld door de lengte van de handpalm (pols tot middelvinger-knokkel).
FINGER_MARGIN = 0.10      # een vinger is gestrekt als zijn top zoveel palm verder van de pols zit dan zijn eerste kootje
THUMB_OUT = 0.85          # duim is "uit" als zijn top zo ver van de knokkel van de pink zit
THUMB_UP_RISE = 0.80      # en bij duim omhoog moet de top zoveel palm boven zijn knokkel staan
CLOSE_SIZE, FAR_SIZE = 0.22, 0.10   # palmlengte (deel van de beeldhoogte): groter is dichtbij, kleiner is ver weg

WRIST, THUMB_MCP, THUMB_IP, THUMB_TIP = 0, 2, 3, 4
FINGERS = {"index": (5, 6, 8), "middle": (9, 10, 12), "ring": (13, 14, 16), "pinky": (17, 18, 20)}  # knokkel, kootje, top


class HandState:
    """Wat er in één beeld te zien is: gebaar, positie (x, y van 0 tot 1) en een grove afstandsmaat."""

    def __init__(self, gesture=NONE, x=None, y=None, size=None, distance=None):
        self.gesture, self.x, self.y, self.size, self.distance = gesture, x, y, size, distance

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


def classify(points, mirror=False, aspect=4 / 3, cfg=None):
    """
    Gebaar uit 21 punten. aspect is breedte / hoogte van het beeld, nodig omdat x en y elk over hun eigen as
    van 0 tot 1 lopen. cfg (dict) overschrijft drempels (FINGER_MARGIN, THUMB_OUT, THUMB_UP_RISE, CLOSE_SIZE,
    FAR_SIZE), bijv. voor het deckbeeld; zonder cfg gelden de webcamwaarden hierboven. Geeft altijd een HandState; ongeldige of ontbrekende invoer geeft "none".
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

    ext = {}
    for name, (mcp, pip, tip) in FINGERS.items():
        ext[name] = _d(pts[tip], pts[WRIST], aspect) - _d(pts[pip], pts[WRIST], aspect) > margin * palm
    thumb_out = _d(pts[THUMB_TIP], pts[17], aspect) / palm > t_out
    dx = (pts[THUMB_TIP][0] - pts[THUMB_MCP][0]) * aspect
    dy = pts[THUMB_MCP][1] - pts[THUMB_TIP][1]      # y wijst omlaag: boven de knokkel is positief
    thumb_up = thumb_out and dy / palm > t_rise and abs(dy) > abs(dx)

    others_curled = not (ext["middle"] or ext["ring"] or ext["pinky"])
    if all(ext.values()):
        state.gesture = OPEN
    elif ext["index"] and others_curled:
        vx = (pts[8][0] - pts[5][0]) * aspect
        vy = pts[8][1] - pts[5][1]
        if abs(vx) > abs(vy):
            state.gesture = POINT_RIGHT if vx > 0 else POINT_LEFT
        else:
            state.gesture = POINT_DOWN if vy > 0 else POINT_UP
    elif not any(ext.values()):
        state.gesture = THUMB_UP if thumb_up else FIST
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


def describe(gesture, state=None):
    """Tekst voor het venster en de terminal."""
    text = NAMES_NL.get(gesture, gesture)
    if state is not None and state.x is not None:
        text += f"  x={state.x:.2f} y={state.y:.2f}  afstand={state.distance} (hand {state.size:.2f})"
    return text
