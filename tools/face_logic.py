"""
BETA: logica voor gezichten opmerken en voor de beeldsnelheid. Zonder camera en zonder MediaPipe.

Alleen opmerken DAT er een gezicht is (positie en grootte). Geen personen herkennen, geen gezichtsgegevens of beelden bewaren.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gesture_logic as g

FACE, NO_FACE = "face", "none"
FACE_NAMES_NL = {FACE: "gezicht", NO_FACE: "geen gezicht"}


class FaceState:
    def __init__(self, present=False, x=None, y=None, size=None):
        self.present, self.x, self.y, self.size = present, x, y, size

    @property
    def label(self):
        return FACE if self.present else NO_FACE


def face_from_boxes(boxes, width, height):
    """
    boxes: lijst (x, y, b, h) in pixels van het beeld waarop gedetecteerd is. Neemt het grootste (dichtstbijzijnde)
    gezicht. Geeft FaceState met x, y (midden) en size (hoogte van het gezicht als deel van de beeldhoogte), alles 0 tot 1.
    """
    best = None
    try:
        for b in boxes or []:
            x, y, w, h = (float(v) for v in b)
            if all(math.isfinite(v) for v in (x, y, w, h)) and w > 0 and h > 0 and (best is None or w * h > best[2] * best[3]):
                best = (x, y, w, h)
    except (TypeError, ValueError):
        return FaceState()
    if best is None or width <= 0 or height <= 0:
        return FaceState()
    x, y, w, h = best
    return FaceState(True, round(min(max((x + w / 2) / width, 0.0), 1.0), 3), round(min(max((y + h / 2) / height, 0.0), 1.0), 3),
                     round(min(h / height, 1.0), 3))


class FaceTracker:
    """Zelfde regel als bij gebaren: gezicht aanwezig of weg telt pas na `frames` gelijke beelden; één beeld verandert niets."""

    def __init__(self, frames=6):
        self._deb = g.Debouncer(frames, start=NO_FACE)

    @property
    def present(self):
        return self._deb.current == FACE

    def update(self, state):
        """Geef FaceState van dit beeld; krijg True/False terug voor 'is er (stabiel) een gezicht'."""
        self._deb.update(state.label)
        return self.present


class FpsCounter:
    """Beeldsnelheid over de laatste `window` seconden. De klok is instelbaar voor tests."""

    def __init__(self, window=2.0, clock=None):
        import time
        self.window, self.clock, self.times = window, clock or time.monotonic, []

    def tick(self):
        now = self.clock()
        self.times = [t for t in self.times if now - t < self.window] + [now]
        return self.fps

    @property
    def fps(self):
        if len(self.times) < 2:
            return 0.0
        return (len(self.times) - 1) / max(self.times[-1] - self.times[0], 1e-6)


def face_text(stable, state):
    text = FACE_NAMES_NL[FACE if stable else NO_FACE]
    if stable and state.present:
        text += f"  x={state.x:.2f} y={state.y:.2f}  grootte={state.size:.2f}"
    return text
