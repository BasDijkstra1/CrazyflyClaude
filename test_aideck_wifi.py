"""
Test van het automatisch verbinden met het wifi van het AI deck en van de wachttijden bij opnieuw verbinden.
Met een nagebouwde nmcli: er wordt geen echt netwerk aangeraakt.

    python test_aideck_wifi.py
"""

import socket
import sys
import threading

from gui import aideck_nc
from gui.aideck_wifi import SSID, WifiError, WifiManager

RESULTS = []


def check(name, cond, extra=""):
    RESULTS.append(bool(cond))
    print(f"  {'OK  ' if cond else 'FOUT'}  {name}" + (f"  ({extra})" if extra and not cond else ""))


class FakeNmcli:
    """Antwoorden per soort opdracht; onthoudt alle opdrachten."""

    def __init__(self, active="Thuis:802-11-wireless:wlp2s0\n", up=(0, "", ""), connect=(0, "", ""), ip_after=1,
                 missing=False):
        self.calls, self.active, self.up, self.connect, self.ip_after, self.missing = [], active, up, connect, ip_after, missing
        self.ip_polls = 0

    def __call__(self, args, timeout):
        self.calls.append(args)
        assert args[0] == "nmcli" and isinstance(timeout, (int, float)) and timeout > 0
        if self.missing:
            raise WifiError("nmcli (NetworkManager) is niet gevonden")
        if "--active" in args:
            return 0, self.active, ""
        if "IP4.ADDRESS" in args:
            self.ip_polls += 1
            return 0, ("192.168.4.2/24\n" if self.ip_polls >= self.ip_after else ""), ""
        if args[-3:-1] == ["wifi", "connect"] or "wifi" in args:
            return self.connect
        if "up" in args:
            return self.up
        return 1, "", "onbekend"

    def ups(self):
        return [c for c in self.calls if "up" in c or "connect" in c]


def manager(fake, linux=True):
    logs = []
    t = [0.0]

    def sleep(s):
        t[0] += s
    m = WifiManager(run=fake, log=lambda text, level="info": logs.append((level, text)), linux=linux,
                    clock=lambda: t[0], sleep=sleep)
    return m, logs


print("Wifi van het AI deck")

f = FakeNmcli(ip_after=3)
m, logs = manager(f)
check("verbindt met een opgeslagen profiel en wacht op een IP in 192.168.4.x", m.join() and f.ip_polls == 3)
check("onthoudt de oude wifi-verbinding", m.previous == "Thuis")
check("meldt dat de pc geen internet heeft", m.no_internet and "geen internet" in m.note)
check("eerste opdracht is het profiel aideck-nanocockpit",
      ["nmcli", "--wait", "15", "connection", "up", "id", SSID] in f.calls)
f.calls.clear()
m.restore()
check("camera uit: oorspronkelijke verbinding terug", f.calls == [["nmcli", "connection", "up", "id", "Thuis"]], f.calls)
check("na herstellen geen internetmelding meer", not m.no_internet and m.note == "")
f.calls.clear()
m.restore()
check("tweede restore doet niets", f.calls == [])

f = FakeNmcli(up=(10, "", "Error: unknown connection 'aideck-nanocockpit'."))
m, _ = manager(f)
check("geen profiel: probeert een open netwerk", m.join() and any(c[-3:] == ["wifi", "connect", SSID] for c in f.calls))

f = FakeNmcli(up=(1, "", "Error: Connection activation failed: Not authorized to control networking."))
m, logs = manager(f)
check("Not authorized: geen tweede poging, duidelijke melding", not m.join() and len(f.ups()) == 1
      and "README" in m.note and "handmatig" in m.note, m.note)
check("Not authorized staat in het logboek", any("README" in t for _, t in logs))
check("na mislukken niets te herstellen", (m.restore(), f.calls[-1:] != [["nmcli", "connection", "up", "id", "Thuis"]])[1])

f = FakeNmcli(up=(10, "", "unknown"), connect=(1, "", "Error: Connection activation failed: Secrets were required, but not provided."))
m, _ = manager(f)
check("wachtwoord nodig: meldt dat", not m.join() and "wachtwoord" in m.note, m.note)

f = FakeNmcli(up=(10, "", "unknown"), connect=(10, "", "Error: No Wi-Fi device found."))
m, _ = manager(f)
check("geen wifi-adapter: duidelijke melding", not m.join() and "wifi-adapter" in m.note, m.note)

m, logs = manager(FakeNmcli(missing=True))
check("nmcli ontbreekt: melding, geen crash", not m.join() and "nmcli" in m.note)

f = FakeNmcli(active="Kabel:802-3-ethernet:enp3s0\n")
m, _ = manager(f)
check("alleen kabel: niets te herstellen en internet blijft", m.join() and m.previous is None and not m.no_internet)
f.calls.clear()
m.restore()
check("kabel: restore voert geen nmcli uit", f.calls == [])

f = FakeNmcli(active=f"{SSID}:802-11-wireless:wlp2s0\n")
m, _ = manager(f)
check("deck-wifi al actief: geen nieuwe verbinding, geen herstel", m.join() and not f.ups() and m.previous is None)

f = FakeNmcli(active="Thuis wifi\\: 5G:802-11-wireless:wlp2s0\n")
m, _ = manager(f)
m.join()
check("naam met dubbele punt wordt goed gelezen", m.previous == "Thuis wifi: 5G", m.previous)

f = FakeNmcli(active="-rm -rf:802-11-wireless:wlp2s0\n")
m, _ = manager(f)
check("naam die met '-' begint wordt geweigerd", not m.join() and not f.ups() and "veilig" in m.note)

f = FakeNmcli(ip_after=999)
m, _ = manager(f)
check("geen IP binnen 15 s: melding, geen herstel nodig", not m.join() and "IP-adres" in m.note and not m.joined)

f = FakeNmcli()
m, _ = manager(f, linux=False)
check("niet Linux: doet niets", not m.join() and f.calls == [] and (m.restore(), f.calls == [])[1])

ev = threading.Event()
ev.set()
f = FakeNmcli(ip_after=999)
m, _ = manager(f)
check("stoppen tijdens het wachten op een IP breekt af", not m.join(ev))

print("Wachttijden bij opnieuw verbinden")


class FakeStop:
    def __init__(self, n):
        self.n, self.waits = n, []

    def is_set(self):
        return len(self.waits) >= self.n

    def wait(self, s):
        self.waits.append(s)


real = socket.create_connection
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(OSError("no route"))
try:
    cam = aideck_nc.NanoCamera()
    cam.wifi_auto = False
    stop = FakeStop(6)
    cam._run(stop, "192.168.4.1", 5000)
finally:
    socket.create_connection = real
check("eerste poging na sluiting na 3 s, daarna oplopend", stop.waits == [3, 5, 10, 20, 30, 30], stop.waits)

st = aideck_nc.NanoCamera().status()
check("status bevat wifi-melding en internetvlag", "wifi_note" in st and st["no_internet"] is False)

failed = RESULTS.count(False)
print(f"\n{len(RESULTS) - failed} van {len(RESULTS)} gelukt")
sys.exit(1 if failed else 0)
