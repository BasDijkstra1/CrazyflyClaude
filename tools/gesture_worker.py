"""
BETA: los, optioneel proces dat gebaren en gezichten herkent in het deckbeeld dat de app al ontvangt. Alleen herkennen.

Wordt gestart door de app (gui/gesture.py) met de Python van .venv-gebaren, die mediapipe en opencv heeft. De app zelf
heeft die pakketten niet nodig. Dit proces maakt GEEN verbinding met het deck (dat laat maar één verbinding toe): het haalt
de beelden bij de app op via GET /api/aideck/raw, net als camera.get_frame() in scripts, en schrijft de uitkomst als
JSON-regels op stdout (één per regel). Er wordt niets opgeslagen, personen worden niet herkend.

    .venv-gebaren/bin/python tools/gesture_worker.py --url http://127.0.0.1:8080
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_logic as fl            # noqa: E402
import gesture_logic as g          # noqa: E402
import gesture_profiles as profiles  # noqa: E402

HAND_MODEL = os.path.join(HERE, "models", "hand_landmarker.task")
FACE_MODEL = os.path.join(HERE, "models", "blaze_face_short_range.tflite")
HAND_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
FACE_URL = "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite"
GIVE_UP_AFTER = 15.0      # s: de app is weg (of reageert niet meer): stoppen, zodat er geen proces achterblijft
MIN_INTERVAL = 0.1        # s tussen twee uitvoerregels (max 10 per seconde)


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def norm_bbox(points):
    """Omhullend vak (x0, y0, x1, y1) van de landmarkpunten, 0 tot 1."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return [round(min(max(v, 0.0), 1.0), 3) for v in (min(xs), min(ys), max(xs), max(ys))]


def norm_box(box, w, h):
    """Een vak (x, y, breedte, hoogte) in pixels -> (x0, y0, x1, y1), 0 tot 1."""
    x, y, bw, bh = box
    return [round(min(max(v, 0.0), 1.0), 3) for v in (x / w, y / h, (x + bw) / w, (y + bh) / h)]


def version_info(args):
    """Welke code draait: gewijzigd-tijd van de logica en het profiel, het profiel zelf en de instellingen. Zo ziet Bas dat nieuwe code draait."""
    stamp = lambda name: time.strftime("%d-%m %H:%M:%S", time.localtime(os.path.getmtime(os.path.join(HERE, name))))
    c = profiles.PROFILES["aideck"]
    return (f"gesture_logic {stamp('gesture_logic.py')}, gesture_profiles {stamp('gesture_profiles.py')}, profiel aideck "
            f"(FINGER_MARGIN {c['FINGER_MARGIN']}, THUMB_LEN {c['THUMB_LEN']}, THUMB_UP_RISE {c['THUMB_UP_RISE']}), "
            f"{args.frames} beelden per gebaar, vergroting {args.scale:g}x")


def build_result(stable, hand, hand_box, face_on, face_stable, face, face_box, fps, w, h):
    """De uitkomst voor de app. hand/face zijn HandState/FaceState; face_on False als gezichten niet draaien."""
    out = {"gesture": stable, "gesture_nl": g.NAMES_NL.get(stable, stable), "fps": round(fps, 1), "w": w, "h": h,
           "hand": None, "face": None}
    if hand is not None and hand.x is not None:
        out["hand"] = {"gesture_now": hand.gesture, "x": hand.x, "y": hand.y, "size": hand.size, "distance": hand.distance, "box": hand_box,
                       "fingers": hand.fingers, "thumb_out": hand.thumb_out, "debug": hand.metrics}
    if face_on:
        out["face"] = {"present": bool(face_stable), "x": face.x if face_stable else None, "y": face.y if face_stable else None,
                       "size": face.size if face_stable else None, "box": face_box if face_stable else None}
    return out


