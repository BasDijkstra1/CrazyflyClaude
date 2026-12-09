"""
Hulpje voor scripts in het control panel.

    import cf_script
    uri = cf_script.uri("A")            # radio-adres van drone A uit de instellingen
    cf_script.cache()                   # map voor de cache van cflib (dezelfde als het paneel)
    cf_script.stop_if_sim()             # scripts met een echte drone stoppen netjes in simulatie
    cf_script.camera.get_frame()        # BETA: camerabeeld van het AI-deck (zie de docstring van camera)

Buiten het panel (gewoon `python script.py`) staat er een standaardadres in.
"""

import json
import os
import sys
import urllib.request

DEFAULT_URI = "radio://0/80/2M/E7E7E7E7E7"


def drones():
    """{'A': 'radio://...', 'B': ...} uit de instellingen van het panel."""
    try:
        return json.loads(os.environ.get("CF_DRONES", "{}"))
    except ValueError:
        return {}


def uri(name=None):
    d = drones()
    if os.environ.get("CF_SCRIPT_SIM") == "1":
        print("Simulatie: het script vliegt met een nagebootste drone op het scherm")
        return d.get(name, DEFAULT_URI) if name else DEFAULT_URI
    if not d:
        print(f"Geen drone in het paneel, standaardadres {DEFAULT_URI}")
        return DEFAULT_URI
    if name is None:
        name = next(iter(d))
    if name not in d:
        raise SystemExit(f"Onbekende drone '{name}'. Kies uit: {', '.join(d)}")
    # Verbinden kan de eerste keer een paar seconden duren; zo zie je dat het script bezig is
    print(f"Verbinden met drone {name} ({d[name]})…")
    return d[name]


def cache():
    """Map voor de cache van cflib. In het paneel dezelfde als die van het paneel: dan hoeft de drone
    zijn lijst met parameters en logwaarden niet elke keer opnieuw te sturen (dat duurt seconden)."""
    return os.environ.get("CF_CACHE") or "./cache"


def simulated():
    return os.environ.get("CF_SIM") == "1"


def stop_if_sim():
    if simulated():
        print("Het panel draait in simulatie (--sim): dit script heeft een echte drone nodig.")
        sys.exit(0)


class _Camera:
    """BETA: camerabeeld van het AI-deck, in scripts.

    Zet het camerabeeld eerst aan in het panel (Instellingen, "AI-deck camerabeeld") en verbind de laptop
    met de wifi "aideck-nanocockpit". Dan:

        import cf_script
        if cf_script.camera.is_connected():
            frame = cf_script.camera.get_frame()   # numpy-array of None
            print(frame.shape)                      # (hoogte, breedte), bijvoorbeeld (244, 324)
            print(frame.mean())                     # gemiddelde helderheid, 0 (zwart) tot 255 (wit)

    get_frame() geeft het laatste beeld als numpy-array van uint8 met vorm (hoogte, breedte): een grijs
    beeld, elke waarde is een helderheid van 0 tot 255. Oudere beelden worden overgeslagen. Er is geen
    camerabeeld (uit, geen AI-deck, geen verbinding of niet in het panel gestart): dan is het resultaat
    None en geeft is_connected() False. Dit is een beta en kan veranderen.
    """

    def _get(self, path):
        base = os.environ.get("CF_PANEL_URL")
        if not base:
            return None
        try:
            return urllib.request.urlopen(base + path, timeout=2)
        except OSError:
            return None

    def is_connected(self):
        """True als het AI-deck op dit moment beelden stuurt."""
        r = self._get("/api/aideck/status")
        if r is None:
            return False
        with r:
            try:
                s = json.loads(r.read())
            except ValueError:
                return False
        return s.get("state") == "connected" and s.get("seq", 0) > 0

    def get_frame(self):
        """Laatste beeld als numpy-array (hoogte, breedte), uint8, grijs, of None."""
        r = self._get("/api/aideck/raw")
        if r is None:
            return None
        with r:
            if r.status != 200:
                return None
            import numpy as np
            h, w = int(r.headers["X-Height"]), int(r.headers["X-Width"])
            return np.frombuffer(r.read(), dtype=np.uint8).reshape(h, w).copy()

    def _gesture(self):
        """Uitkomst van de herkenning (beta) of None als die uit staat of niets ziet."""
        r = self._get("/api/gesture/status")
        if r is None:
            return None
        with r:
            try:
                st = json.loads(r.read())
            except ValueError:
                return None
        return st.get("result") if st.get("state") == "running" else None

    def get_gesture(self):
        """Herkend gebaar als tekst ("open_hand", "fist", "thumb_up", "thumb_down", "one_finger", "two_fingers", "three_fingers",
        "four_fingers", "point_left", "point_right", "point_down", "unknown"), of None bij geen hand, geen beeld of als de herkenning uit staat.

        BETA, alleen tonen: zet de herkenning eerst aan in het paneel (knop "Herkenning (beta)" bij het camerabeeld).
        """
        r = self._gesture()
        g = r.get("gesture") if r else None
        return None if g in (None, "none") else g

    def face_present(self):
        """True als er een gezicht te zien is (alleen opmerken, geen herkenning van personen). False bij geen gezicht, of als
        de herkenning of de gezichtsdetectie uit staat. BETA: zet de herkenning eerst aan in het paneel."""
        r = self._gesture()
        return bool(r and r.get("face") and r["face"].get("present"))


camera = _Camera()
