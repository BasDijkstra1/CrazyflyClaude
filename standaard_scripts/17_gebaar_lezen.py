"""BETA: print het gebaar dat de herkenning ziet en of er een gezicht is. Je vliegt niet.
Zet eerst de camera aan (knop "Camera aan" bij de decks) en dan de herkenning (knop "Herkenning (beta)" bij het
camerabeeld onder de 3D-weergave). Staat de herkenning uit, dan print dit script steeds "geen" en "False".
Houd je hand (open, vuist, duim omhoog of wijzend) voor de camera van de drone.
Niveau: normaal."""
import time

import cf_script

if not cf_script.camera.is_connected():
    print("Geen AI deck verbinding. Zet de camera aan in het panel (beta).")
else:
    for i in range(20):
        print(f"gebaar: {cf_script.camera.get_gesture() or 'geen'}   gezicht: {cf_script.camera.face_present()}")
        time.sleep(0.5)
