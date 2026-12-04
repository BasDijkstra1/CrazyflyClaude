#!/usr/bin/env python3
"""
Controleert cursus/<les>/les.json. Draait ook in de build. Geen afhankelijkheden.

    python tools/check_lessen.py [map]  (exit 1 bij fouten; standaard cursus/)

Controles: geldige JSON en schema, unieke en stabiele stap-ID's (cursus/ids.lock), bestaande media met een
toegestane extensie, alleen gebeurtenissen uit gui/lesson_events.py, geen onbekende velden, geen uitvoerbare
tekst, en checklist/veiligheid blijven handmatig. Bestaat cursus/ niet, dan is er niets te controleren.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from gui import lesson_events as ev  # noqa: E402

CURSUS = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "cursus")   # optioneel: een andere map
LES_KEYS = {"schema_version", "lesson_id", "titel", "missie", "steps"}
STEP_KEYS = {"id", "kind", "titel", "tekst", "media", "event", "veilig_doorgaan", "meter", "items", "hints"}
MEDIA_KEYS = {"type", "src", "alt"}
TEXT_BAD = re.compile(r"<\s*[a-zA-Z/!?]|javascript:|data:text|\bon[a-z]+\s*=|&#|\\u00[0-9a-f]{2}", re.I)
PLAATS_BAD = re.compile(r"\[[^\[\]]*TOEVOEGEN", re.I)            # plaatsaanduiding uit de bron, bijvoorbeeld [AFBEELDING TOEVOEGEN: ...]
CMD_BAD = re.compile(r"takeoff\s*\(|take_off|\.land\s*\(|MotionCommander|PositionHlCommander|start_motors|/api/|ws://", re.I)
ID_RE = re.compile(ev.ID_RE)


def check_les(folder, errors):
    name = os.path.basename(folder)
    path = os.path.join(folder, "les.json")

    def err(msg):
        errors.append(f"{name}: {msg}")
    try:
        with open(path, encoding="utf-8") as f:
            les = json.load(f)
    except (OSError, ValueError) as e:
        err(f"les.json niet te lezen: {e}")
        return None
    if not isinstance(les, dict) or les.get("schema_version") != 1:
        err("schema_version moet 1 zijn")
        return None
    if set(les) - LES_KEYS:
        err(f"onbekende velden: {sorted(set(les) - LES_KEYS)}")
    if les.get("lesson_id") != name or not ID_RE.match(str(name)):
        err("lesson_id moet gelijk zijn aan de mapnaam")
    seen = []
    for st in les.get("steps", []):
        sid = st.get("id", "?")
        where = f"stap {sid}"
        if set(st) - STEP_KEYS or STEP_KEYS - set(st):
            err(f"{where}: velden kloppen niet (teveel: {sorted(set(st) - STEP_KEYS)}, ontbreekt: {sorted(STEP_KEYS - set(st))})")
            continue
        if not ID_RE.match(str(sid)):
            err(f"{where}: ongeldig ID")
        if sid in seen:
            err(f"{where}: dubbel ID")
        seen.append(sid)
        if st["kind"] not in ev.KINDS:
            err(f"{where}: onbekende soort {st['kind']}")
        if st["event"] is not None and st["event"] not in ev.EVENTS:
            err(f"{where}: gebeurtenis {st['event']} is niet toegestaan")
        if st["kind"] in ev.HANDMATIG and (st["event"] or st["veilig_doorgaan"]):
            err(f"{where}: {st['kind']} moet handmatig blijven")
        if st["veilig_doorgaan"] and (st["kind"] in ev.HANDMATIG or st["event"] not in ev.VEILIG_DOORGAAN):
            err(f"{where}: veilig_doorgaan mag niet bij {st['kind']} / {st['event']}")
        if st["event"] and (st["kind"] != "automatisch" or st["items"]):
            err(f"{where}: een stap met gebeurtenis mag geen handmatige doorgang hebben (soort {st['kind']})")
        if st["kind"] == "automatisch" and not st["event"]:
            err(f"{where}: automatisch zonder gebeurtenis")
        if st["veilig_doorgaan"] and not st["event"]:
            err(f"{where}: veilig_doorgaan zonder gebeurtenis")
        for m in st["meter"]:
            if m not in ev.METERS:
                err(f"{where}: onbekende meetwaarde {m}")
        for text in [st["titel"], st["tekst"]] + list(st["items"]) + list(st["hints"]):
            if not isinstance(text, str):
                err(f"{where}: tekstveld is geen tekst")
            elif TEXT_BAD.search(text):
                err(f"{where}: uitvoerbare of HTML-achtige tekst: {TEXT_BAD.search(text).group(0)!r}")
            elif PLAATS_BAD.search(text):
                err(f"{where}: plaatsaanduiding staat nog in de tekst: {PLAATS_BAD.search(text).group(0)!r}")
            elif CMD_BAD.search(text):
                err(f"{where}: tekst bevat een vlucht- of API-opdracht: {CMD_BAD.search(text).group(0)!r}")
        for md in st["media"]:
            if set(md) != MEDIA_KEYS or md["type"] not in ("image", "video"):
                err(f"{where}: media-veld klopt niet")
                continue
            src = md["src"]
            ext = os.path.splitext(src)[1].lower()
            full = os.path.normpath(os.path.join(folder, src))
            if ".." in src.split("/") or os.path.isabs(src) or not full.startswith(folder + os.sep):
                err(f"{where}: ongeldig mediapad {src}")
            elif ext not in ev.MEDIA_EXT:
                err(f"{where}: extensie {ext} niet toegestaan")
            elif not os.path.isfile(full):
                err(f"{where}: bestand ontbreekt: {src}")
    return seen


def main():
    if not os.path.isdir(CURSUS):
        print("check_lessen: geen map cursus/, niets te controleren")
        return 0
    errors, ids = [], {}
    for name in sorted(os.listdir(CURSUS)):
        folder = os.path.join(CURSUS, name)
        if os.path.isdir(folder):
            ids[name] = check_les(folder, errors)
    lock = os.path.join(CURSUS, "ids.lock")
    if os.path.isfile(lock):
        try:
            old = json.load(open(lock, encoding="utf-8"))
        except ValueError:
            old = {}
            errors.append("ids.lock is geen geldige JSON")
        for lid, lst in old.items():
            if lid in ids and ids[lid] is not None:
                gone = sorted(set(lst) - set(ids[lid]))
                if gone:
                    errors.append(f"{lid}: stap-ID's verdwenen: {gone} (haal ze bewust uit cursus/ids.lock als dit klopt)")
    for e in errors:
        print("FOUT", e)
    print(f"check_lessen: {len(ids)} lessen, {len(errors)} fouten")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
