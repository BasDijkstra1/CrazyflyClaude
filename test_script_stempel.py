"""Test: stempel van de standaardversie bij eigen kopieën van scripts (tijdelijke mappen, nagemaakte hub)."""
import asyncio
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui import scripts as S

ok = fail = 0


def check(naam, cond, extra=""):
    global ok, fail
    ok += bool(cond)
    fail += not cond
    print(("  OK    " if cond else "  FOUT  ") + naam, "" if cond else extra)


tmp = tempfile.mkdtemp()
STD, USR = os.path.join(tmp, "std"), os.path.join(tmp, "scripts")
os.makedirs(STD)
os.makedirs(USR)
S.standard_dir = lambda: STD
S.scripts_dir = lambda: USR


class Hub:
    def __init__(self):
        self.lines = []
        self.drones = {}

    def log(self, t, level="info"):
        self.lines.append(t)


async def noop(_):
    pass


def w(d, name, text):
    with open(os.path.join(d, name), "w", encoding="utf-8") as f:
        f.write(text)


def rd(d, name):
    with open(os.path.join(d, name), encoding="utf-8") as f:
        return f.read()


def fresh():
    hub = Hub()
    return S.ScriptRunner(hub, False, noop), hub


V1, V2 = "print('v1')\nDROOG = True\n", "print('v2 nieuwe logregel')\nDROOG = True\n"
w(STD, "18_test.py", V1)
r, hub = fresh()

print("Kopie maken en stempelen")
r.save("18_test.py", V1.replace("True", "False"))
st = json.load(open(os.path.join(USR, S.STAMP_FILE)))
check("bij het maken van de kopie komt er een stempel met de standaardhash", st["18_test.py"]["base"] == S._hash(V1))
check("kopie is aangepast", r.copy_state("18_test.py")["kind"] == "aangepast")
check("origin noemt eigen kopie, aangepast en de standaardversie", "eigen kopie" in r.origin("18_test.py") and S._hash(V1) in r.origin("18_test.py") and "Script 18" in r.origin("18_test.py"))
r.save("18_test.py", V1.replace("True", "False") + "# nog meer\n")
check("bij opnieuw opslaan blijft de basis dezelfde", json.load(open(os.path.join(USR, S.STAMP_FILE)))["18_test.py"]["base"] == S._hash(V1))

print("Aangepaste kopie blijft, met melding")
w(STD, "18_test.py", V2)
done = r.sync_standard()
check("aangepaste kopie blijft ongemoeid", not done and "DROOG = False" in rd(USR, "18_test.py"))
it = [i for i in r.list() if i["name"] == "18_test.py"][0]
check("lijst meldt nieuwe standaardversie beschikbaar", it["update"] is True and it["copy_kind"] == "aangepast")
check("verschillen tonen jouw kopie en de nieuwe standaard", "nieuwe logregel" in r.diff("18_test.py") and "-DROOG = False" in r.diff("18_test.py"))
check("origin meldt de nieuwe standaardversie", "NIEUWE STANDAARDVERSIE" in r.origin("18_test.py"))
r.replace_with_standard("18_test.py")
check("vervangen: kopie weg, oude bewaard als .oud", not os.path.exists(os.path.join(USR, "18_test.py")) and "DROOG = False" in rd(USR, "18_test.py.oud"))
check("na vervangen draait de standaard", r.origin("18_test.py").endswith("(standaard)") and "18_test.py" not in json.load(open(os.path.join(USR, S.STAMP_FILE))))
check("het .oud-bestand staat niet in de lijst", all(i["name"] != "18_test.py.oud" for i in r.list()))

print("Ongewijzigde kopie met nieuwere standaard wordt bijgewerkt")
w(STD, "19_test.py", V1)
w(USR, "19_test.py", V1)                         # kopie gelijk aan de oude standaard
w(USR, S.STAMP_FILE, json.dumps({"19_test.py": {"base": S._hash(V1), "copy": S._hash(V1)}}))
check("kopie is ongewijzigd", r.copy_state("19_test.py")["kind"] == "ongewijzigd" and not r.copy_state("19_test.py")["nieuwer"])
w(STD, "19_test.py", V2)
done = r.sync_standard()
check("automatisch bijgewerkt (kopie weg, standaard draait)", len(done) == 1 and not os.path.exists(os.path.join(USR, "19_test.py")))
check("het staat in het logboek", any("19_test.py" in l and "bijgewerkt" in l for l in hub.lines), hub.lines)
check("het stempel is opgeruimd", "19_test.py" not in json.load(open(os.path.join(USR, S.STAMP_FILE))))

print("Kopie zonder stempel")
w(STD, "20_test.py", V2)
w(USR, "20_test.py", V1)
if os.path.exists(os.path.join(USR, S.STAMP_FILE)):
    os.remove(os.path.join(USR, S.STAMP_FILE))
check("zonder stempel telt als aangepast en blijft", r.copy_state("20_test.py")["kind"] == "zonder_stempel" and not r.sync_standard() and os.path.exists(os.path.join(USR, "20_test.py")))
it = [i for i in r.list() if i["name"] == "20_test.py"][0]
check("zonder stempel toont de melding", it["update"] is True and it["copy_kind"] == "zonder_stempel")
check("origin legt uit dat het zonder stempel is", "zonder stempel" in r.origin("20_test.py"))
r.save("20_test.py", V1 + "# edit\n")
check("opslaan van een kopie zonder stempel verzint geen stempel", not os.path.exists(os.path.join(USR, S.STAMP_FILE)) or "20_test.py" not in json.load(open(os.path.join(USR, S.STAMP_FILE))))
w(STD, "20_test.py", V1 + "# edit\n")
r.save("20_test.py", V1 + "# edit\n")
check("kopie gelijk aan de standaard wordt weggehaald", not os.path.exists(os.path.join(USR, "20_test.py")))

print("Nieuw script (geen kopie)")
w(USR, "eigen.py", "print(1)\n")
r.save("nieuw.py", "print(2)\n")
check("eigen script: geen stempel, geen melding", r.copy_state("eigen.py")["kind"] == "eigen" and "nieuw.py" not in S._stamps())
check("origin van een eigen script", "eigen script" in r.origin("eigen.py"))
check("standaard zonder kopie meldt (standaard)", r.origin("19_test.py").endswith("(standaard)"))
it = [i for i in r.list() if i["name"] == "eigen.py"][0]
check("eigen script heeft geen update-melding", not it.get("update"))

print("Starten toont de versie")
async def go():
    w(STD, "21_test.py", "print('hoi')\n")
    r2, hub2 = fresh()
    sent = []

    async def send(p):
        sent.append(p)
    r2.send = send
    res = await r2.start("21_test.py", simulate=True)
    await asyncio.sleep(0.5)
    if r2.running():
        await r2.stop()
    return sent, hub2, res
sent, hub2, res = asyncio.run(go())
check("bij starten staat de bron in het scriptlogboek en het paneellogboek", any("Script 21" in p.get("text", "") and "(standaard)" in p.get("text", "") for p in sent) and any("(standaard)" in l for l in hub2.lines), (res, [p.get("text") for p in sent][:4]))

print(f"\n{ok} van {ok + fail} gelukt")
sys.exit(1 if fail else 0)
