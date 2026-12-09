"""
Tests voor de herkenning in de app (beta): het beheer van het losse proces (gui/gesture.py), de worker (zonder mediapipe)
en camera.get_gesture() / face_present() in scripts. Geen echte webcam, deck of mediapipe nodig.

    python test_gebaren_app.py
"""

import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import numpy as np

import gesture_worker as gw
import face_logic as fl
import gesture_logic as g
from gui.gesture import GestureRunner

OK = FAIL = 0


def check(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {name}")
    else:
        FAIL += 1
        print(f"  FOUT  {name} {extra}")


def wait(cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return cond()


tmp = tempfile.mkdtemp(prefix="cf_gest_")


def fake_worker(body):
    path = os.path.join(tmp, f"w{len(os.listdir(tmp))}.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write("import json, sys, time\n" + body)
    return path


RESULT = '{"gesture":"fist","gesture_nl":"vuist","fps":20.0,"w":640,"h":640,"hand":{"x":0.5,"y":0.5,"size":0.2,"distance":"midden","box":[0.4,0.4,0.6,0.6]},"face":{"present":true,"x":0.3,"y":0.3,"size":0.2,"box":[0.2,0.2,0.4,0.4]}}'
RUNNING = fake_worker(f"print(json.dumps({{'event':'start','note':''}}), flush=True)\nwhile True:\n    print('{RESULT}', flush=True)\n    time.sleep(0.1)\n")
logs = []
mk = lambda **kw: GestureRunner(lambda: "http://127.0.0.1:1", log=lambda t, l="info": logs.append((l, t)), **kw)

print("Beheer van het proces")
r = mk(python=os.path.join(tmp, "bestaat-niet", "python"))
r.start()
st = r.status()
check("geen .venv-gebaren: melding met wat er ontbreekt, geen crash", st["state"] == "error" and ".venv-gebaren" in st["note"] and "requirements-gebaren-beta.txt" in st["note"], st["note"])
check("de melding staat ook in het logboek", any(l == "warn" and ".venv-gebaren" in t for l, t in logs))
check("geen proces gestart", r.proc is None and not st["enabled"])

r = mk(python=sys.executable, worker=RUNNING)
check("begint uit", r.status()["state"] == "off" and r.status()["result"] is None)
r.start()
check("wordt running met een resultaat", wait(lambda: r.status()["result"] is not None))
st = r.status()
check("resultaat bevat gebaar, hand en gezicht", st["state"] == "running" and st["result"]["gesture"] == "fist" and st["result"]["face"]["present"] and st["result"]["hand"]["box"])
proc = r.proc
t0 = time.time()
r.stop()
check("stop komt meteen terug en zet de status op uit", time.time() - t0 < 0.5 and r.status()["state"] == "off" and r.status()["result"] is None)
check("het proces is weg na stop", wait(lambda: proc.poll() is not None, 5))
r.start()
wait(lambda: r.status()["result"] is not None)
proc = r.proc
st = r.status(camera_on=False)
check("camera uit stopt de herkenning", st["state"] == "off" and not st["enabled"] and wait(lambda: proc.poll() is not None, 5))
r.start()
wait(lambda: r.status()["result"] is not None)
proc = r.proc
r.stop(blocking=True)
check("stop(blocking) laat geen proces achter", proc.poll() is not None)
r.start()
wait(lambda: r.status()["state"] == "running")
n = len(logs)
p1 = r.proc
r.start()
check("opnieuw starten stopt eerst de oude worker en geeft één nieuw proces", r.proc is not p1 and p1.poll() is not None and r.proc.poll() is None)
INFO = fake_worker("print(json.dumps({'event':'start','note':'','info':'gesture_logic 01-01 00:00:00, profiel aideck'}), flush=True)" + chr(10) + "while True:" + chr(10) + "    print('" + RESULT + "', flush=True)" + chr(10) + "    time.sleep(0.1)" + chr(10))
r2 = mk(python=sys.executable, worker=INFO)
r2.start()
wait(lambda: r2.status()["state"] == "running" and r2.status()["result"] is not None)
check("de worker meldt welke versie en welk profiel draait (in status en logboek)", "gesture_logic" in r2.status()["info"] and any("Herkenning draait: gesture_logic" in t for l, t in logs))
check("de gemeten beelden per seconde staan in het logboek", any("beelden per seconde verwerkt" in t for l, t in logs))
r2.stop(blocking=True)
import config as _c
check("het aantal vereiste beelden staat in config.py (standaard 8)", _c.GESTURE_FRAMES == 8 and "GESTURE_FRAMES" in open(os.path.join(os.path.dirname(__file__), "gui", "server.py"), encoding="utf-8").read())
r.stop(blocking=True)

r = mk(python=sys.executable, worker=fake_worker("print(json.dumps({'error': 'modelbestand voor de hand ontbreekt: x'}), flush=True)\ntime.sleep(0.3)\n"))
r.start()
check("fout van de worker komt als melding in de status", wait(lambda: r.status()["state"] == "error") and "modelbestand" in r.status()["note"], r.status()["note"])
r.stop(blocking=True)
check("na een fout kan je uitzetten en opnieuw proberen", r.status()["state"] == "off")

r = mk(python=sys.executable, worker=fake_worker("raise RuntimeError('kapot')\n"))
r.start()
check("crash van de worker stopt alleen de herkenning, met de Python-fout in de melding",
      wait(lambda: r.status()["state"] == "error") and "kapot" in r.status()["note"] and "code" in r.status()["note"], r.status()["note"])

r = mk(python=sys.executable, worker=fake_worker("print(json.dumps({'event':'start','note':'gezichten uit: modelbestand ontbreekt'}), flush=True)\ntime.sleep(5)\n"))
r.start()
check("waarschuwing bij het starten (bijv. geen gezichtsmodel) blijft zichtbaar", wait(lambda: r.status()["state"] == "running" and "gezichten uit" in r.status()["note"]), r.status()["note"])
r.stop(blocking=True)

r = mk(python=sys.executable, worker=fake_worker("print(json.dumps({'event':'start','note':''}), flush=True)\nprint(json.dumps({'gesture':'fist'}), flush=True)\ntime.sleep(10)\n"))
r.start()
wait(lambda: r.status()["result"] is not None)
check("een oud resultaat telt niet meer", wait(lambda: r.status()["result"] is None, 6))
r.stop(blocking=True)

print("Worker zonder mediapipe")
out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "gesture_worker.py"), "--url", "http://127.0.0.1:1"], capture_output=True, text=True, timeout=30)
try:
    import mediapipe
    have_mp = True
