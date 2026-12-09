# Handgebaren: plan (beta, alleen een voorstel)

Stand: beta.7 kan alleen **herkennen** (`tools/gesture_probe.py`). Er is nog niets gekoppeld aan de drone of de web-app. Dit document is een voorstel voor een latere stap, nog niet gebouwd.

## Bruikbare Bitcraze-voorbeelden
(Uit het geheugen genoemd, niet in deze omgeving nagekeken: controleer de bestandsnamen in de repository `bitcraze/crazyflie-lib-python`.)

- `multiranger_push.py`: de drone duwt weg van obstakels met `MotionCommander`. Zelfde idee als een gebaar dat "weg" betekent.
- `motion_commander_demo.py`: eenvoudige bewegingen (vooruit, links, draaien) met `MotionCommander`. Goede basis voor vaste commando's.
- `aideck/fpv.py` (AI-deck-voorbeeld): stuurt met `send_hover_setpoint(vx, vy, yawrate, zdistance)`. Dit is de aanpak die het meest lijkt op "hand volgen": elke ~50 ms een nieuw setpoint.

## Veiligheid: de watchdog
De firmware stopt de motoren als er te lang geen setpoint binnenkomt (de commander-watchdog: eerst stabiliseren, daarna uitzetten). Gevolg voor gebaren:

- Een gebaarlus moet **continu** setpoints sturen (10 tot 20 per seconde), ook bij "geen gebaar".
- Valt de camera uit, vindt MediaPipe te lang geen hand, of crasht de lus, dan mag je **niet** op de watchdog rekenen: de drone zou dan nog even blijven vliegen of plotseling vallen. **Zelf landen** bij elke foutsituatie (geen beeld, geen hand > 1 s, uitzondering in de lus, stop-knop) en daarna pas stoppen.
- Gebaren zijn nooit de enige noodstop. De bestaande Noodstop en Stop in de app blijven leidend.

## Voorstel voor koppeling (later)
| Gebaar | Commando |
|---|---|
| open hand | hoveren (stilstaan op de plek) |
| vuist | landen |
| duim omhoog | opstijgen (alleen vanaf de grond, vaste hoogte) |
| wijzen links / rechts | kleine stap links / rechts |
| duim omhoog / omlaag | iets hoger / lager (binnen MAX_HEIGHT) |
| 1 / 2 vingers | 360 graden draaien links / rechts (beta.11, script 18) |
| 3 / 4 vingers | ja-knikje / nee-schudden (beta.11, script 18) |
| geen hand | hoveren; na 1 s zonder hand landen |

- Handpositie (x, y) kan later een zachte besturing geven (hand volgen), de afstandsmaat (handgrootte) vooruit/achteruit. Eerst alleen vaste commando's.
- Een gebaar telt pas na ~0,4 s stabiel (debouncing, al gebouwd). Voor opstijgen en landen eventueel langer (~1 s).
- Alle waarden gaan door de bestaande grenzen (MAX_SPEED, MAX_HEIGHT, kamergrenzen).
- Volgorde voor later: (1) probe op de pc afstellen, (2) alleen in de simulator koppelen, (3) echte drone met vangnet en een mens bij de noodstop.

## Het beeld van het AI deck (beta.8): beperkingen
`tools/gesture_probe.py --bron aideck` leest het deckbeeld met dezelfde ontvanger als de app. Het beeld is 320x320, grijs, ~59 beelden per seconde, en wordt voor MediaPipe naar drie kanalen omgezet en 2x vergroot (`--vergroting`).

- **Afstand:** de hand moet dichtbij zijn (grofweg 0,3 tot 1 m). Het beeld is klein en de lens is een groothoek: een hand op 2 m beslaat maar enkele tientallen pixels, de punten worden dan onbetrouwbaar. Vergroten voegt geen detail toe.
- **Licht:** de sensor is klein en ruist snel bij weinig licht of tegenlicht; binnen met goed licht werkt het. Vliegen met bewegingsonscherpte maakt het slechter.
- **Grijs:** geen kleur, dus geen hulp van huidskleur; MediaPipe is op kleur getraind en presteert op grijs en vergroot iets slechter. Daarom een eigen profiel `aideck` in `tools/gesture_profiles.py` met ruimere marges (nog niet afgesteld met een echt deck).
- **Camera kijkt naar voren:** niet naar de gebruiker. De gebruiker moet voor de drone staan, en het beeld wordt niet gespiegeld; "links" en "rechts" zijn die van de drone (kijkrichting), niet die van de gebruiker die ernaar kijkt. Een kantelende of draaiende drone draait het beeld mee.
- **Snelheid:** MediaPipe haalt waarschijnlijk minder dan 59 beelden per seconde; de probe slaat oudere beelden over en toont de echte snelheid. Pas `--frames` aan (bijv. 20) voor ~0,4 s.
- **Eén client:** het deck praat met één verbinding tegelijk (camera in de app uit), en de pc zit op het wifi van het deck, zonder internet.
- **Gezichten:** alleen opmerken dat er een gezicht is (positie en grootte), geen herkenning, niets wordt opgeslagen.

### Voorstel voor een vervolgstap (nog niet bouwen)
1. Eerst met een stilstaande drone op tafel meten: afstand, licht en herkenningspercentage per gebaar, en de drempels in `gesture_profiles.py` afstellen (`--drempel` om snel te proberen).
2. Mogelijk een vaste regio of kleinere afstand-eis ("houd je hand binnen een kader") tonen, en de handgrootte gebruiken als afstandscontrole (te ver: geen gebaar).
3. Daarna alleen in de simulator koppelen (gebaar naar commando, zie tabel hierboven), met gezicht-aanwezig als extra veiligheid (bijv. alleen reageren als er een gezicht zichtbaar is, en landen als dat 1 s ontbreekt).
4. Pas dan de echte drone, met landen bij elke foutsituatie en een mens bij de noodstop.
