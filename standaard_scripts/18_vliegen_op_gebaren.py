"""BETA: vlieg met handgebaren. Open hand = hoveren, vuist = landen, wijzen links of rechts = zijwaarts, wijzen omhoog of
omlaag = hoger of lager. Geen vooruit of achteruit. Links en rechts zijn die van de drone (de camera kijkt naar voren).
Staat DROOG op True (standaard), dan print het script alleen wat het zou doen en vliegt er niets.
Zet eerst de camera aan en dan de herkenning (knop "Herkenning" bij het camerabeeld). Houd de noodstop binnen bereik.
Niveau: normaal."""
import time

import cf_script

# ---- Pas dit aan ----
DROOG = True        # True: alleen printen wat hij zou doen. Zet op False om echt te vliegen
HOOGTE = 0.5        # m, opstijghoogte
HOOGTE_MIN = 0.3    # m, lager dan dit gaat hij niet
HOOGTE_MAX = 0.9    # m, hoger dan dit gaat hij niet
SNELHEID = 0.15     # m/s bij een beweging (nooit meer dan SNELHEID_MAX)
STAP = 0.5          # s, na elke stap kijkt hij opnieuw naar het gebaar
MAX_STUK = 3.0      # s, zo lang mag een beweging aan een stuk duren; wissel van gebaar om weer te bewegen
DRONE = "B"        # welke drone vliegt (die met het AI deck)
MAX_TIJD = 90       # s, daarna landt hij vanzelf
GEEN_HAND_HOVER = 2.0   # s zonder hand: hoveren
GEEN_HAND_LAND = 6.0    # s zonder hand: landen
VERLIES_LAND = 1.0      # s zonder verse uitkomst van de herkenning (bovenop de 3 s die de app al wacht): landen
# ---------------------

SNELHEID_MAX = 0.3      # vast: hoger kan niet, wat je ook invult
BEWEGING = {"point_left": (0.0, 1.0, 0.0, "naar links"), "point_right": (0.0, -1.0, 0.0, "naar rechts"),
            "point_up": (0.0, 0.0, 1.0, "omhoog"), "point_down": (0.0, 0.0, -1.0, "omlaag")}   # y is links (cflib)
TIK = 0.1


def vlieg(mc, cam, now=time.monotonic, slaap=time.sleep, log=print):
    """De lus. Geeft de reden van landen terug. Een fout gaat omhoog: de aanroeper landt dan."""
    v = max(0.0, min(SNELHEID, SNELHEID_MAX))
    lo, hi = max(HOOGTE_MIN, 0.2), min(HOOGTE_MAX, 1.2)
    z = min(max(HOOGTE, lo), hi)           # shortcut: hoogte geschat uit snelheid x tijd, niet gemeten; echte meting als dit afdrijft
    t0 = laatste_res = laatste_hand = laatst = now()
    actief = blok = None                   # lopende beweging; gebaar dat even geen beweging meer mag geven
    stuk0 = stap0 = 0.0
    melding = None                         # wat er het laatst gemeld is bij hoveren, zodat het logboek niet volloopt
    log(f"Gestart op {z:.2f} m. Open hand = hoveren, vuist = landen.")
    while True:
        t = now()
        if t - t0 > MAX_TIJD:
            return f"maximale vliegtijd van {MAX_TIJD} s bereikt"
        res = cam._gesture()               # None: herkenning uit, gestopt of geen vers beeld
        if res is not None:
            laatste_res = t
        elif t - laatste_res > VERLIES_LAND:
            return "herkenning gestopt of geen vers beeld meer"
        naam = res.get("gesture") if res else None
        hand = naam not in (None, "none")
        if hand:
            laatste_hand = t
        elif res is not None and t - laatste_hand > GEEN_HAND_LAND:
            return f"{GEEN_HAND_LAND:.0f} s geen hand gezien"
        if naam == "fist":
            return "vuist"
        if actief:                         # hoogte bijhouden terwijl hij beweegt
            z += BEWEGING[actief][2] * v * (t - laatst)
        laatst = t
        if naam != blok:
            blok = None
        wil = naam if naam in BEWEGING and naam != blok else None
        if wil != actief:                  # ander gebaar (of geen): beweging stopt, hoveren
            if actief:
                mc.stop()
                log(f"Gebaar {naam or 'geen'}: beweging {BEWEGING[actief][3]} gestopt, hoveren op {z:.2f} m")
            actief, stuk0, stap0 = wil, t, -STAP
        if actief:
            vx, vy, vz, tekst = BEWEGING[actief]
            if t - stuk0 >= MAX_STUK:
                mc.stop()
                log(f"Gebaar {actief}: {MAX_STUK:.0f} s aan een stuk is genoeg, hoveren op {z:.2f} m. Maak een ander gebaar om verder te gaan")
                blok, actief = actief, None
            elif vz and not lo < z + vz * v * STAP < hi:
                mc.stop()
                log(f"Gebaar {actief}: hoogte {z:.2f} m zit tegen de grens ({lo:.1f} tot {hi:.1f} m), hoveren")
                blok, actief = actief, None
            elif t - stap0 >= STAP:        # elke stap wordt het gebaar opnieuw bevestigd
                stap0 = t
                mc.start_linear_motion(vx * v, vy * v, vz * v)
                log(f"Gebaar {actief}: stap {tekst} met {v:.2f} m/s, hoogte ongeveer {z:.2f} m")
            melding = None
        else:
            if naam == "open_hand" and melding != "open":
                log(f"Open hand: hoveren op {z:.2f} m")
                melding = "open"
            elif not hand and t - laatste_hand > GEEN_HAND_HOVER and melding != "geen":
                mc.stop()
                log(f"Geen hand sinds {GEEN_HAND_HOVER:.0f} s: hoveren op {z:.2f} m (na {GEEN_HAND_LAND:.0f} s landen)")
                melding = "geen"
            elif hand and naam != "open_hand":
                melding = None
        slaap(TIK)


