"""
BETA, prototype: toont welk handgebaar de webcam ziet. Alleen herkennen, niets met de drone of de web-app.

    python tools/gesture_probe.py                 venster met camerabeeld en herkende naam, tekst in de terminal
    python tools/gesture_probe.py --headless      alleen tekst in de terminal (geen scherm nodig)
    python tools/gesture_probe.py --camera 1 --frames 8 --model pad/naar/hand_landmarker.task
    python tools/gesture_probe.py --bron aideck --host 192.168.4.1 --gezichten      beeld van het AI deck, met gezichten
    python tools/gesture_probe.py --kalibreer [--bron aideck] [--headless]          begeleide meting per gebaar met tabel en voorstel voor drempels

Extra pakketten (staan niet in de requirements van de app): pip install -r requirements-gebaren-beta.txt
Modelbestand: zie README, sectie "Handgebaren (beta)". Dit script downloadt niets zelf.
Bron aideck: de pc moet op de wifi van het deck zitten (geen automatische wifiwissel hier) en het deck laat maar
ÉÉN verbinding tegelijk toe: zet de camera in de app uit en sluit andere kijkers (ook tools/aideck_probe.py).
Gezichten (--gezichten): alleen opmerken dat er een gezicht is, met positie en grootte. Geen herkenning van personen, niets
wordt opgeslagen. Modelbestand blaze_face_short_range.tflite: zie README.
Stoppen: q of Esc in het venster, of Ctrl+C.
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import face_logic as fl
import gesture_calibrate as cal
import gesture_logic as g
import gesture_profiles as profiles
import gesture_sources as sources
from gesture_sources import DeckSource, SourceError, WebcamSource

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MODEL = os.path.join(HERE, "models", "hand_landmarker.task")
DEFAULT_FACE_MODEL = os.path.join(HERE, "models", "blaze_face_short_range.tflite")
FACE_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite"
MODEL_URL = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"


def fail(text):
    print(f"FOUT: {text}", file=sys.stderr)
    sys.exit(1)


def need_model(path, url, what, default):
    if not os.path.isfile(path):
        fail(f"modelbestand voor {what} ontbreekt: {path}\n  Download het zelf van:\n  {url}\n  en zet het als: {default}  (of geef het pad met de optie)")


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


def main():
    ap = argparse.ArgumentParser(description="Handgebaren (en gezichten) herkennen met de webcam of het AI deck (beta, alleen herkennen).")
    ap.add_argument("--bron", choices=("webcam", "aideck"), default="webcam",
                    help="webcam (standaard) of aideck. Het deck laat maar één verbinding tegelijk toe: zet de camera in de app uit")
    ap.add_argument("--host", default="192.168.4.1", help="IP-adres van het AI deck (alleen bij --bron aideck)")
    ap.add_argument("--poort", type=int, default=5000, help="poort van het AI deck (alleen bij --bron aideck)")
    ap.add_argument("--vergroting", type=float, default=None, help=f"deckbeeld vergroten voor MediaPipe (standaard {profiles.DECK_SCALE:g})")
    ap.add_argument("--drempel", action="append", default=[], metavar="NAAM=WAARDE",
                    help="drempel van het gekozen profiel tijdelijk aanpassen, bijv. FINGER_MARGIN=0.2 (zie tools/gesture_profiles.py)")
    ap.add_argument("--gezichten", action="store_true", help="ook gezichten opmerken (alleen aanwezig, positie en grootte)")
    ap.add_argument("--face-model", default=DEFAULT_FACE_MODEL, help="pad naar blaze_face_short_range.tflite")
    ap.add_argument("--camera", type=int, default=0, help="cameranummer van de webcam (0 is /dev/video0)")
    ap.add_argument("--kalibreer", action="store_true", help="begeleide meting: per gebaar aftellen en ~3 s meten, daarna tabellen en een VOORSTEL voor drempels (alleen tekst, niets opgeslagen of toegepast)")
    ap.add_argument("--wacht", type=float, default=1.0, help="bij --kalibreer: seconden wachten na het aftellen voor de meting begint (standaard 1)")
    ap.add_argument("--debug", action="store_true", help="ook de ruwe waarden per vinger in de terminal (in het venster staan ze altijd)")
    ap.add_argument("--headless", action="store_true", help="geen venster, alleen tekst in de terminal")
    ap.add_argument("--frames", type=int, default=6, help="beelden achter elkaar gelijk voor een gebaar telt (6 is ongeveer 0,4 s bij 15 beelden/s; bij het deck met veel beelden/s mag het hoger, bijv. 20)")
    ap.add_argument("--model", default=DEFAULT_MODEL, help="pad naar hand_landmarker.task")
    ap.add_argument("--no-mirror", action="store_true", help="beeld niet spiegelen (webcam: links en rechts zijn dan die van de camera)")
    args = ap.parse_args()

    deck = args.bron == "aideck"
    try:
        cfg = profiles.parse_overrides(args.drempel, profiles.PROFILES[args.bron])
    except ValueError as e:
        fail(str(e))
    scale = args.vergroting if args.vergroting is not None else profiles.DECK_SCALE
    if scale < 1.0 or scale > 6.0:
        fail("--vergroting moet tussen 1 en 6 liggen")
    need_model(args.model, MODEL_URL, "de hand", DEFAULT_MODEL)
    if args.gezichten:
        need_model(args.face_model, FACE_MODEL_URL, "gezichten", DEFAULT_FACE_MODEL)
    cv2, mp, vision, BaseOptions = load_libs()

    src = DeckSource(args.host, args.poort) if deck else WebcamSource(args.camera)
    try:
        src.open()
        hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=args.model), running_mode=vision.RunningMode.VIDEO, num_hands=1))
        faces = None
        if args.gezichten:
            faces = vision.FaceDetector.create_from_options(vision.FaceDetectorOptions(
                base_options=BaseOptions(model_asset_path=args.face_model), running_mode=vision.RunningMode.VIDEO,
                min_detection_confidence=profiles.FACE_MIN_CONF[args.bron]))
    except SourceError as e:
        src.close()
        fail(str(e))
    except Exception as e:
        src.close()
        fail(f"een modelbestand laden mislukte ({e}). Is het compleet gedownload?")

    show = not args.headless
    deb, face_trk, fps = g.Debouncer(args.frames), fl.FaceTracker(args.frames), fl.FpsCounter()
    memo = {}
    guided, gmsg, last_gmsg = (cal.Guided(settle=args.wacht, mirror=deck) if args.kalibreer else None), "", None
    last_text, t0 = None, time.monotonic()
    print(f"Gestart met bron {args.bron}" + (f" ({args.host}:{args.poort}, vergroting {scale:g}x)" if deck else "") +
          ". Stoppen met Ctrl+C" + (" of q/Esc in het venster." if show else "."))
    try:
        while True:
            frame = src.read()
            if deck:
                frame = sources.gray_to_rgb(frame, scale)          # grijs -> 3 kanalen, vergroot
                bgr = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                rgb = frame
            else:
                if not args.no_mirror:
                    frame = cv2.flip(frame, 1)                       # zoals een spiegel
                bgr = frame
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w = rgb.shape[:2]
            # deck: geen spiegeling (de camera kijkt naar voren, links en rechts zijn die van de drone)
            ts = int((time.monotonic() - t0) * 1000)
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            res = hands.detect_for_video(image, ts)
            pts = [(p.x, p.y) for p in res.hand_landmarks[0]] if res.hand_landmarks else None
            st, stable = g.step(pts, w / h, cfg, memo, deb)       # dezelfde stap als de probe (tools/gesture_probe.py)
            fstate, fstable = fl.FaceState(), False
            if faces is not None:
                det = faces.detect_for_video(image, ts)
                boxes = [(d.bounding_box.origin_x, d.bounding_box.origin_y, d.bounding_box.width, d.bounding_box.height) for d in det.detections]
                fstate = fl.face_from_boxes(boxes, w, h)
                fstable = face_trk.update(fstate)
            rate = fps.tick()
            if guided:
                gmsg = guided.update(time.monotonic(), st if pts else None)
                for line in guided.pop_output():
                    print(line, flush=True)
                if gmsg != last_gmsg and not show:
                    print(gmsg, flush=True)
                last_gmsg = gmsg
                if guided.done:
                    break
            key = g.NAMES_NL.get(stable, stable) + (f" | {fl.face_text(fstable, fstate)}" if faces is not None else "")
            if key != last_text and not guided:                   # alleen bij een wisseling van gebaar of gezicht (anders vol met tekst)
                text = g.describe(stable, st if st.x is not None else None)
                if faces is not None:
                    text += f" | {fl.face_text(fstable, fstate)}"
                print(f"{text} | {rate:.0f} beelden/s" + (f" | hand {st.size:.2f} | vingers {st.fingers} duim {'uit' if st.thumb_out else 'in'}" + (' | ' + g.debug_text(st) if args.debug else '') if st.size is not None else ""), flush=True)
                last_text = key
            if show:
                if pts:
                    for x, y in pts:
                        cv2.circle(bgr, (int(x * w), int(y * h)), 3, (0, 255, 0), -1)
                label = g.NAMES_NL.get(stable, stable) + ("" if stable == st.gesture else f"   (nu: {g.NAMES_NL.get(st.gesture)})")
                label += f"   {rate:.0f}/s" + (f"   hand {st.size:.2f}   vingers {st.fingers} duim {'uit' if st.thumb_out else 'in'}" if st.size is not None else "")
                if guided:
                    label = gmsg
                cv2.rectangle(bgr, (0, 0), (w, 36), (0, 0, 0), -1)
                cv2.putText(bgr, label, (8, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
                parts = g.debug_text(st).split(" | ") if st.metrics else []
                for i, line in enumerate(parts):      # onderin: waarde per vinger, drempels, duim, hoek van de wijsvinger
                    cv2.putText(bgr, line, (8, h - 8 - 22 * (len(parts) - 1 - i)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                if faces is not None and fstate.present:
                    cx, cy, sz = int(fstate.x * w), int(fstate.y * h), int(fstate.size * h)
                    cv2.rectangle(bgr, (cx - sz // 2, cy - sz // 2), (cx + sz // 2, cy + sz // 2), (255, 160, 0) if fstable else (120, 120, 120), 2)
                    cv2.putText(bgr, "gezicht" if fstable else "gezicht?", (cx - sz // 2, max(cy - sz // 2 - 6, 50)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 160, 0), 1)
                try:
                    cv2.imshow("Gebaren (beta)", bgr)
                except cv2.error:
                    fail("kan geen venster openen (geen scherm?). Start met --headless")
                if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                    break
    except SourceError as e:
        print(f"FOUT: {e}", file=sys.stderr)
    except KeyboardInterrupt:
        pass
    finally:
        src.close()
        hands.close()
        if faces is not None:
            faces.close()
        if show:
            cv2.destroyAllWindows()
    print("Gestopt.")


if __name__ == "__main__":
    main()