def fetch(url, last_seq):
    """(pixels, seq) of (None, last_seq) als er nog geen nieuw beeld is. Gooit OSError als de app niet bereikbaar is."""
    import numpy as np
    req = urllib.request.Request(url + "/api/aideck/raw")
    with urllib.request.urlopen(req, timeout=3) as r:
        if r.status != 200:
            return None, last_seq
        seq = int(r.headers.get("X-Seq", 0))
        if seq == last_seq:
            return None, last_seq
        h, w = int(r.headers["X-Height"]), int(r.headers["X-Width"])
        return np.frombuffer(r.read(), dtype=np.uint8).reshape(h, w), seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="adres van de app, bijv. http://127.0.0.1:8080")
    ap.add_argument("--frames", type=int, default=8, help="beelden achter elkaar gelijk voor een gebaar telt")
    ap.add_argument("--scale", type=float, default=profiles.DECK_SCALE)
    ap.add_argument("--hand-model", default=HAND_MODEL)
    ap.add_argument("--face-model", default=FACE_MODEL)
    args = ap.parse_args()

    missing = []
    for mod, pkg in (("numpy", "numpy"), ("cv2", "opencv-python"), ("mediapipe", "mediapipe")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        emit({"error": f"in {sys.executable} ontbreekt: {', '.join(missing)}. Installeer met: "
                       "pip install -r requirements-gebaren-beta.txt (zie README, Handgebaren)"})
        return 2
    if not os.path.isfile(args.hand_model):
        emit({"error": f"modelbestand voor de hand ontbreekt: {args.hand_model}. Download hand_landmarker.task van {HAND_URL} "
                       f"en zet het in tools/models/ (zie README)"})
        return 2
    import cv2
    import mediapipe as mp
    import gesture_sources as sources
    from mediapipe.tasks.python import vision
    from mediapipe.tasks.python.core.base_options import BaseOptions

    notes = []
    try:
        hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=args.hand_model), running_mode=vision.RunningMode.VIDEO, num_hands=1))
    except Exception as e:
        emit({"error": f"het handmodel laden mislukte ({e}); is {args.hand_model} compleet gedownload?"})
        return 2
    faces = None
    if os.path.isfile(args.face_model):
        try:
            faces = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
                base_options=BaseOptions(model_asset_path=args.face_model), running_mode=vision.RunningMode.VIDEO,
                min_detection_confidence=profiles.FACE_MIN_CONF["aideck"]))
        except Exception as e:
            notes.append(f"gezichtsmodel laden mislukte ({e})")
    else:
        notes.append(f"gezichten uit: modelbestand ontbreekt ({args.face_model}); download blaze_face_short_range.tflite van {FACE_URL} "
                     "en zet het in tools/models/")
    emit({"event": "start", "note": "; ".join(notes), "info": version_info(args)})

    cfg = profiles.PROFILES["aideck"]
    deb, tracker, fps = g.Debouncer(args.frames), fl.FaceTracker(args.frames), fl.FpsCounter()
    memo = {}
    ppid, seq, t0, last_out, down_since = os.getppid(), -1, time.monotonic(), 0.0, None
    try:
        while True:
            if os.name != "nt" and os.getppid() != ppid:
                break                                   # de app is weg: niet als weesproces blijven draaien
            try:
                gray, seq = fetch(args.url, seq)
                down_since = None
            except (OSError, ValueError):
                down_since = down_since or time.monotonic()
                if time.monotonic() - down_since > GIVE_UP_AFTER:
                    break
                time.sleep(0.5)
                continue
            if gray is None:
                time.sleep(0.02)
                continue
            rgb = sources.gray_to_rgb(gray, args.scale)
            h, w = rgb.shape[:2]
            ts = int((time.monotonic() - t0) * 1000)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = hands.detect_for_video(image, ts)
            pts = [(p.x, p.y) for p in res.hand_landmarks[0]] if res.hand_landmarks else None
            st, stable = g.step(pts, w / h, cfg, memo, deb)       # dezelfde stap als de probe (tools/gesture_probe.py)
            fstate, fbox = fl.FaceState(), None
            if faces is not None:
                det = faces.detect_for_video(image, ts)
                boxes = [(d.bounding_box.origin_x, d.bounding_box.origin_y, d.bounding_box.width, d.bounding_box.height) for d in det.detections]
                fstate = fl.face_from_boxes(boxes, w, h)
                if boxes:
                    fbox = norm_box(max(boxes, key=lambda b: b[2] * b[3]), w, h)
            fstable = tracker.update(fstate) if faces is not None else False
            rate = fps.tick()
            now = time.monotonic()
            if now - last_out >= MIN_INTERVAL:
                last_out = now
                emit(build_result(stable, st, norm_bbox(pts) if pts else None, faces is not None, fstable, fstate, fbox, rate, w, h))
    except KeyboardInterrupt:
        pass
    except Exception as e:                              # een fout stopt alleen de herkenning
        emit({"error": f"de herkenning is gestopt door een fout: {type(e).__name__}: {e}"})
        return 1
    finally:
        hands.close()
        if faces is not None:
            faces.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
