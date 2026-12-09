"""
BETA: drempels per beeldbron. Zo kun je de deckwaarden aanpassen zonder de webcamwaarden te veranderen.

"webcam" = lege cfg: de waarden bovenin tools/gesture_logic.py gelden. "aideck" = een schatting voor het kleine, grijze,
groothoek-beeld van het deck (320x320): meer ruis in de punten, dus ruimere marges, en de hand lijkt kleiner. Deze
getallen zijn nog NIET met een echt deck afgesteld. Pas ze hier aan, of tijdelijk met --drempel NAAM=WAARDE.
"""

PROFILES = {
    "webcam": {},
    "aideck": {
        "FINGER_MARGIN": 0.16,    # webcam 0,10: een gestrekte vinger moet duidelijker gestrekt zijn
        "THUMB_OUT": 0.95,        # webcam 0,85
        "THUMB_UP_RISE": 0.90,    # webcam 0,80
        "CLOSE_SIZE": 0.18,       # palmlengte als deel van de beeldhoogte; groothoek: de hand is sneller klein
        "FAR_SIZE": 0.07,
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
