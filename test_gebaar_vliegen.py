"""Tests voor standaard_scripts/18_vliegen_op_gebaren.py: nagemaakte gebaren, klok en drone. Er vliegt niets.

    python test_gebaar_vliegen.py
"""
import importlib.util
import io
import math
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
spec = importlib.util.spec_from_file_location("vliegen", os.path.join(ROOT, "standaard_scripts", "18_vliegen_op_gebaren.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {name}")
    else:
        FAIL += 1
        print(f"  FOUT  {name} {extra}")


class Klok:
    t = 1000.0
    now = lambda self: self.t
    def slaap(self, s): self.t += s


class MC:
    def __init__(self, k=None): self.calls, self.k = [], k
    def stop(self): self.calls.append(("stop",))
    def start_linear_motion(self, vx, vy, vz, r=0.0): self.calls.append(("v", round(vx, 3), round(vy, 3), round(vz, 3)))
    def turn_left(self, a, rate=72): self.calls.append(("tl", a, rate)); self.k.t += a / rate if self.k else 0
    def turn_right(self, a, rate=72): self.calls.append(("tr", a, rate)); self.k.t += a / rate if self.k else 0
    def up(self, d, v=0.2): self.calls.append(("up", d)); self.k.t += d / v
    def down(self, d, v=0.2): self.calls.append(("down", d)); self.k.t += d / v
    boom = None


class Cam:
    """plan: lijst (tot_seconde, gebaar) ; gebaar None = geen uitkomst (herkenning weg), 'none' = geen hand."""
    def __init__(self, k, plan, boom=None): self.k, self.plan, self.t0, self.boom = k, plan, k.t, boom
    def _gesture(self):
        dt = self.k.t - self.t0
        if self.boom is not None and dt >= self.boom:
            raise RuntimeError("kapot")
        for tot, g in self.plan:
            if dt < tot:
                return None if g is None else {"gesture": g}
        return None if self.plan[-1][1] is None else {"gesture": self.plan[-1][1]}


def run(plan, boom=None, hoogte=None, **cfg):
    for k, v in cfg.items():
        setattr(S, k, v)
    k = Klok()
    mc, logs = MC(k), []
    cam = Cam(k, plan, boom)
    try:
        why = S.vlieg(mc, cam, k.now, k.slaap, logs.append, hoogte=hoogte)
    except Exception as e:
        why = e
    return why, mc.calls, logs, k.t - cam.t0


print("Gedrag")
why, calls, logs, _ = run([(3, "open_hand"), (99, "fist")])
check("open hand hovert, vuist landt", why == "vuist" and not any(c[0] == "v" for c in calls))
why, calls, logs, _ = run([(1, "open_hand"), (2.2, "point_left"), (3, "open_hand"), (99, "fist")])
check("wijzen links beweegt naar links (y positief)", any(c[0] == "v" and c[2] > 0 and c[1] == 0 for c in calls), calls)
check("daarna hovert hij (stop)", ("stop",) in calls)
why, calls, *_ = run([(2, "point_right"), (99, "fist")])
check("wijzen rechts: y negatief", any(c[0] == "v" and c[2] < 0 for c in calls))
why, calls, *_ = run([(2, "thumb_up"), (99, "fist")])
check("duim omhoog: z positief", any(c[0] == "v" and c[3] > 0 for c in calls))
why, calls, *_ = run([(1.2, "thumb_down"), (99, "fist")])
check("duim omlaag: z negatief", any(c[0] == "v" and c[3] < 0 for c in calls))
check("nooit vooruit of achteruit", all(c[0] != "v" or c[1] == 0 for c in calls))
why, calls, logs, _ = run([(2.0, "point_left"), (99, "fist")])
check("elke stap staat in het logboek met reden", any("stap naar links" in l and "m/s" in l for l in logs), logs)
check("onbekend gebaar hovert", not any(c[0] == "v" for c in run([(2, "unknown"), (99, "fist")])[1]))
why, calls, logs, _ = run([(10, "point_left"), (99, "fist")], MAX_STUK=3.0)
check("beweging stopt na MAX_STUK en gaat niet door zonder ander gebaar", sum(1 for c in calls if c[0] == "v") <= 7 and any("aan een stuk" in l for l in logs), calls)
why, calls, logs, _ = run([(3, "point_left"), (3.3, "open_hand"), (6.5, "point_left"), (99, "fist")], MAX_STUK=2.0)
check("na een ander gebaar mag het weer bewegen", sum(1 for l in logs if "aan een stuk" in l) == 2, logs)

print("Snelheid en hoogte")
why, calls, *_ = run([(2, "point_left"), (99, "fist")], SNELHEID=5.0)
check("snelheid nooit boven SNELHEID_MAX", all(abs(c[2]) <= S.SNELHEID_MAX + 1e-9 for c in calls if c[0] == "v"), calls)
why, calls, logs, _ = run([(30, "thumb_up"), (99, "fist")], SNELHEID=0.3, MAX_STUK=100, HOOGTE=0.5, HOOGTE_MAX=0.9)
check("duim omhoog stopt tegen HOOGTE_MAX", any("grens" in l for l in logs) and calls.count(("stop",)) >= 1, logs)
why, calls, logs, _ = run([(30, "thumb_down"), (99, "fist")], SNELHEID=0.3, MAX_STUK=100, HOOGTE=0.5, HOOGTE_MIN=0.3)
check("omlaag stopt tegen HOOGTE_MIN", any("grens" in l for l in logs))
S.HOOGTE_MAX, S.HOOGTE_MIN, S.SNELHEID, S.MAX_STUK = 5.0, 0.0, 0.15, 3.0
why, calls, logs, _ = run([(30, "thumb_up"), (99, "fist")], MAX_STUK=100, SNELHEID=0.3, HOOGTE_MAX=5.0)
check("hard maximum 1,2 m ook als HOOGTE_MAX hoger staat", any("grens" in l for l in logs))
S.HOOGTE_MAX, S.HOOGTE_MIN, S.SNELHEID, S.MAX_STUK, S.HOOGTE = 0.9, 0.3, 0.15, 3.0, 0.5

print("Veiligheid")
why, calls, logs, dt = run([(99, "none")])
check("geen hand: na 6 s landen", isinstance(why, str) and "geen hand" in why and 5.9 < dt < 6.5, f"{why} {dt}")
check("geen hand: na 2 s hoveren gemeld", any("Geen hand" in l for l in logs) and ("stop",) in calls)
why, calls, logs, dt = run([(3, "open_hand"), (99, None)])
check("herkenning stopt: landen binnen ~1 s", isinstance(why, str) and "herkenning" in why and dt < 5, f"{why} {dt}")
why, calls, logs, dt = run([(99, "open_hand")], MAX_TIJD=10)
check("maximale vliegtijd: landen", "maximale vliegtijd" in str(why) and 10 <= dt < 11, f"{why} {dt}")
S.MAX_TIJD = 90
why, calls, logs, dt = run([(99, "point_left")], boom=1.0)
check("fout in het script gaat omhoog (de aanroeper landt)", isinstance(why, RuntimeError))
why, calls, *_ = run([(1, "point_left"), (2, "none"), (3, "point_left"), (99, "fist")])
check("hand even weg tijdens beweging: beweging stopt", ("stop",) in calls)
why, calls, *_ = run([(1, "open_hand"), (1.1, "fist"), (99, "point_left")])
check("één beeld vuist landt meteen (debouncing zit in de herkenning)", why == "vuist" and not any(c[0] == "v" for c in calls))

print("Manoeuvres")
def man(naam, extra=()):
    return run([(0.5, "open_hand"), (30, naam)] + list(extra), MAX_TIJD=90)
S.MAX_TIJD = 90
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")])
check("1 vinger: 360 graden naar links met lage snelheid", ("tl", 360, 45) in calls, calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "two_fingers"), (99, "fist")])
check("2 vingers: 360 graden naar rechts", ("tr", 360, 45) in calls, calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "three_fingers"), (99, "fist")])
check("3 vingers: twee keer 0,2 m omhoog en omlaag", [c for c in calls if c[0] in ("up", "down")] == [("up", 0.2), ("down", 0.2)] * 2, calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "four_fingers"), (99, "fist")])
check("4 vingers: twee keer 25 graden links en rechts, netto op het midden",
      sum(c[1] for c in calls if c[0] == "tl") == sum(c[1] for c in calls if c[0] == "tr") and ("tl", 25, 45) in calls, calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")])
check("het logboek meldt het manoeuvre met gebaar en actie", any("Gebaar one_finger: manoeuvre" in l for l in logs) and any("manoeuvre: 360" in l for l in logs), logs)
check("eerst hoveren (stop) voor de draai", calls.index(("stop",)) < calls.index(("tl", 360, 45)) if ("stop",) in calls else False)
why, calls, logs, dt = run([(0.5, "open_hand"), (0.9, "one_finger"), (99, "open_hand")])
check("te kort vastgehouden (0,4 s) start niets", not any(c[0] in ("tl", "tr") for c in calls), calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (30, "one_finger"), (99, "fist")], MAX_TIJD=500)
check("blijft het gebaar vasthouden: maar een keer (eerst ander gebaar nodig)", sum(1 for c in calls if c[0] == "tl") == 1, calls)
why, calls, logs, dt = run([(0.5, "open_hand"), (3, "one_finger"), (3.2, "open_hand"), (30, "two_fingers"), (99, "fist")], WACHT_MANOEUVRE=2.0)
check("na de wachttijd kan het volgende manoeuvre wel", ("tl", 360, 45) in calls and ("tr", 360, 45) in calls, calls)
t_links = None
for_log = run([(0.5, "open_hand"), (3, "one_finger"), (3.2, "open_hand"), (3.9, "two_fingers"), (6.5, "open_hand"), (99, "fist")], WACHT_MANOEUVRE=100)
S.WACHT_MANOEUVRE = 2.0
check("binnen de wachttijd geen tweede manoeuvre en dat staat in het logboek", not any(c[0] == "tr" for c in for_log[1]) and any("wachttijd" in l for l in for_log[2]), for_log[2])
why, calls, logs, dt = run([(0.5, "open_hand"), (3, "none"), (99, "fist")])
check("geen hand voor manoeuvre: geen manoeuvre", not any(c[0] in ("tl", "tr", "up") for c in calls))
S.HOOGTE = 0.1
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")])
check("start onder HOOGTE_MIN wordt naar HOOGTE_MIN gezet (de grens geldt altijd)", any("Gestart op 0.30 m" in l for l in logs), logs)
S.HOOGTE = 0.5
S.HOOGTE_MAX = 0.6
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "three_fingers"), (99, "fist")])
check("knikken past niet onder HOOGTE_MAX: niet gestart", not any(c[0] == "up" for c in calls) and any("HOOGTE_MAX" in l for l in logs), logs)
S.HOOGTE_MAX = 0.9
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")], MAX_TIJD=20)
check("te weinig vliegtijd over: geen manoeuvre", not any(c[0] == "tl" for c in calls) and any("vliegtijd" in l for l in logs), logs)
S.MAX_TIJD = 90
S.MAX_MANOEUVRE = 5
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "open_hand")])
check("manoeuvre te lang (8 s draaien, max 5 s): fout, dus landen", isinstance(why, S.ManoeuvreTeLang), why)
S.MAX_MANOEUVRE = 25
S.DRAAI_SNELHEID = 500
why, calls, *_ = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")])
check("draaisnelheid nooit boven DRAAI_MAX", ("tl", 360, 90) in calls, calls)
S.DRAAI_SNELHEID = 45
why, calls, logs, dt = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")])
t_end = dt
check("timers stonden stil tijdens de draai (8 s): geen hand-landing", why == "vuist")
# geen hand-timer tijdens manoeuvre: hand verdwijnt precies na de start
why, calls, logs, dt = run([(0.5, "open_hand"), (2.0, "one_finger"), (99, "none")])
check("na de draai begint de geen-hand-timer opnieuw (6 s extra, niet meteen landen)", isinstance(why, str) and "geen hand" in why and dt > 0.5 + 0.8 + 8 + 5.5, f"{why} {dt}")
why, calls, logs, dt = run([(0.5, "open_hand"), (2.0, "one_finger"), (99, None)])
check("na de draai begint ook de controle op herkenning opnieuw", isinstance(why, str) and "herkenning" in why and dt > 0.5 + 0.8 + 1 + 8, f"{why} {dt}")
class Stuk(MC):
    def turn_left(self, a, rate=72): raise OSError("radio weg")
