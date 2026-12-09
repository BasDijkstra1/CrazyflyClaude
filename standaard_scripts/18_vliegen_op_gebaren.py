"""BETA: vlieg met handgebaren. Open hand = hoveren, vuist = landen, wijzen links of rechts = zijwaarts, duim omhoog of
omlaag = hoger of lager. Manoeuvres (even vasthouden): 1 vinger = 360 graden naar links draaien, 2 vingers = 360 graden
naar rechts, 3 vingers = ja-knikje (omhoog en omlaag), 4 vingers = nee-schudden (draaien links en rechts). Geen vooruit
of achteruit. Links en rechts zijn die van de drone (de camera kijkt naar voren).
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
DRAAI_SNELHEID = 45     # graden/s bij draaien en schudden (laag; nooit meer dan DRAAI_MAX)
KNIK_AFSTAND = 0.2      # m omhoog en omlaag bij een ja-knikje (2 keer)
SCHUD_HOEK = 25         # graden links en rechts bij nee-schudden (2 keer)
HOUD_MANOEUVRE = 0.8    # s een manoeuvregebaar vasthouden voor het start (langer dan gewone gebaren)
WACHT_MANOEUVRE = 2.0   # s wachten na een manoeuvre voor het volgende kan
MAX_MANOEUVRE = 25      # s, duurt een manoeuvre langer: landen
VOOR_HOVER = 1.0        # s hoveren voor een manoeuvre begint
MANOEUVRES_AAN = True   # False: draaien, knikken en schudden uit (alleen gewone gebaren)
HOOGTE_CHECK_MANOEUVRE = True   # True: een manoeuvre start niet onder HOOGTE_MIN. Zet op False als de hoogte-meting niet klopt
GEEN_HAND_HOVER = 2.0   # s zonder hand: hoveren
GEEN_HAND_LAND = 6.0    # s zonder hand: landen
VERLIES_LAND = 1.0      # s zonder verse uitkomst van de herkenning (bovenop de 3 s die de app al wacht): landen
# ---------------------

SNELHEID_MAX = 0.3      # vast: hoger kan niet, wat je ook invult
DRAAI_MAX = 90          # vast: graden/s
BEWEGING = {"point_left": (0.0, 1.0, 0.0, "naar links"), "point_right": (0.0, -1.0, 0.0, "naar rechts"),
            "thumb_up": (0.0, 0.0, 1.0, "omhoog"), "thumb_down": (0.0, 0.0, -1.0, "omlaag")}   # y is links (cflib)
MANOEUVRES = {"one_finger": "360 graden naar links draaien", "two_fingers": "360 graden naar rechts draaien",
              "three_fingers": "ja-knikje", "four_fingers": "nee-schudden"}
TIK = 0.1


class ManoeuvreTeLang(Exception):
    pass


def manoeuvre(mc, naam, z, now, log):
    """Voert een manoeuvre uit met bestaande MotionCommander-functies (turn_left, turn_right, up, down). Geeft de nieuwe hoogte."""
    rate = max(1.0, min(DRAAI_SNELHEID, DRAAI_MAX))
    v = max(0.01, min(SNELHEID, SNELHEID_MAX))
    t0 = now()

    def stap(tekst, f, *a):
        log(f"  manoeuvre: {tekst}")
        f(*a)
        if now() - t0 > MAX_MANOEUVRE:
            raise ManoeuvreTeLang(f"manoeuvre duurde langer dan {MAX_MANOEUVRE} s")

    if naam == "one_finger":
        stap(f"360 graden naar links met {rate:.0f} graden/s", mc.turn_left, 360, rate)
    elif naam == "two_fingers":
        stap(f"360 graden naar rechts met {rate:.0f} graden/s", mc.turn_right, 360, rate)
    elif naam == "three_fingers":
        for i in (1, 2):
            stap(f"knik {i}: {KNIK_AFSTAND:.2f} m omhoog", mc.up, KNIK_AFSTAND, v)
            stap(f"knik {i}: {KNIK_AFSTAND:.2f} m omlaag", mc.down, KNIK_AFSTAND, v)
    elif naam == "four_fingers":
        stap(f"schud 1: {SCHUD_HOEK} graden naar links", mc.turn_left, SCHUD_HOEK, rate)
        stap(f"schud 1: {2 * SCHUD_HOEK} graden naar rechts", mc.turn_right, 2 * SCHUD_HOEK, rate)
        stap(f"schud 2: {2 * SCHUD_HOEK} graden naar links", mc.turn_left, 2 * SCHUD_HOEK, rate)
        stap(f"schud 2: {SCHUD_HOEK} graden naar rechts (terug naar het midden)", mc.turn_right, SCHUD_HOEK, rate)
    return z


def vlieg(mc, cam, now=time.monotonic, slaap=time.sleep, log=print, hoogte=None):
    """De lus. Geeft de reden van landen terug. Een fout gaat omhoog: de aanroeper landt dan."""
    v = max(0.0, min(SNELHEID, SNELHEID_MAX))
    lo, hi = max(HOOGTE_MIN, 0.2), min(HOOGTE_MAX, 1.2)
    z = min(max(HOOGTE, lo), hi)           # shortcut: hoogte geschat uit snelheid x tijd, niet gemeten; echte meting als dit afdrijft
    t0 = laatste_res = laatste_hand = laatst = now()
    actief = blok = None                   # lopende beweging; gebaar dat even geen beweging meer mag geven
    stuk0 = stap0 = 0.0
    gezien, gezien_sinds, man_log, hover_sinds, bron = "start", t0, None, -1e9, "geschat"
    hold_naam, hold0, klaar_om, man_blok = None, 0.0, t0, None     # manoeuvre: vasthouden, wachttijd, gebaar dat eerst moet wisselen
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
        if naam == "none":
            naam = None
        m = hoogte() if hoogte else None          # gemeten hoogte (Flow deck) als die er is; anders de schatting
        if m is not None:
            z, bron = m, "gemeten"
        if naam != gezien:                        # elke verandering van het gezien gebaar, zoals het script het ontvangt
            log(f"Gezien: {naam or ('geen hand' if res else 'geen uitkomst van de herkenning')} (vorige: {gezien if gezien != 'start' else '-'}, "
                f"{t - gezien_sinds:.1f} s stabiel). Hoogte {z:.2f} m ({bron})")
            gezien, gezien_sinds, man_log = naam, t, None
        hand = naam is not None
        if hand:
            laatste_hand = t
        elif res is not None and t - laatste_hand > GEEN_HAND_LAND:
            return f"{GEEN_HAND_LAND:.0f} s geen hand gezien"
        if naam == "fist":
            return "vuist"
        if naam != hold_naam:
            hold_naam, hold0 = naam, t
        if naam != man_blok:
            man_blok = None
        if naam in MANOEUVRES:
            if actief:
                mc.stop()
                log(f"Gebaar {naam}: beweging {BEWEGING[actief][3]} gestopt, hoveren voor het manoeuvre")
                actief, hover_sinds = None, t
            # waarom start het manoeuvre (nog) niet? Eén logregel per nieuwe reden, niet per beeld
            reden, sleutel = None, None
            if not MANOEUVRES_AAN:
                reden, sleutel = "manoeuvres staan uit (MANOEUVRES_AAN = False)", "uit"
            elif naam == man_blok:
                reden, sleutel = "zelfde gebaar als vorige keer: maak eerst een ander gebaar (bijv. open hand)", "zelfde"
            elif t - hold0 < HOUD_MANOEUVRE:
                reden, sleutel = f"gebaar te kort vastgehouden (nu {t - hold0:.1f} van {HOUD_MANOEUVRE:.1f} s, houd het vast)", "kort"
            elif t < klaar_om:
                reden, sleutel = f"wachttijd na het vorige manoeuvre loopt nog ({klaar_om - t:.1f} s)", "wacht"
            elif t - hover_sinds < VOOR_HOVER:
                reden, sleutel = f"drone hovert nog niet lang genoeg (nog {VOOR_HOVER - (t - hover_sinds):.1f} s voorhover)", "hover"
            elif HOOGTE_CHECK_MANOEUVRE and z < lo:
                reden, sleutel = (f"hoogte {z:.2f} m ({bron}) is lager dan het minimum {lo:.2f} m. Een geschatte hoogte kan na 'omlaag' te laag "
                                  f"uitvallen; zet HOOGTE_CHECK_MANOEUVRE = False om dit te negeren"), "laag"
            elif naam == "three_fingers" and z + KNIK_AFSTAND > hi:
                reden, sleutel = f"knikken past niet onder HOOGTE_MAX ({hi:.1f} m)", "hoog"
            elif MAX_TIJD - (t - t0) < MAX_MANOEUVRE + VOOR_HOVER + 5:
                reden, sleutel = "vliegtijd bijna om (MAX_TIJD)", "tijd"
            if reden and (naam, sleutel) != man_log:
                log(f"Gebaar {naam} ({MANOEUVRES[naam]}) start nog niet: {reden}")
                man_log = (naam, sleutel)
            if not reden:
                log(f"Gebaar {naam}: manoeuvre {MANOEUVRES[naam]} start. Timers en gebaren staan stil")
                mc.stop()
                z = manoeuvre(mc, naam, z, now, log)       # een fout of te lange duur gaat omhoog: de aanroeper landt
                log(f"Manoeuvre klaar, hoveren op {z:.2f} m. Timers beginnen opnieuw, wachttijd {WACHT_MANOEUVRE:.0f} s")
                t = now()
                laatste_res = laatste_hand = laatst = t
                klaar_om, man_blok, hold_naam, melding, man_log, hover_sinds = t + WACHT_MANOEUVRE, naam, None, None, None, t
                continue
            slaap(TIK)
            continue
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

    def turn_left(self, hoek, rate=0):
        print(f"  (droog) zou nu {hoek:g} graden naar links draaien met {rate:g} graden/s")

    def turn_right(self, hoek, rate=0):
        print(f"  (droog) zou nu {hoek:g} graden naar rechts draaien met {rate:g} graden/s")

    def up(self, afstand, velocity=0):
        print(f"  (droog) zou nu {afstand:.2f} m omhoog gaan")

    def down(self, afstand, velocity=0):
        print(f"  (droog) zou nu {afstand:.2f} m omlaag gaan")


def hoogte_lezer(scf):
    """Echte hoogte van het Flow deck via een log-variabele (alleen lezen, zoals scripts 01 en 05). Geeft een functie die de
    laatste waarde in m geeft, of None als die ouder dan 1 s is of de variabele ontbreekt. Mislukt het: (None, tekst)."""
    try:
        from cflib.crazyflie.log import LogConfig
        cfg = LogConfig(name="Hoogte", period_in_ms=100)
        cfg.add_variable("stateEstimate.z", "float")
        laatste = [None, 0.0]

        def cb(ts, data, name):
            laatste[0], laatste[1] = data["stateEstimate.z"], time.monotonic()
        scf.cf.log.add_config(cfg)
        cfg.data_received_cb.add_callback(cb)
        cfg.start()
    except Exception as e:
        return None, f"hoogte meten mislukt ({type(e).__name__}: {e}), ik schat de hoogte"
    return (lambda: laatste[0] if laatste[0] is not None and time.monotonic() - laatste[1] < 1.0 else None), "hoogte wordt gemeten (stateEstimate.z)"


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
                lezer, tekst = hoogte_lezer(scf)
                print(tekst)
                print("Reden om te landen:", vlieg(mc, cam, hoogte=lezer))
            except Exception as e:
                print(f"Fout in het script: {type(e).__name__}: {e}. Landen...")
        print("Geland")


if __name__ == "__main__":
    main()
