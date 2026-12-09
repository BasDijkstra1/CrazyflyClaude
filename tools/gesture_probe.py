"""
BETA, prototype: toont welk handgebaar de webcam ziet. Alleen herkennen, niets met de drone of de web-app.

    python tools/gesture_probe.py                 venster met camerabeeld en herkende naam, tekst in de terminal
    python tools/gesture_probe.py --headless      alleen tekst in de terminal (geen scherm nodig)
    python tools/gesture_probe.py --camera 1 --frames 8 --model pad/naar/hand_landmarker.task

Extra pakketten (staan niet in de requirements van de app): pip install -r requirements-gebaren-beta.txt
Modelbestand: zie README, sectie "Handgebaren (beta)". Dit script downloadt niets zelf.
Stoppen: q of Esc in het venster, of Ctrl+C.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gesture_logic as g

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = os.path.join(HERE, "models", "hand_landmarker.task")
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"


def fail(text):
    print(f"FOUT: {text}", file=sys.stderr)
    sys.exit(1)


def load_libs():
    try:
        import cv2
    except ImportError:
        fail("opencv-python ontbreekt. Installeer met: pip install -r requirements-gebaren-beta.txt")
    try:
        import mediapipe as mp
        from mediapipe.tasks.python import vision
        from mediapipe.tasks.python.core.base_options import BaseOptions
    except ImportError as e:
        fail(f"mediapipe ontbreekt of is niet bruikbaar ({e}). Installeer met: pip install -r requirements-gebaren-beta.txt")
    return cv2, mp, vision, BaseOptions


def open_camera(cv2, index):
    dev = f"/dev/video{index}"
    if sys.platform.startswith("linux") and not os.path.exists(dev):
        fail(f"{dev} bestaat niet. Is er een webcam aangesloten? Probeer een ander nummer met --camera, bekijk: ls /dev/video*")
    if sys.platform.startswith("linux") and not os.access(dev, os.R_OK | os.W_OK):
        fail(f"geen rechten op {dev}. Voeg jezelf toe aan de groep video: sudo usermod -aG video $USER "
             "en log opnieuw in (tijdelijk testen kan met: sudo chmod a+rw " + dev + ")")
    cap = cv2.VideoCapture(index)
    if not cap.isOpened():
        fail(f"camera {index} gaat niet open. Mogelijk gebruikt een ander programma hem (browser, Zoom, Cheese). "
             "Sluit dat programma, of kijk met: fuser -v /dev/video" + str(index))
    ok, _ = cap.read()
    if not ok:
        cap.release()
        fail(f"camera {index} geeft geen beeld. Gebruikt een ander programma hem, of is dit een metadata-apparaat? Probeer --camera {index + 1}")
    return cap


def main():
    ap = argparse.ArgumentParser(description="Handgebaren herkennen met de webcam (beta, alleen herkennen).")
    ap.add_argument("--camera", type=int, default=0, help="cameranummer (0 is /dev/video0)")
    ap.add_argument("--headless", action="store_true", help="geen venster, alleen tekst in de terminal")
    ap.add_argument("--frames", type=int, default=6, help="beelden achter elkaar gelijk voor een gebaar telt (6 is ongeveer 0,4 s)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="pad naar hand_landmarker.task")
    ap.add_argument("--no-mirror", action="store_true", help="beeld niet spiegelen (links en rechts zijn dan die van de camera)")
    args = ap.parse_args()

    if not os.path.isfile(args.model):
        fail(f"modelbestand ontbreekt: {args.model}\n  Download het zelf van:\n  {MODEL_URL}\n"
             f"  en zet het als: {DEFAULT_MODEL}  (of geef het pad met --model)")
    cv2, mp, vision, BaseOptions = load_libs()
    cap = open_camera(cv2, args.camera)
    try:
        landmarker = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=args.model), running_mode=vision.RunningMode.VIDEO, num_hands=1))
    except Exception as e:
        cap.release()
        fail(f"het modelbestand laden mislukte ({e}). Is {args.model} compleet gedownload?")

    show = not args.headless
    deb = g.Debouncer(args.frames)
    last_text, t0, shown_n = None, time.monotonic(), 0
    print("Gestart. Stoppen met Ctrl+C" + (" of q/Esc in het venster." if show else "."))
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                fail("de camera gaf geen beeld meer (losgekoppeld of in gebruik door een ander programma?)")
            if not args.no_mirror:
                frame = cv2.flip(frame, 1)          # zoals een spiegel: links is links voor de gebruiker
            h, w = frame.shape[:2]
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((time.monotonic() - t0) * 1000))
            pts = [(p.x, p.y) for p in res.hand_landmarks[0]] if res.hand_landmarks else None
            st = g.classify(pts, aspect=w / h) if pts else g.HandState()
            stable = deb.update(st.gesture)
            text = g.describe(stable, st if st.x is not None else None)
            if text != last_text:                   # alleen bij verandering, anders vol met tekst
                print(text, flush=True)
                last_text = text
            if show:
                if pts:
                    for x, y in pts:
                        cv2.circle(frame, (int(x * w), int(y * h)), 3, (0, 255, 0), -1)
                label = g.NAMES_NL.get(stable, stable) + ("" if stable == st.gesture else f"   (nu: {g.NAMES_NL.get(st.gesture)})")
                cv2.rectangle(frame, (0, 0), (w, 36), (0, 0, 0), -1)
                cv2.putText(frame, label, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
                try:
                    cv2.imshow("Gebaren (beta)", frame)
                except cv2.error:
                    fail("kan geen venster openen (geen scherm?). Start met --headless")
                if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                    break
            shown_n += 1
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        landmarker.close()
        if show:
            cv2.destroyAllWindows()
    print("Gestopt.")


if __name__ == "__main__":
    main()