S0 = S.manoeuvre
k = Klok(); mcs = Stuk(k)
try:
    S.vlieg(mcs, Cam(k, [(0.5, "open_hand"), (99, "one_finger")]), k.now, k.slaap, lambda *_: None)
    check("fout tijdens een manoeuvre gaat omhoog (landen)", False)
except OSError:
    check("fout tijdens een manoeuvre gaat omhoog (landen)", True)
why, calls, logs, dt = run([(0.5, "open_hand"), (2.0, "one_finger"), (99, "fist")])
check("vuist tijdens het manoeuvre wordt genegeerd tot het klaar is", why == "vuist" and ("tl", 360, 45) in calls)
buf = io.StringIO() if False else None

print("Zichtbaar maken waarom iets niet gebeurt")
S.MANOEUVRES_AAN, S.HOOGTE_CHECK_MANOEUVRE = True, True
why, calls, logs, _ = run([(0.5, "open_hand"), (0.9, "one_finger"), (1.2, "open_hand"), (99, "fist")])
check("elke verandering van het gezien gebaar staat in het logboek met de naam", any("Gezien: open_hand" in l for l in logs) and any("Gezien: one_finger" in l for l in logs) and any("s stabiel" in l for l in logs), logs)
check("te kort vastgehouden: reden met x van y s", any("te kort vastgehouden" in l and "van 0.8 s" in l for l in logs), logs)
why, calls, logs, _ = run([(0.5, "open_hand"), (3, "one_finger"), (12, "open_hand"), (30, "two_fingers"), (99, "fist")], WACHT_MANOEUVRE=50)
check("wachttijd loopt nog: reden in het logboek", any("wachttijd na het vorige manoeuvre" in l for l in logs), logs)
why, calls, logs, _ = run([(0.5, "open_hand"), (30, "one_finger"), (99, "fist")], WACHT_MANOEUVRE=2.0)
check("zelfde gebaar als vorige keer: reden in het logboek", any("zelfde gebaar als vorige keer" in l for l in logs), logs)
why, calls, logs, _ = run([(0.5, "open_hand"), (1.5, "thumb_down"), (1.7, "one_finger"), (30, "one_finger"), (99, "fist")], SNELHEID=0.3, HOOGTE=0.3)
check("na omlaag: nog niet 1 s voorhover, dat staat in het logboek", any("voorhover" in l or "te kort" in l for l in logs), logs)
why, calls, logs, _ = run([(0.5, "open_hand"), (9, "one_finger"), (99, "fist")], hoogte=lambda: 0.2)
check("gemeten hoogte te laag: geblokkeerd met uitleg en bron", not any(c[0] == "tl" for c in calls) and any("lager dan het minimum" in l and "(gemeten)" in l and "HOOGTE_CHECK_MANOEUVRE" in l for l in logs), logs)
why, calls, logs, _ = run([(0.5, "open_hand"), (9, "one_finger"), (99, "fist")], hoogte=lambda: 0.2, HOOGTE_CHECK_MANOEUVRE=False)
check("HOOGTE_CHECK_MANOEUVRE = False: het manoeuvre start wel", any(c[0] == "tl" for c in calls), logs)
S.HOOGTE_CHECK_MANOEUVRE, S.HOOGTE = True, 0.5
why, calls, logs, _ = run([(0.5, "open_hand"), (9, "one_finger"), (99, "fist")], hoogte=lambda: 0.55)
check("gemeten hoogte gaat voor de schatting: manoeuvre start en het logboek zegt gemeten", any(c[0] == "tl" for c in calls) and any("(gemeten)" in l for l in logs), logs)
S.HOOGTE, S.SNELHEID = 0.5, 0.15
why, calls, logs, _ = run([(0.5, "open_hand"), (6, "one_finger"), (99, "fist")], MANOEUVRES_AAN=False)
check("MANOEUVRES_AAN = False: geen manoeuvre, reden in het logboek", not any(c[0] == "tl" for c in calls) and any("staan uit" in l for l in logs), logs)
S.MANOEUVRES_AAN = True
why, calls, logs, _ = run([(0.5, "open_hand"), (3, "unknown"), (5, "thumb_up"), (7, "unknown"), (9, "open_hand"), (11, "fist")])
check("onbekend en duim omhoog laten het script niet landen; alleen een vuist landt", why == "vuist" and any("Gezien: unknown" in l for l in logs), (why, logs))
why, calls, logs, _ = run([(0.5, "open_hand"), (30, "unknown"), (99, "open_hand")], MAX_TIJD=60, GEEN_HAND_LAND=6.0)
check("onbekend is geen 'geen hand': geen landing door geen-hand", not (isinstance(why, str) and "geen hand" in why), why)
check("logboek loopt niet vol: een vastgehouden gebaar geeft hooguit enkele regels", len(logs) < 20, len(logs))

