"""BETA: leest het camerabeeld van het AI-deck en print de gemiddelde helderheid. Je vliegt niet.
Zet eerst het camerabeeld aan (knop "Camera aan" bij de decks van de drone, of Instellingen) en
verbind de laptop met het wifi "aideck-nanocockpit". Houd je hand voor de camera: het getal wordt lager.
Niveau: normaal."""
import time

import cf_script

if not cf_script.camera.is_connected():
    print("Geen AI deck verbinding. Zet het camerabeeld aan in het panel (beta).")
else:
    for i in range(10):
        frame = cf_script.camera.get_frame()      # numpy-array (hoogte, breedte), 0 = zwart, 255 = wit
        if frame is None:
            print("Nog geen beeld")
        else:
            print(f"Beeld {frame.shape[1]}x{frame.shape[0]}, gemiddelde helderheid: {frame.mean():.1f}")
        time.sleep(0.5)
