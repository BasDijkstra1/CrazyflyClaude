"""
BETA: automatisch verbinden met het wifi van het AI-deck ("aideck-nanocockpit") via NetworkManager (nmcli).

- Alleen Linux. Op andere systemen doet dit niets.
- Camera aan: de actieve wifi-verbinding wordt onthouden, daarna verbindt de pc met het deck. Camera uit: de
  oorspronkelijke wifi-verbinding komt terug. Was er geen wifi actief (of alleen een kabel), dan wordt niets hersteld.
- nmcli draait zonder shell en met een time-out. Netwerknamen worden gecontroleerd voordat ze naar nmcli gaan.
- Geen wachtwoorden in de repo of in deze code. Is er een wachtwoord nodig, dan meldt het paneel dat.
- Alle nmcli-aanroepen lopen via één uitvoerder (run), zodat de logica te testen is zonder echt netwerk.
"""

import json
import os
import re
import subprocess
import sys
import threading
import time

SSID = "aideck-nanocockpit"
IP_PREFIX = "192.168.4."
JOIN_WAIT = 15.0          # s wachten op een IP-adres in 192.168.4.x
UP_TIMEOUT = 25           # s voor één nmcli-opdracht die een verbinding opzet
SHORT_TIMEOUT = 8         # s voor opdrachten die alleen lezen of terugzetten
WIFI_TYPES = ("802-11-wireless", "wifi")
WIRED_TYPES = ("802-3-ethernet", "ethernet")


class WifiError(Exception):
    """Wifi verbinden lukt niet. De tekst is bedoeld voor het paneel en het logboek."""


def default_run(args, timeout):
    """nmcli uitvoeren zonder shell. Geeft (returncode, stdout, stderr). Time-out of ontbrekend programma geeft WifiError."""
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, shell=False)
    except FileNotFoundError:
        raise WifiError("nmcli (NetworkManager) is niet gevonden")
    except subprocess.TimeoutExpired:
        raise WifiError("nmcli reageerde niet op tijd")
    except OSError as e:
        raise WifiError(f"nmcli starten lukte niet ({e})")
    return p.returncode, p.stdout, p.stderr


def split_terse(line):
    """Een regel van nmcli -t splitsen op ':' (een ':' in een naam staat als '\\:')."""
    return [f.replace("\\:", ":").replace("\\\\", "\\") for f in re.split(r"(?<!\\):", line)]


def safe_name(name):
    """Een netwerknaam is pas veilig als hij geen stuurtekens bevat, niet met '-' begint en niet te lang is."""
    return bool(name) and len(name) <= 128 and not name.startswith("-") and name.isprintable()


def explain_failure(err):
    """Een fout van nmcli in gewone taal. Geeft de tekst voor het paneel."""
    e = (err or "").lower()
    if "not authorized" in e or "not authorised" in e:
        return ("NetworkManager weigert: deze service mag het netwerk niet bedienen (geen bureaubladsessie). "
                "Zie README, sectie \"AI deck (beta)\" voor de optionele polkit-regel. Verbind nu handmatig met "
                f"{SSID}")
    if "no wi-fi device" in e or "no wifi device" in e or "device not found" in e or "no suitable device" in e:
        return f"Geen wifi-adapter gevonden. Verbind handmatig met {SSID}"
    if "secrets were required" in e or "password" in e or "802-1x" in e or "no secrets" in e:
        return f"{SSID} vraagt een wachtwoord. Verbind één keer handmatig, dan onthoudt NetworkManager het"
    if "no network with ssid" in e or "not found" in e:
        return f"Netwerk {SSID} niet gevonden. Staat de drone aan, en is het deck al opgestart?"
    return f"Verbinden met {SSID} lukte niet. Verbind handmatig"


