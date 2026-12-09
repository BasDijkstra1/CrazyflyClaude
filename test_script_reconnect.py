"""Test: na een script verbindt de app de drone weer (nagebootste hub en drone, geen radio)."""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui import scripts as S

ok = fail = 0


def check(naam, cond, extra=""):
    global ok, fail
    ok += cond
    fail += not cond
    print(("  OK    " if cond else "  FOUT  ") + naam, "" if cond else extra)


class Drone:
    def __init__(self, results):
        self.scf, self.status, self.results, self.calls = None, "offline", list(results), 0

    def connect(self, quiet=False):
        self.calls += 1
        good = self.results.pop(0) if self.results else False
        if good:
            self.scf, self.status = object(), "connected"
        return good


class Hub:
    def __init__(self, drones):
        self.drones, self.lines = drones, []

    def log(self, text, level="info"):
        self.lines.append((level, text))


async def noop(_):
    pass


def runner(drone):
    hub = Hub({"B": drone})
    r = S.ScriptRunner(hub, False, noop)
    S.RADIO_FREE_WAIT = S.RECONNECT_GAP = 0.01
    r._to_reconnect = ["B"]
    return r, hub


async def main():
    d = Drone([True])
    r, hub = runner(d)
    await r._reconnect_after()
    check("na het script verbindt de drone weer", d.status == "connected" and d.calls == 1)
    check("logregel bij het opnieuw verbinden", any("opnieuw verbinden" in t for _, t in hub.lines))
    check("lijst is leeg na gebruik", r._to_reconnect == [])

    d = Drone([False, False, True])
    r, hub = runner(d)
    await r._reconnect_after()
    check("tweede en derde poging als de eerste mislukt", d.status == "connected" and d.calls == 3)
    check("elke mislukte poging staat in het logboek", sum("mislukt" in t for _, t in hub.lines) == 2)

    d = Drone([False] * 5)
    r, hub = runner(d)
    await r._reconnect_after()
    check("blijft het mislukken: duidelijke melding met wat te doen", d.calls == S.RECONNECT_TRIES and hub.lines[-1][0] == "error" and "Verbinden" in hub.lines[-1][1])

    d = Drone([True])
    r, hub = runner(d)
    r._to_reconnect = []
    await r._reconnect_after()
    check("drone die niet voor het script verbonden was blijft met rust", d.calls == 0)

    d = Drone([True])
    d.status, d.scf = "connected", object()
    r, hub = runner(d)
    await r._reconnect_after()
    check("al verbonden: niets doen", d.calls == 0)

    d = Drone([True])
    r, hub = runner(d)
    r.running = lambda: True
    await r._reconnect_after()
    check("nieuw script al bezig: niet verbinden (radio is van het script)", d.calls == 0)

    d = Drone([True])
    r, hub = runner(d)
    r.sim = True
    await r._reconnect_after()
    check("simulatie: niets doen", d.calls == 0)


asyncio.run(main())
print(f"\n{ok} van {ok + fail} gelukt")
sys.exit(1 if fail else 0)
