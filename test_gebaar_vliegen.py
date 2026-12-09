"""Tests voor standaard_scripts/18_vliegen_op_gebaren.py: nagemaakte gebaren, klok en drone. Er vliegt niets.

    python test_gebaar_vliegen.py
"""
import importlib.util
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
    def __init__(self): self.calls = []
    def stop(self): self.calls.append(("stop",))
    def start_linear_motion(self, vx, vy, vz, r=0.0): self.calls.append(("v", round(vx, 3), round(vy, 3), round(vz, 3)))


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


def run(plan, boom=None, **cfg):
    for k, v in cfg.items():
        setattr(S, k, v)
    k, mc, logs = Klok(), MC(), []
    cam = Cam(k, plan, boom)
    try:
        why = S.vlieg(mc, cam, k.now, k.slaap, logs.append)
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
why, calls, *_ = run([(2, "point_up"), (99, "fist")])
check("wijzen omhoog: z positief", any(c[0] == "v" and c[3] > 0 for c in calls))
why, calls, *_ = run([(1.2, "point_down"), (99, "fist")])
check("wijzen omlaag: z negatief", any(c[0] == "v" and c[3] < 0 for c in calls))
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
why, calls, logs, _ = run([(30, "point_up"), (99, "fist")], SNELHEID=0.3, MAX_STUK=100, HOOGTE=0.5, HOOGTE_MAX=0.9)
check("omhoog stopt tegen HOOGTE_MAX", any("grens" in l for l in logs) and calls.count(("stop",)) >= 1, logs)
why, calls, logs, _ = run([(30, "point_down"), (99, "fist")], SNELHEID=0.3, MAX_STUK=100, HOOGTE=0.5, HOOGTE_MIN=0.3)
check("omlaag stopt tegen HOOGTE_MIN", any("grens" in l for l in logs))
S.HOOGTE_MAX, S.HOOGTE_MIN, S.SNELHEID, S.MAX_STUK = 5.0, 0.0, 0.15, 3.0
why, calls, logs, _ = run([(30, "point_up"), (99, "fist")], MAX_STUK=100, SNELHEID=0.3, HOOGTE_MAX=5.0)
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
