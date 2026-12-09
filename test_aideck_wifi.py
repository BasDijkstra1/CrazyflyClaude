"""
Test van het automatisch verbinden met het wifi van het AI deck en van de wachttijden bij opnieuw verbinden.
Met een nagebouwde nmcli: er wordt geen echt netwerk aangeraakt.

    python test_aideck_wifi.py
"""

import os
import socket
import sys
import tempfile
import threading
import time

from gui import aideck_nc
from gui.aideck_wifi import SSID, WifiError, WifiManager

RESULTS = []


def check(name, cond, extra=""):
    RESULTS.append(bool(cond))
    print(f"  {'OK  ' if cond else 'FOUT'}  {name}" + (f"  ({extra})" if extra and not cond else ""))


class FakeNmcli:
    """Antwoorden per soort opdracht; onthoudt alle opdrachten."""

    def __init__(self, active="Thuis:802-11-wireless:wlp2s0\n", up=(0, "", ""), connect=(0, "", ""), ip_after=1,
                 missing=False, delay=None):
        self.delay = delay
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
        if "wifi" in args:
            return self.connect
        if "up" in args:
            if self.delay is not None:
                self.delay.wait(10)
            if self.up[0] == 0:
                self.active = f"{args[-1]}:802-11-wireless:wlp2s0\n"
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
check("camera uit: oorspronkelijke verbinding terug", f.calls[-1] == ["nmcli", "connection", "up", "id", "Thuis"], f.calls)
check("herstel is gelogd", any("Wifi terugzetten naar Thuis" in t for _, t in logs) and any("Wifi hersteld" in t for _, t in logs))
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
n = len(f.calls)
m.restore()
check("na mislukken niets te herstellen", len(f.calls) == n and m.previous is None)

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
check("geen IP binnen 15 s: melding", not m.join() and "IP-adres" in m.note and not m.joined)
f.calls.clear()
m.restore()
check("geen IP: de oude wifi komt toch terug", ["nmcli", "connection", "up", "id", "Thuis"] in f.calls and m.previous is None, f.calls)

f = FakeNmcli()
m, logs = manager(f)
m.join()
f.up = (4, "", "Error: Connection activation failed: No suitable device")
m.restore()
check("herstel mislukt: melding met handmatig commando", 'nmcli connection up id "Thuis"' in m.note and m.pending, m.note)
check("herstel mislukt staat als waarschuwing in het logboek", any(l == "warn" and "Thuis" in t for l, t in logs))

path = os.path.join(tempfile.mkdtemp(prefix="cf_wifi_"), "vorige.json")
f = FakeNmcli()
m, _ = WifiManager(run=f, log=lambda *a: None, linux=True, clock=lambda: 0.0, sleep=lambda s: None, state_path=path), None
m.join()
m2 = WifiManager(run=FakeNmcli(), log=lambda *a: None, linux=True, state_path=path)
check("de vorige verbinding overleeft een herstart", m2.previous == "Thuis" and m2.pending, m2.previous)
m.restore()
check("na herstel staat er niets meer bewaard", not os.path.exists(path))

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

print("Uit reageert meteen")
socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(OSError("no route"))
try:
    gate = threading.Event()
    fake = FakeNmcli(delay=None)
    cam = aideck_nc.NanoCamera(log_fn=lambda t, l="info": camlogs.append(t)) if False else aideck_nc.NanoCamera()
    camlogs = []
    cam._log = lambda t, l="info": camlogs.append(t)
    cam.wifi = WifiManager(run=fake, log=cam._log, linux=True, state_path=None)
    cam.configure(True, "192.168.4.1", 5000, wifi_auto=True)
    for _ in range(100):
        if cam.wifi.joined:
            break
        time.sleep(0.05)
    check("camera aan: wifi verbonden", cam.wifi.joined and cam.state in ("connecting", "no_deck"))
    fake.delay = gate                      # het terugzetten van de wifi is nu traag
    t0 = time.monotonic()
    cam.configure(False, "192.168.4.1", 5000)
    took = time.monotonic() - t0
    check("Uit komt meteen terug terwijl nmcli hangt", took < 0.5 and cam.state == "off" and not cam.enabled, f"{took:.2f}s")
    check("status is meteen off", cam.status()["state"] == "off" and cam.status()["enabled"] is False)
    time.sleep(0.5)
    check("wifi wordt nog hersteld (op de achtergrond)", cam.wifi.pending and "teruggezet" in cam.status()["wifi_note"], cam.status()["wifi_note"])
    gate.set()
    for _ in range(100):
        if not cam.wifi.pending:
            break
        time.sleep(0.05)
    check("daarna is de wifi hersteld", not cam.wifi.pending and fake.active.startswith("Thuis"), fake.active)
    check("logregels voor elke stap", all(any(x in t for t in camlogs) for x in
          ("Verbinding met het AI deck gesloten", "Wifi terugzetten naar Thuis", "Wifi hersteld")), camlogs)

    # mislukte herstelstap: Uit komt ook dan meteen terug, de melding blijft staan
    fake2 = FakeNmcli()
    cam2 = aideck_nc.NanoCamera()
    cam2._log = lambda t, l="info": None
    cam2.wifi = WifiManager(run=fake2, log=cam2._log, linux=True, state_path=None)
    cam2.configure(True, "192.168.4.1", 5000, wifi_auto=True)
    for _ in range(100):
        if cam2.wifi.joined:
            break
        time.sleep(0.05)
    fake2.up = (4, "", "Error: nope")
    t0 = time.monotonic()
    cam2.configure(False, "192.168.4.1", 5000)
    check("Uit met mislukt herstel komt meteen terug", time.monotonic() - t0 < 0.5 and cam2.state == "off")
    time.sleep(0.5)
    check("mislukt herstel: handmatig commando in de status", 'nmcli connection up id "Thuis"' in cam2.status()["wifi_note"], cam2.status()["wifi_note"])

    # Uit terwijl het verbinden met het deck-wifi nog bezig is: de oude wifi moet toch terug
    fake3 = FakeNmcli(delay=threading.Event(), ip_after=999)
    cam3 = aideck_nc.NanoCamera()
    cam3._log = lambda t, l="info": None
    cam3.wifi = WifiManager(run=fake3, log=cam3._log, linux=True, state_path=None)
    cam3.configure(True, "192.168.4.1", 5000, wifi_auto=True)
    time.sleep(0.3)
    cam3.configure(False, "192.168.4.1", 5000)
    fake3.delay.set()
    for _ in range(150):
        if not cam3.wifi.pending:
            break
        time.sleep(0.05)
    check("Uit tijdens het verbinden zet de oude wifi toch terug", not cam3.wifi.pending and fake3.active.startswith("Thuis"), fake3.active)
finally:
    socket.create_connection = real

st = aideck_nc.NanoCamera().status()
check("status bevat wifi-melding en internetvlag", "wifi_note" in st and st["no_internet"] is False)

failed = RESULTS.count(False)
print(f"\n{len(RESULTS) - failed} van {len(RESULTS)} gelukt")
sys.exit(1 if failed else 0)
