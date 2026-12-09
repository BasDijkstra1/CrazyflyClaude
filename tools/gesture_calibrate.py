"""
Meetstand voor de gebaren (alleen logica: geen camera, geen MediaPipe, geen bestanden).
De probe (gesture_probe.py --kalibreer) voert er beelden aan; dit bestand houdt de tijd bij, verzamelt per gebaar
de waarden, maakt tabellen en doet een VOORSTEL voor drempels. Er wordt niets opgeslagen en niets automatisch toegepast.
"""
import math

import gesture_logic as g

STEPS = [(g.OPEN, "open hand (alle vijf de vingers, duim opzij)"), (g.FIST, "vuist"), (g.ONE, "1 vinger (wijsvinger omhoog)"),
         (g.TWO, "2 vingers"), (g.THREE, "3 vingers"), (g.FOUR, "4 vingers (duim tegen de hand)"),
         (g.THUMB_UP, "duim omhoog"), (g.THUMB_DOWN, "duim omlaag"),
         (g.POINT_LEFT, "wijzen naar links"), (g.POINT_RIGHT, "wijzen naar rechts")]
FINGERS = ("index", "middle", "ring", "pinky")
# welke vingers gestrekt horen te zijn per gebaar (voor het voorstel); alleen gebaren waar dat zeker is
EXTENDED = {g.OPEN: FINGERS, g.ONE: FINGERS[:1], g.TWO: FINGERS[:2], g.THREE: FINGERS[:3], g.FOUR: FINGERS,
            g.POINT_LEFT: FINGERS[:1], g.POINT_RIGHT: FINGERS[:1]}
CURLED = {g.FIST: FINGERS, g.THUMB_UP: FINGERS, g.THUMB_DOWN: FINGERS, g.ONE: FINGERS[1:], g.TWO: FINGERS[2:], g.THREE: FINGERS[3:],
          g.POINT_LEFT: FINGERS[1:], g.POINT_RIGHT: FINGERS[1:]}


def stats(vals):
    """(minimum, mediaan, maximum) of None bij een lege lijst."""
    v = sorted(vals)
    if not v:
        return None
    n = len(v)
    med = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
    return v[0], med, v[-1]


def pct(vals, p):
    """Percentiel p (0-100) van een lijst, of None."""
    v = sorted(vals)
    if not v:
        return None
    return v[min(len(v) - 1, max(0, int(round(p / 100 * (len(v) - 1)))))]


class Sample:
    """Eén beeld met hand: de waarden die de herkenning gebruikt, plus wat zij ervan maakte."""

    def __init__(self, state):
        m = state.metrics
        self.diff = dict(m["diff"])
        self.fingers, self.gesture = state.fingers, state.gesture
        self.thumb_ratio, self.thumb_dy, self.angle, self.size = m["thumb_ratio"], m["thumb_dy"], m["index_angle"], state.size


class Guided:
    """Begeleide meting. Elke stap: aftellen (countdown s), meten (measure s), dan de volgende. Tijd komt van buiten."""

    def __init__(self, steps=STEPS, countdown=3.0, measure=3.0, settle=1.0, mirror=False, max_jump=0.12):
        """settle: s wachten na het aftellen voor de meting begint. mirror: het beeld is niet gespiegeld (deck), dus wijzen
        naar links (vanuit de gebruiker) komt als rechts binnen en andersom. max_jump: grootste sprong van de hand tussen twee
        beelden (deel van het beeld); een groter verspringen telt niet mee."""
        self.steps, self.countdown, self.measure, self.settle = steps, countdown, measure, settle
        self.mirror, self.max_jump, self.last_pos = mirror, max_jump, None
        self.i, self.t0 = 0, None
        self.data = {}          # gebaar -> {"samples": [Sample], "frames": n beelden in totaal}
        self.output = []        # regels voor de terminal, nog niet getoond
        self.done = False

    def _label(self, step):
        return step[1] + ("  (vanuit jouw kant; het deck ziet dit gespiegeld)" if self.mirror and step[0] in MIRRORED else "")

    def _expect(self, key):
        return MIRRORED.get(key, key) if self.mirror else key

    def pop_output(self):
        out, self.output = self.output, []
        return out

    def update(self, now, state=None):
        """Voer een beeld in (state = HandState of None bij geen hand). Geeft de tekst voor het venster."""
        if self.done:
            return "Meting klaar. Zie de terminal."
        if self.t0 is None:
            self.t0 = now
            self.output.append(f"\n== Stap {self.i + 1} van {len(self.steps)}: toon {self._label(self.steps[self.i])} ==")
        key, label = self.steps[self.i][0], self._label(self.steps[self.i])
        t = now - self.t0
        if t < self.countdown:
            return f"Toon straks: {label}  ({self.countdown - t:.0f})"
        if t < self.countdown + self.settle:
            self.last_pos = None
            return f"Houd vast: {label}  (meting start zo)"
        d = self.data.setdefault(key, {"samples": [], "frames": 0, "skipped": 0})
        if t < self.countdown + self.settle + self.measure:
            d["frames"] += 1
            if state is not None and state.metrics:
                pos = (state.x, state.y)
                jump = self.last_pos is not None and max(abs(pos[0] - self.last_pos[0]), abs(pos[1] - self.last_pos[1])) > self.max_jump
                self.last_pos = pos
                if jump:
                    d["skipped"] += 1          # de hand sprong: niet meetellen
                else:
                    d["samples"].append(Sample(state))
            else:
                self.last_pos = None
            return f"MEET: {label}  ({self.countdown + self.settle + self.measure - t:.0f})"
        self.output.extend(step_table(key, label, d, self._expect(key)))
        self.i, self.t0 = self.i + 1, None
        if self.i >= len(self.steps):
            self.done = True
            self.output.extend(overview(self.data, self.steps, self.mirror))
            self.output.extend(proposal(self.data))
        return f"Klaar met {label}"


