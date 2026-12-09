"""
BETA: beheert het losse herkenningsproces (tools/gesture_worker.py) voor gebaren en gezichten. Alleen tonen, niets naar de drone.

De app heeft mediapipe niet nodig: het proces draait met de Python van .venv-gebaren (config.GESTURE_PYTHON). Het haalt zijn
beelden bij de app op (geen eigen verbinding met het deck) en stuurt de uitkomst als JSON-regels terug. Alles hier is
defensief: een ontbrekende map, een ontbrekend pakket of een crash zet alleen de herkenning op "error" met een melding.
"""

import atexit
import collections
import json
import os
import subprocess
import sys
import threading
import time

import config

WORKER = os.path.join(config.ROOT, "tools", "gesture_worker.py")
STALE = 3.0               # s: een resultaat dat ouder is telt niet meer
NO_PYTHON = ("De herkenning heeft .venv-gebaren nodig, maar {path} bestaat niet. Maak hem aan: python3 -m venv .venv-gebaren && "
             ".venv-gebaren/bin/pip install -r requirements-gebaren-beta.txt (zie README, Handgebaren). De app werkt gewoon verder.")


class GestureRunner:
    def __init__(self, url_fn, python=None, worker=None, log=None, args=None):
        self.url_fn = url_fn                          # geeft het adres van de app, bijv. http://127.0.0.1:8080
        self.python = python or config.GESTURE_PYTHON
        self.worker = worker or WORKER
        self.args = list(args or [])
        self._log = log or (lambda text, level="info": None)
        self._lock = threading.Lock()
        self.proc = None
        self.state, self.note, self.info = "off", "", ""     # info: welke versie van de logica en welk profiel de worker draait
        self._killer, self._fps_logged = None, False
        self.result, self.stamp = None, 0.0
        self._gen = 0
        self._tail = collections.deque(maxlen=5)
        atexit.register(self.stop, True)

    # ---- aan en uit

    def start(self):
        """Zet de herkenning aan. Komt altijd meteen terug; een fout staat in note, de app blijft werken."""
        with self._lock:
            old, self.proc = self.proc, None
            self._gen += 1
        if old is not None:                       # een oude worker altijd eerst stoppen, ook als hij nog leeft
            self._kill(old)
        if self._killer is not None:              # en wachten tot een eerder gestarte stop klaar is
            self._killer.join(5)
        with self._lock:
            if not os.path.isfile(self.python):
                self.state, self.note, self.result = "error", NO_PYTHON.format(path=self.python), None
                self._log(f"Herkenning: {self.note}", "warn")
                return
            try:
                self.proc = subprocess.Popen([self.python, self.worker, "--url", self.url_fn(), *self.args],
                                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             text=True, encoding="utf-8", errors="replace", cwd=config.ROOT)
            except OSError as e:
                self.state, self.note, self.result, self.proc = "error", f"het herkenningsproces starten mislukte ({e})", None, None
                self._log(f"Herkenning: {self.note}", "warn")
                return
            self._gen += 1
            self.state, self.note, self.result, self.stamp = "starting", "Herkenning start…", None, 0.0
            self._tail.clear()
            self.info, self._fps_logged = "", False
            threading.Thread(target=self._read, args=(self.proc, self._gen), daemon=True, name="gesture-reader").start()
        self._log("Herkenning (beta) aan")

    def stop(self, blocking=False):
        """Zet de herkenning uit en zorgt dat het proces weg is. Zonder blocking: het doden gebeurt op de achtergrond."""
        with self._lock:
            proc, self.proc = self.proc, None
            self._gen += 1                            # de lezer van dit proces mag de status niet meer aanpassen
            was_on = self.state != "off"
            self.state, self.note, self.result = "off", "", None
        if proc is not None:
            if blocking:
                self._kill(proc)
            else:
                self._killer = threading.Thread(target=self._kill, args=(proc,), daemon=True, name="gesture-kill")
                self._killer.start()
        if was_on:
            self._log("Herkenning (beta) uit")

    @staticmethod
    def _kill(proc):
        if proc.poll() is not None:
            return
        try:
            proc.terminate()
            try:
                proc.wait(1.5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(2)
        except OSError:
            pass

    # ---- uitlezen

    def _read(self, proc, gen):
        try:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    msg = json.loads(line)
                    if not isinstance(msg, dict):
                        raise ValueError
                except ValueError:
                    self._tail.append(line[:200])     # een Python-foutmelding of iets anders: bewaren voor de melding
                    continue
                with self._lock:
                    if gen != self._gen:
                        return
                    if "error" in msg:
                        self.state, self.note, self.result = "error", str(msg["error"]), None
                        self._log(f"Herkenning: {self.note}", "warn")
                    elif msg.get("event") == "start":
                        self.state, self.note, self.info = "running", str(msg.get("note") or ""), str(msg.get("info") or "")
                        if self.info:
                            self._log(f"Herkenning draait: {self.info}")
                        if self.note:
                            self._log(f"Herkenning: {self.note}", "warn")
                    else:
                        self.state, self.result, self.stamp = "running", msg, time.monotonic()
                        if not self._fps_logged and msg.get("fps"):
                            self._fps_logged = True
                            self._log(f"Herkenning: {msg['fps']} beelden per seconde verwerkt (een gebaar telt na "
                                      f"{self.args[1] if len(self.args) > 1 else 8} gelijke beelden)")
        except (OSError, ValueError):
            pass
        code = proc.wait()
        with self._lock:
            if gen != self._gen or self.state == "error":
                return                                # bewust gestopt, of er staat al een duidelijke fout
            tail = " | ".join(self._tail)
            self.state, self.result = "error", None
            self.note = f"De herkenning is gestopt (code {code})" + (f": {tail}" if tail else "")
            self._log(f"Herkenning: {self.note}", "warn")

    def status(self, camera_on=True):
        """Voor het paneel en voor scripts. Staat de camera uit, dan stopt de herkenning ook (geen proces laten staan)."""
        if not camera_on and (self.state != "off" or self.proc is not None):
            self.stop()
        with self._lock:
            fresh = self.result is not None and time.monotonic() - self.stamp < STALE
            return {"enabled": self.state in ("starting", "running"), "state": self.state, "note": self.note, "info": self.info,
                    "result": self.result if fresh else None}