print("Start en droog")
class C2:
    def __init__(self, conn=True, res=True, frame=True): self.c, self.r, self.f = conn, res, frame
    def is_connected(self): return self.c
    def _gesture(self): return {"gesture": "none"} if self.r else None
    def get_frame(self): return 1 if self.f else None
check("alles aan: start mag", S.start_controle(C2(), lambda s: None)[0])
ok, t = S.start_controle(C2(conn=False), lambda s: None)
check("geen deck: stopt met duidelijke tekst", not ok and "AI deck" in t)
ok, t = S.start_controle(C2(res=False), lambda s: None)
check("herkenning uit: stopt met duidelijke tekst", not ok and "Herkenning" in t)
ok, t = S.start_controle(C2(frame=False), lambda s: None)
check("geen beeld: stopt met duidelijke tekst", not ok and "beeld" in t)
check("DROOG staat standaard op True", S.DROOG is True)
import io, contextlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    S.Droog().start_linear_motion(0, 0.15, 0)
check("droog print 'zou nu naar links bewegen'", "zou nu naar links bewegen" in buf.getvalue())
src = open(os.path.join(ROOT, "standaard_scripts", "18_vliegen_op_gebaren.py"), encoding="utf-8").read()
check("alleen bestaande aansturing: MotionCommander, geen eigen setpoints", "MotionCommander" in src and "commander." not in src and "send_" not in src.replace("send_arming_request", ""))
check("niveau staat er (normaal, net als 17)", "Niveau: normaal." in src)

print(f"\n{OK} van {OK + FAIL} gelukt")
sys.exit(1 if FAIL else 0)