def _fmt(s, nd=2):
    return "  -  " if s is None else f"{s[0]:+.{nd}f} {s[1]:+.{nd}f} {s[2]:+.{nd}f}"


MIRRORED = {g.POINT_LEFT: g.POINT_RIGHT, g.POINT_RIGHT: g.POINT_LEFT}


def step_table(key, label, d, expected=None):
    """Compacte tabel voor één gebaar: min mediaan max per waarde, en hoe vaak het gevraagde gebaar herkend werd."""
    sm = d["samples"]
    expected = expected or key
    lines = [f"Gebaar: {label}   beelden met hand: {len(sm)} van {d['frames']}" + (f" ({d['skipped']} overgeslagen: hand versprong)" if d.get("skipped") else "")]
    if not sm:
        lines.append("  geen hand gezien: niet gemeten (hand in beeld houden, meer licht, dichterbij?)")
        return lines
    lines.append("  waarde        min  mediaan  max")
    for f, n in (("index", "wijs"), ("middle", "middel"), ("ring", "ring"), ("pinky", "pink")):
        lines.append(f"  {n:<8} {_fmt(stats([s.diff[f] for s in sm]))}")
    lines.append(f"  duim uit {_fmt(stats([s.thumb_ratio for s in sm]))}   (tip tot pink-knokkel, in handlengtes)")
    lines.append(f"  duimhoogte {_fmt(stats([s.thumb_dy for s in sm]))}   (+ omhoog, - omlaag)")
    lines.append(f"  vingers  {_fmt(stats([s.fingers for s in sm]), 0)}")
    lines.append(f"  wijshoek {_fmt(stats([s.angle for s in sm]), 0)}   (90 = omhoog, 0 = rechts, 180 = links)")
    lines.append(f"  handgrootte {_fmt(stats([s.size for s in sm]), 3)}")
    counts = {}
    for s in sm:
        counts[s.gesture] = counts.get(s.gesture, 0) + 1
    right = counts.get(expected, 0)
    other = ", ".join(f"{g.NAMES_NL.get(k, k)} {v}x" for k, v in sorted(counts.items(), key=lambda kv: -kv[1]) if k != expected)
    if expected != key:
        lines.append(f"  verwacht: {g.NAMES_NL.get(expected, expected)} (gespiegeld, dus dit is goed en geen fout)")
    lines.append(f"  herkend als verwacht: {right} van {len(sm)} ({100 * right // len(sm)}%)" + (f"; anders: {other}" if other else ""))
    return lines


def overview(data, steps, mirror=False):
    """Eén tabel van alle gebaren (mediaan per waarde) om in één keer te plakken."""
    lines = ["\n== Overzicht (mediaan per gebaar; vingers: wijs middel ring pink; duim = uitstrek/hoogte) ==",
             f"{'gebaar':<26}{'wijs':>6}{'mid':>6}{'ring':>6}{'pink':>6}{'duimU':>7}{'duimH':>7}{'vgr':>4}{'hoek':>6}{'grootte':>8}{'goed':>6}"]
    for key, label in [(s[0], s[1]) for s in steps]:
        sm = data.get(key, {}).get("samples", [])
        short = g.NAMES_NL.get(key, key) + (" (gespiegeld)" if mirror and key in MIRRORED else "")
        exp = MIRRORED.get(key, key) if mirror else key
        if not sm:
            lines.append(f"{short:<26}  (niet gemeten)")
            continue
        med = lambda vals: stats(vals)[1]
        right = sum(1 for s in sm if s.gesture == exp)
        lines.append(f"{short:<26}" + "".join(f"{med([s.diff[f] for s in sm]):>+6.2f}" for f in FINGERS) +
                     f"{med([s.thumb_ratio for s in sm]):>7.2f}{med([s.thumb_dy for s in sm]):>+7.2f}{med([s.fingers for s in sm]):>4.0f}"
                     f"{med([s.angle for s in sm]):>6.0f}{med([s.size for s in sm]):>8.3f}{100 * right // len(sm):>5}%")
    return lines