except ImportError:
    have_mp = False
if not have_mp:
    msg = json.loads(out.stdout.strip().splitlines()[-1])
    check("ontbrekend pakket: duidelijke melding en nette stop", out.returncode == 2 and "mediapipe" in msg["error"] and "requirements-gebaren-beta.txt" in msg["error"], out.stdout)
else:
    check("zonder modelbestand: duidelijke melding", out.returncode == 2 and "modelbestand" in out.stdout, out.stdout)
box = gw.norm_bbox([(0.2, 0.3), (0.6, 0.9), (1.2, -0.1)])
check("hand-vak blijft binnen 0 tot 1", box == [0.2, 0.0, 1.0, 0.9], str(box))
check("gezichtsvak in pixels naar 0 tot 1", gw.norm_box((100, 50, 100, 100), 640, 640) == [0.156, 0.078, 0.312, 0.234], str(gw.norm_box((100, 50, 100, 100), 640, 640)))
hs = g.HandState(g.FIST, 0.5, 0.5, 0.2, "midden")
res = gw.build_result(g.FIST, hs, [0, 0, 1, 1], True, True, fl.FaceState(True, .3, .3, .2), [0, 0, .1, .1], 21.04, 640, 640)
check("uitkomst met hand en gezicht", res["gesture"] == "fist" and res["gesture_nl"] == "vuist" and res["hand"]["box"] and res["face"]["present"] and res["fps"] == 21.0)
res = gw.build_result(g.NONE, g.HandState(), None, True, False, fl.FaceState(), None, 5, 640, 640)
check("geen hand en geen gezicht", res["hand"] is None and res["face"]["present"] is False and res["face"]["box"] is None)
check("gezichten uit: face is None", gw.build_result(g.NONE, g.HandState(), None, False, False, fl.FaceState(), None, 5, 1, 1)["face"] is None)

print("Beelden ophalen en scripts (lokale nepserver)")
STATE = {"gesture": {"enabled": True, "state": "running", "note": "", "result": json.loads(RESULT)}, "calls": 0}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/api/aideck/raw":
            if STATE.get("empty"):
                self.send_response(204)
                self.end_headers()
                return
            body = bytes(range(16)) * 16
            self.send_response(200)
            for k, v in (("X-Width", "16"), ("X-Height", "16"), ("X-Seq", "7")):
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/gesture/status":
            body = json.dumps(STATE["gesture"]).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
url = f"http://127.0.0.1:{srv.server_port}"
px, seq = gw.fetch(url, -1)
check("beeld ophalen", px.shape == (16, 16) and px.dtype == np.uint8 and seq == 7)
check("zelfde beeld (zelfde X-Seq) wordt overgeslagen", gw.fetch(url, 7) == (None, 7))
STATE["empty"] = True
check("204 (geen beeld) geeft None", gw.fetch(url, 7)[0] is None)
try:
    gw.fetch("http://127.0.0.1:1", -1)
    check("app weg geeft OSError", False)
except OSError:
    check("app weg geeft OSError", True)

import cf_script
os.environ["CF_PANEL_URL"] = url
check("camera.get_gesture() geeft de naam", cf_script.camera.get_gesture() == "fist")
check("camera.face_present() geeft True", cf_script.camera.face_present() is True)
STATE["gesture"]["result"]["gesture"] = "none"
STATE["gesture"]["result"]["face"]["present"] = False
check("geen hand geeft None, geen gezicht False", cf_script.camera.get_gesture() is None and cf_script.camera.face_present() is False)
STATE["gesture"] = {"enabled": False, "state": "off", "note": "", "result": None}
check("herkenning uit: None en False", cf_script.camera.get_gesture() is None and cf_script.camera.face_present() is False)
del os.environ["CF_PANEL_URL"]
check("zonder paneel: None en False (geen crash)", cf_script.camera.get_gesture() is None and cf_script.camera.face_present() is False)
srv.shutdown()

print("App")
import gui.server as server
check("routes en runner zijn aangesloten", callable(server.gesture_status) and callable(server.gesture_set))
check("config.GESTURE_PYTHON is te kiezen", hasattr(__import__("config"), "GESTURE_PYTHON"))

print(f"\n{OK} van {OK + FAIL} gelukt")
sys.exit(1 if FAIL else 0)
