"""
BETA: drempels per beeldbron. Zo kun je de deckwaarden aanpassen zonder de webcamwaarden te veranderen.

"webcam" = de standaardwaarden uit tools/gesture_logic.py, hier uitgeschreven voor de hoeken en hysterese. "aideck" = een schatting voor het kleine, grijze,
groothoek-beeld van het deck (320x320): meer ruis in de punten, dus ruimere marges, en de hand lijkt kleiner. Deze
getallen zijn nog NIET met een echt deck afgesteld. Pas ze hier aan, of tijdelijk met --drempel NAAM=WAARDE.
"""

PROFILES = {
    "webcam": {
        "FINGER_HYST": 0.05, "THUMB_HYST": 0.10, "THUMB_OUT_VERT": 0.80,
        "ONE_ANGLE": 25.0,    # graden van recht omhoog: 1 vinger
        "SIDE_ANGLE": 35.0,   # graden van horizontaal: wijzen links of rechts
        "DOWN_ANGLE": 35.0,   # graden van recht omlaag: wijzen omlaag
    },
    "aideck": {
        "FINGER_MARGIN": 0.12,    # webcam 0,10. Was 0,16 (beta.11): te streng, een vinger die iets naar de camera wijst (kortere afstand tip-pols) telde niet als gestrekt, dus 1 tot 4 vingers vielen af. Gebogen vingers zitten rond -0,2, dus 0,12 houdt ruimte
        "THUMB_OUT": 0.95,        # webcam 0,85
        "THUMB_UP_RISE": 0.55,    # webcam 0,65 (was 0,80). Deck was 0,90, in beta.12 0,75, en duim omhoog werkte nog niet: de duim is ongeveer een palm lang, dus een bijna loodrechte duim haalt 0,75 amper. Een vuist met duim opzij zit rond 0,3
        "CLOSE_SIZE": 0.18,       # palmlengte als deel van de beeldhoogte; groothoek: de hand is sneller klein
        "FAR_SIZE": 0.07,
        "FINGER_HYST": 0.08,      # grotere hysterese: het kleine grijze beeld ruist meer
        "THUMB_HYST": 0.15,
        "THUMB_OUT_VERT": 0.75,   # webcam 0,80
        "ONE_ANGLE": 40.0,        # ruimere hoeken (het deck zit schuin, de hand kantelt) (ONE_ANGLE + SIDE_ANGLE blijft onder 90, zodat de zones nooit overlappen)
        "SIDE_ANGLE": 40.0,
        "DOWN_ANGLE": 40.0,
    },
}

# Drempels voor het deckbeeld bij de gezichtsdetectie en de beeldbewerking
FACE_MIN_CONF = {"webcam": 0.5, "aideck": 0.4}   # het kleine grijze beeld geeft lagere scores
DECK_SCALE = 2.0                                  # standaard vergroting van het deckbeeld voor MediaPipe


def parse_overrides(items, base):
    """['NAAM=0.2', ...] -> nieuwe dict op basis van base. Gooit ValueError met een duidelijke tekst bij een onbekende naam."""
    out = dict(base)
    known = set(PROFILES["aideck"])
    for item in items or []:
        name, sep, val = item.partition("=")
        name = name.strip().upper()
        if not sep or name not in known:
            raise ValueError(f"onbekende drempel '{item}'. Gebruik NAAM=WAARDE met NAAM een van: {', '.join(sorted(known))}")
        try:
            out[name] = float(val.replace(",", "."))
        except ValueError:
            raise ValueError(f"waarde van {name} is geen getal: '{val}'")
    return out