def proposal(data):
    """Voorstel voor drempels dat de gemeten gebaren scheidt. Alleen tekst; niets wordt toegepast."""
    lines = ["\n== Voorstel (NIET automatisch toegepast; probeer met --drempel NAAM=WAARDE of zet ze in gesture_profiles.py) =="]

    def pool(table, kind):
        out = []
        for key, fingers in table.items():
            for s in data.get(key, {}).get("samples", []):
                out.extend(s.diff[f] for f in fingers) if kind == "diff" else None
        return out

    ext, cur = pool(EXTENDED, "diff"), pool(CURLED, "diff")
    if ext and cur:
        lo, hi = pct(ext, 10), pct(cur, 90)
        if lo > hi:
            lines.append(f"FINGER_MARGIN={(lo + hi) / 2:.2f}   (gestrekte vingers vanaf {lo:+.2f} (10e percentiel), gebogen tot {hi:+.2f} (90e percentiel))")
        else:
            lines.append(f"FINGER_MARGIN: gestrekt ({lo:+.2f}) en gebogen ({hi:+.2f}) overlappen: geen drempel scheidt ze schoon. "
                         f"Probeer meer licht, de hand verder van de camera, of de vingers duidelijker strekken of buigen")
    else:
        lines.append("FINGER_MARGIN: te weinig gegevens")
    out_r = [s.thumb_ratio for s in data.get(g.OPEN, {}).get("samples", [])]
    in_r = [s.thumb_ratio for k in (g.FOUR, g.ONE, g.TWO, g.THREE) for s in data.get(k, {}).get("samples", [])]
    if out_r and in_r:
        lo, hi = pct(out_r, 10), pct(in_r, 90)
        lines.append(f"THUMB_OUT={(lo + hi) / 2:.2f}   (duim uit bij open hand vanaf {lo:.2f}, duim in tot {hi:.2f})" if lo > hi else
                     f"THUMB_OUT: duim uit ({lo:.2f}) en in ({hi:.2f}) overlappen; open hand en 4 vingers zijn dan moeilijk te scheiden")
    up, down = data.get(g.THUMB_UP, {}).get("samples", []), data.get(g.THUMB_DOWN, {}).get("samples", [])
    fist = data.get(g.FIST, {}).get("samples", [])
    if (up or down) and fist:
        # 1) duimlengte scheidt een duimgebaar van een vuist
        gest = [s.thumb_ratio for s in up + down]
        lo, hi = pct(gest, 10), pct([s.thumb_ratio for s in fist], 90)
        lines.append(f"THUMB_LEN={(lo + hi) / 2:.2f}   (duimgebaar vanaf {lo:.2f} (10e percentiel), vuist tot {hi:.2f} (90e percentiel))" if lo > hi else
                     f"THUMB_LEN: duimgebaar ({lo:.2f}) en vuist ({hi:.2f}) overlappen; strek de duim verder of houd hem steviger tegen de vingers")
    if up and down:
        # 2) duimhoogte scheidt omhoog van omlaag, met een onbekende band ertussen
        lo, hi = pct([s.thumb_dy for s in up], 10), pct([-s.thumb_dy for s in down], 10)
        r = min(lo, hi) / 2
        lines.append(f"THUMB_UP_RISE={r:.2f}   (omhoog vanaf {lo:+.2f}, omlaag vanaf {-hi:+.2f}; ertussen is het onbekend)" if min(lo, hi) > 0 else
                     f"THUMB_UP_RISE: omhoog ({lo:+.2f}) en omlaag ({-hi:+.2f}) liggen niet aan weerszijden van 0; houd de duim loodrechter")
    one = [abs(s.angle - 90) for s in data.get(g.ONE, {}).get("samples", [])]
    side = [min(abs(s.angle), 180 - abs(s.angle)) for k in (g.POINT_LEFT, g.POINT_RIGHT) for s in data.get(k, {}).get("samples", [])]
    if one and side:
        o, sd = math.ceil(pct(one, 90) + 5), math.ceil(pct(side, 90) + 5)
        lines.append(f"ONE_ANGLE={o}   SIDE_ANGLE={sd}   (1 vinger wijkt hooguit {pct(one, 90):.0f} graden van recht omhoog af, wijzen {pct(side, 90):.0f} van horizontaal)"
                     + ("" if o + sd < 90 else "   LET OP: samen 90 of meer, de zones zouden overlappen; verlaag er een"))
    if len(lines) == 1:
        lines.append("te weinig gegevens voor een voorstel")
    return lines