class Droog:
    """Doet alsof: print wat de drone zou doen en vliegt niets."""

    def stop(self):
        print("  (droog) zou nu stilhangen")

    def start_linear_motion(self, vx, vy, vz, rate_yaw=0.0):
        r = "naar links" if vy > 0 else "naar rechts" if vy < 0 else "omhoog" if vz > 0 else "omlaag"
        print(f"  (droog) zou nu {r} bewegen ({vx:.2f}, {vy:.2f}, {vz:.2f} m/s)")


def start_controle(cam, slaap=time.sleep, log=print):
    """Herkenning aan en beeld aanwezig? Anders (False, tekst)."""
    if not cam.is_connected():
        return False, "Geen AI deck verbinding. Zet de camera aan (knop Camera aan) en verbind met het deck-wifi."
    for _ in range(30):
        if cam._gesture() is not None:
            break
        slaap(0.1)
    else:
        return False, "De herkenning staat niet aan (of is nog niet klaar). Klik bij het camerabeeld op Herkenning (beta)."
    if cam.get_frame() is None:
        return False, "Er komt geen verse camerabeeld binnen. Controleer het deck-wifi."
    return True, ""


def main():
    cam = cf_script.camera
    if not DROOG:
        cf_script.stop_if_sim()
    ok, tekst = start_controle(cam)
    if not ok:
        print(tekst)
        return
    print("DROOG: er vliegt niets, het script print alleen." if DROOG else "ECHT VLIEGEN. Noodstop binnen bereik!")
    for i in range(5, 0, -1):
        print(f"Opstijgen over {i} s...")
        time.sleep(1)
    if DROOG:
        print(f"(droog) zou nu opstijgen naar {HOOGTE:.2f} m")
        try:
            print("Klaar:", vlieg(Droog(), cam))
        except KeyboardInterrupt:
            print("Gestopt")
        return
    import cflib.crtp
    from cflib.crazyflie import Crazyflie
    from cflib.crazyflie.syncCrazyflie import SyncCrazyflie
    from cflib.positioning.motion_commander import MotionCommander
    cflib.crtp.init_drivers()
    with SyncCrazyflie(cf_script.uri(DRONE), cf=Crazyflie(rw_cache=cf_script.cache())) as scf:
        print("Armen...")
        scf.cf.platform.send_arming_request(True)
        time.sleep(1.0)
        hoogte = min(max(HOOGTE, max(HOOGTE_MIN, 0.2)), min(HOOGTE_MAX, 1.2))
        # het with-blok landt altijd: bij een fout, bij de stopknop (Ctrl+C) en aan het einde
        with MotionCommander(scf, default_height=hoogte) as mc:
            try:
                print("Reden om te landen:", vlieg(mc, cam))
            except Exception as e:
                print(f"Fout in het script: {type(e).__name__}: {e}. Landen...")
        print("Geland")


if __name__ == "__main__":
    main()
