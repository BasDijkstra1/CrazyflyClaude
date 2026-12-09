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
| wijzen omhoog / omlaag | iets hoger / lager (binnen MAX_HEIGHT) |
| geen hand | hoveren; na 1 s zonder hand landen |

- Handpositie (x, y) kan later een zachte besturing geven (hand volgen), de afstandsmaat (handgrootte) vooruit/achteruit. Eerst alleen vaste commando's.
- Een gebaar telt pas na ~0,4 s stabiel (debouncing, al gebouwd). Voor opstijgen en landen eventueel langer (~1 s).
- Alle waarden gaan door de bestaande grenzen (MAX_SPEED, MAX_HEIGHT, kamergrenzen).
- Volgorde voor later: (1) probe op de pc afstellen, (2) alleen in de simulator koppelen, (3) echte drone met vangnet en een mens bij de noodstop.