class WifiManager:
    def __init__(self, run=None, log=None, linux=None, clock=time.monotonic, sleep=None, state_path=None):
        self._run = run or default_run
        self._log = log or (lambda text, level="info": None)
        self.linux = sys.platform.startswith("linux") if linux is None else linux
        self._clock = clock
        self._sleep = sleep
        self._lock = threading.Lock()
        self.previous = None     # naam van de wifi-verbinding die terug moet komen (None: niets terugzetten)
        self.joined = False      # de pc zit nu (door ons) op het deck-wifi
        self.wired = False       # er is ook een kabelverbinding actief (dan blijft internet er gewoon)
        self.note = ""           # laatste melding voor het paneel
        self._state_path = state_path   # bestand waarin de vorige verbinding staat, zodat een herstart hem niet kwijtraakt
        self._set_previous(self._load_previous(), save=False)

    @property
    def pending(self):
        """True zolang er een wifi-verbinding is die nog terug moet komen."""
        return self.previous is not None

    def _load_previous(self):
        if not self._state_path:
            return None
        try:
            with open(self._state_path, encoding="utf-8") as f:
                name = json.load(f).get("previous")
        except (OSError, ValueError, AttributeError):
            return None
        return name if isinstance(name, str) and safe_name(name) else None

    def _set_previous(self, name, save=True):
        self.previous = name
        if not (save and self._state_path):
            return
        try:
            if name is None:
                if os.path.exists(self._state_path):
                    os.remove(self._state_path)
            else:
                os.makedirs(os.path.dirname(self._state_path) or ".", exist_ok=True)
                with open(self._state_path, "w", encoding="utf-8") as f:
                    json.dump({"previous": name}, f)
        except OSError as e:
            self._log(f"Wifi: de vorige verbinding kon niet worden bewaard ({e})", "warn")

    @property
    def no_internet(self):
        return self.joined and not self.wired

    # ------------------------------------------------------------ nmcli

    def _nmcli(self, *args, timeout=SHORT_TIMEOUT):
        return self._run(["nmcli", *args], timeout)

    def _active(self):
        """[(naam, type, apparaat)] van de actieve verbindingen."""
        rc, out, err = self._nmcli("-t", "-f", "NAME,TYPE,DEVICE", "connection", "show", "--active")
        if rc != 0:
            raise WifiError(explain_failure(err) if err.strip() else "NetworkManager antwoordt niet")
        rows = [split_terse(line) for line in out.splitlines() if line.strip()]
        return [(r[0], r[1], r[2] if len(r) > 2 else "") for r in rows if len(r) >= 2]

    def _has_ip(self):
        rc, out, _ = self._nmcli("-t", "-g", "IP4.ADDRESS", "connection", "show", "id", SSID)
        return rc == 0 and any(a.strip().startswith(IP_PREFIX) for a in out.splitlines())

    def _wait(self, seconds):
        (self._sleep or time.sleep)(seconds)

    # ------------------------------------------------------------ aan en uit

    def join(self, stop=None):
        """
        Verbindt met het deck-wifi en wacht tot er een IP-adres in 192.168.4.x is. Geeft True als de pc verbonden is.
        Mislukt het, dan staat de reden in self.note en gaat de camera gewoon door (handmatig verbinden werkt dan nog).
        """
        if not self.linux:
            return False
        with self._lock:
            try:
                return self._join(stop)
            except WifiError as e:
                self.note = str(e)
                self._log(f"AI deck wifi: {e}", "warn")
                return False

    def _join(self, stop):
        active = self._active()
        wifi = next((n for n, t, _ in active if t in WIFI_TYPES), None)
        self.wired = any(t in WIRED_TYPES for _, t, _ in active)
        if wifi != SSID:
            if wifi is not None and not safe_name(wifi):
                raise WifiError("De naam van je huidige wifi bevat tekens die ik niet veilig kan terugzetten. "
                                f"Verbind handmatig met {SSID}")
            prior = self.previous
            if wifi is not None:       # was het deck-wifi al actief of is er geen wifi, dan blijft previous zoals het was
                self._set_previous(wifi)
            self._log(f"AI deck wifi: huidige verbinding {wifi or 'geen wifi'}, verbinden met {SSID}")
            rc, _, err = self._nmcli("--wait", str(int(JOIN_WAIT)), "connection", "up", "id", SSID, timeout=UP_TIMEOUT)
            if rc != 0 and not ("not authorized" in err.lower() or "not authorised" in err.lower()):
                self._log(f"AI deck wifi: geen opgeslagen profiel of mislukt ({err.strip()[:120]}), probeer een open netwerk")
                rc, _, err = self._nmcli("--wait", str(int(JOIN_WAIT)), "device", "wifi", "connect", SSID,
                                         timeout=UP_TIMEOUT)
            if rc != 0:
                self._set_previous(prior)      # de oude wifi is niet verlaten: niets terug te zetten
                raise WifiError(explain_failure(err))
        end = self._clock() + JOIN_WAIT
        while not self._has_ip():
            if (stop is not None and stop.is_set()) or self._clock() >= end:
                if stop is not None and stop.is_set():
                    return False
                raise WifiError(f"Verbonden met {SSID}, maar geen IP-adres in {IP_PREFIX}x gekregen")
            self._wait(1.0)
        self.joined = True
        self.note = "De pc is verbonden met het wifi van het AI deck en heeft daardoor geen internet" \
            if not self.wired else ""
        self._log(f"AI deck wifi: verbonden met {SSID}")
        return True

    def restore(self):
        """
        Zet de oorspronkelijke wifi-verbinding terug. Geen voorwaarde dat de verbinding met het deck gelukt was:
        zodra we de oude wifi hebben verlaten (ook als het IP-adres uitbleef of Uit tijdens het verbinden kwam) moet hij terug.
        Mislukt het, dan blijft de naam bewaard (ook na een herstart) en staat het handmatige commando in de melding.
        """
        if not self.linux:
            return
        with self._lock:
            prev, was_joined = self.previous, self.joined
            self.joined = False
            if prev is None:
                if was_joined:
                    self._log("Wifi: er was geen eerdere wifi-verbinding, niets terug te zetten")
                self.note = ""
                return
            self.note = f"Wifi wordt teruggezet naar {prev}…"
            self._log(f"Wifi terugzetten naar {prev}")
            try:
                if not any(n == prev and t in WIFI_TYPES for n, t, _ in self._active()):
                    rc, _, err = self._nmcli("connection", "up", "id", prev, timeout=UP_TIMEOUT)
                    if rc != 0:
                        raise WifiError(err.strip()[:120] or f"nmcli gaf code {rc}")
            except WifiError as e:
                self.note = (f"Wifi terugzetten naar {prev} mislukt ({e}). Zet het handmatig terug met: "
                             f'nmcli connection up id "{prev}"')
                self._log(self.note, "warn")
                return
            self._set_previous(None)
            self.note = ""
            self._log(f"Wifi hersteld: {prev}")
