"""
Gebeurtenissen en vaste lijsten voor het tabblad Les. Dit is de ENIGE plek met deze namen.

De browser (web/cursus.js) rekent elke gebeurtenis uit de status van de server uit; de namen moeten daar
dezelfde zijn. tools/check_lessen.py weigert lesbestanden met een naam die hier niet staat.

blijvend=True: een toestand die waar moet blijven. Valt hij weg (usb eruit, verbinding weg), dan wordt de
stap weer ongeldig. blijvend=False: een eenmalige waarneming (bijvoorbeeld "de drone is gekanteld").
Geen enkele gebeurtenis start motoren of een vlucht: dit zijn alleen metingen.
"""

EVENTS = {
    "usb_detected": {"blijvend": True, "tekst": "Crazyradio herkend (radio_count)"},
    "assigned_drone_connected": {"blijvend": True, "tekst": "Je drone is verbonden"},
    "telemetry_received": {"blijvend": True, "tekst": "Verse telemetry van je drone"},
    "telemetry_changed": {"blijvend": False, "tekst": "Stand (roll/pitch) veranderd"},
    "battery_read": {"blijvend": False, "tekst": "Accuspanning wordt gemeten"},
    "flow_deck_detected": {"blijvend": True, "tekst": "Flow deck herkend"},
    "link_quality": {"blijvend": False, "tekst": "Link quality wordt gemeten"},
    "controller_input": {"blijvend": False, "tekst": "Controller beweegt"},
}

# Alleen stappen die op deze gebeurtenissen wachten mogen vanzelf doorgaan (radio gevonden, drone verbonden, telemetrie ontvangen).
VEILIG_DOORGAAN = ("usb_detected", "assigned_drone_connected", "telemetry_received")
# Stappen met deze gebeurtenissen zijn in de simulatie niet te meten (kantelen, controller): daar mag een knop "simulatie" blijven.
SIM_HANDMATIG = ("telemetry_changed", "controller_input")
KINDS = ("uitleg", "automatisch", "checklist", "veiligheid")
HANDMATIG = ("checklist", "veiligheid")          # altijd met de hand, nooit automatisch
METERS = ("radio_count", "status", "vbat", "link", "roll", "pitch", "yaw", "decks", "telemetry_age")
MEDIA_EXT = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
             ".webp": "image/webp", ".svg": "image/svg+xml", ".mp4": "video/mp4", ".webm": "video/webm"}
STATUSES = ("gedaan", "overgeslagen")
MODES = ("sim", "hw")
ID_RE = r"^[a-z0-9][a-z0-9\-]{0,63}$"
STABLE_S = 2.0          # een gebeurtenis moet zo lang waar blijven voor hij telt
AUTO_NEXT_S = 10.0      # daarna gaat een veilig gemarkeerde stap vanzelf door
