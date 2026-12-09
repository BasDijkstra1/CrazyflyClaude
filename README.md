# Crazyfly Coding - versie 0.4

Eén centraal paneel voor de Crazyflie. In de browser (op dezelfde computer) bedien je de
drones, breng je een kamer in kaart, schrijf je Python-scripts en stel je alles in. Met
nepdrones (`--sim`) probeer je alles zonder drone. Repository:
https://github.com/BasDijkstra1/CrazyflyClaude

## Starten

```
python -m pip install -r requirements.txt   # één keer
python start_interface.py --sim             # zonder drone (nepdrones)
python start_interface.py                   # met drones (Crazyradio nodig)
```

Op Windows kan ook met dubbelklikken: `start.bat` (met drones) of `start_simulatie.bat`
(zonder drones). `start.bat` installeert de pakketten zelf als ze ontbreken. De browser
opent vanzelf op **http://localhost:8080** (de poort staat in Admin). Ctrl+C in het venster
laat alle drones landen en sluit de verbindingen. Ubuntu: zie hieronder.

## Thema's

Het paneel heeft twee thema's: **donker** (standaard) en het lichte **Saxion-thema**. Met de
knop ◐ (**Licht of donker**) rechtsboven wissel je; de keuze wordt in de browser onthouden.
De stijl staat beschreven in [docs/Visual Style Guide.md](docs/Visual%20Style%20Guide.md).

## Lessen

Lessen (`cursus/`) staan in de repository en komen mee met bijwerken. Een nieuwe lesversie: vervang `lessons-source/`, draai `python tools/maak_cursus.py` en push. Eigen hints per stap voeg je toe in `tools/eigen_hints.json`; draai daarna `python tools/maak_cursus.py`.

## Nieuwe laptop in één keer

Op een kale Ubuntu 24.04-laptop, in een terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/BasDijkstra1/CrazyflyClaude/main/nieuwe_laptop.sh | bash
```

Het script haalt de repository op naar `~/CrazyflyCoding` en draait `install_ubuntu.sh --service`:
pakketten, Python-omgeving, Crazyradio, de service `crazyfly-coding`, het icoon **Crazyfly Coding**
en het update-icoon. Daarna één keer herstarten. De repository is publiek: inloggen is niet nodig.
Opties (achter `bash -s --`): `--droogloop` laat alleen zien wat er zou gebeuren, `--ja` slaat de
bevestigingsvraag over.

## Overstappen van de oude versie

Staat er nog de oude software (het originele project, in `~/CrazyflieDroneCoding` met de service
`crazyflie-panel`)? Draai dan dezelfde regel als hierboven. Het script herkent de oude installatie en doet
dit, in deze volgorde:

1. Het maakt een back-up van alles wat niet in git staat (instellingen, wachtwoord van Admin,
   vluchtgegevens, eigen scripts en Buzz) in `~/crazyfly-backup-<datum>`. Mislukt dat, dan stopt het
   en wordt er niets verwijderd.
2. Het vraagt om bevestiging en stopt dan de oude service, zodat er nooit twee panelen op poort 8080
   draaien. Daarna verwijdert het alleen de bekende oude onderdelen: de service, de polkit-regel, het
   menu-item, de autostart, de iconen **Crazyflie Control** en **Control Panel updaten** en de map
   `~/CrazyflieDroneCoding`.
3. Het haalt Crazyfly Coding vers op in `~/CrazyflyCoding` en maakt de nieuwe service, het menu-item
   en de iconen.
4. Het zet de back-up terug en herstart het paneel.

Probeer eerst met `curl -fsSL https://raw.githubusercontent.com/BasDijkstra1/CrazyflyClaude/main/nieuwe_laptop.sh | bash -s -- --droogloop`.
Doe dit niet tijdens een vlucht: bij het stoppen van de service landen de drones. De back-up blijft
staan tot je hem zelf verwijdert.

## Installeren en starten op Ubuntu (22.04 of nieuwer)

```bash
cd CrazyflyClaude
./install_ubuntu.sh              # pakketten, .venv, Crazyradio en iconen
./start.sh --sim                 # proberen met nepdrones
./start.sh                       # met echte drones
```

Open daarna **http://localhost:8080**. Na de eerste installatie één keer uit- en inloggen
(of herstarten), omdat je dan in de groep `plugdev` zit. Zonder die groep mag je sessie de
Crazyradio niet gebruiken. Steek de Crazyradio na de installatie opnieuw in de USB-poort.

Automatisch starten bij het opstarten van de computer (systemd):

```bash
./install_ubuntu.sh --service
systemctl status crazyfly-coding          # status
journalctl -u crazyfly-coding -f          # logboek
sudo systemctl restart crazyfly-coding    # na het wijzigen van poort of luisteradres
```

**Admin-wachtwoord:** zolang je niets instelt, geldt op elke laptop het standaardwachtwoord dat Bas heeft
gekozen (in de code staat alleen de hash). Wijzigen kan op de admin-pagina onder Wachtwoord wijzigen;
dat geldt dan alleen op die laptop. Een bestand `deploy/admin_preset.json` (zie hieronder) gaat voor
het standaardwachtwoord.

**Voor meerdere laptops met een eigen gedeeld wachtwoord:**

```bash
python3 set_admin_password.py     # één keer, op je eigen computer: maakt deploy/admin_preset.json
```
Kopieer daarna de hele map (met dat bestand erin) naar elke laptop en draai daar
`./install_ubuntu.sh --service`. Het wachtwoord staat alleen als hash in `deploy/admin_preset.json`
en geldt op elke laptop. Wijzigen kan op de admin-pagina; de nieuwe hash komt dan in dat bestand, dat je daarna naar de andere laptops kopieert. Andere sleutels in dat bestand,
zoals `"manual_url"`, gelden als standaardwaarde op elke laptop.

Wat de installatie met `--service` regelt:
- het paneel start bij het opstarten van de laptop, en de browser opent bij het inloggen;
- een icoon **Crazyfly Coding** op het bureaublad en in het programmamenu start het paneel
  (of opent het, als het al draait);
- afsluiten kan alleen via **Admin → Paneel afsluiten** (de drones moeten dan op de grond staan).
  Gewone gebruikers mogen de service wel starten maar niet stoppen. Iemand met sudo-rechten
  kan het systeem altijd nog zelf stoppen.

### Updaten van alle laptops (git)

De software staat in een git-repository. Op elke laptop:

```bash
git clone https://github.com/BasDijkstra1/CrazyflyClaude.git
cd CrazyflyClaude
./install_ubuntu.sh --service
```
Later updaten gaat met `./update.sh` (of het icoon **Crazyfly Coding updaten**): het haalt de nieuwste
versie op, werkt de Python-pakketten bij, zet de rechten van het paneel goed (onder andere de laptop
uitzetten vanuit Admin), zet het update-icoon op het bureaublad en herstart het paneel. Dat vraagt om
sudo en mag niet tijdens een vlucht.

Een laptop waar het paneel al op staat in één keer bijwerken, zonder te weten in welke map het staat:

```bash
curl -fsSL https://raw.githubusercontent.com/BasDijkstra1/CrazyflyClaude/main/laptop_bijwerken.sh | bash
```
 Per laptop blijven
`settings.json`, `admin.json`, `data/`, `cache/` en eigen scripts (alles in `scripts/`) lokaal en
worden niet overschreven.

`deploy/admin_preset.json` (het gedeelde wachtwoord als hash) staat in `.gitignore`. De repository is
publiek: zet dit bestand dus niet in git, maar kopieer het met een USB-stick naar de andere laptops.

### Kennisbank

De map `knowledge/` bevat korte .md-bestanden over de drone en het paneel (per kopje `##`). Het paneel gebruikt ze zelf niet. Buzz (de AI-assistent, zie `handleiding/09-buzz.md`) is een los onderdeel in `external/` dat je installeert met `bash tools/buzz_installeren.sh`; het paneel werkt ook zonder hem.

Test of de Crazyradio gezien wordt: `lsusb | grep -i 1915` (moet een regel geven).

## Wat zit er in het paneel

| Onderdeel | Waar |
|---|---|
| Besturing, kaart, sensoren, decks, motortest, missie | tab **Panel** |
| Python-editor met console en noodstop | tab **Scripts** |
| Handleiding op GitHub | knop **Handleiding** bovenin |
| Systeeminstellingen, wachtwoord, radio-adressen | knop **Admin** (`/admin`) |

### Scripts schrijven en uitvoeren

Kies in de tab **Scripts** een bestand of maak er een met **Nieuw**. `Ctrl+S` slaat op,
`Ctrl+Enter` voert uit. De uitvoer staat in de console, foutmeldingen in het rood.

- De standaard scripts staan in `standaard_scripts/` (in git, dus op elke laptop): 16 scripts van
  een voorbeeld zonder drone tot een expert-opdracht. Een script toevoegen of aanpassen: zet het in die
  map, push, en draai `./update.sh` op de laptops. De map wordt bij elke aanvraag gelezen, dus een nieuw
  script staat meteen in de lijst. Zet bovenin het script in de beschrijving `Niveau: makkelijk.`
  (of normaal, expert).
- **Modus voor het coderen:** bij Instellingen > Coderen kiest de student Makkelijk, Normaal of Expert.
  Makkelijk laat alleen de makkelijke scripts en lessen zien en voegt bouwstenen en uitleg bij fouten toe.
  Expert laat alles zien, met een commando-overzicht en regel/kolom in de editor.
- **Lessen** staan los van de code in `lessen/` (een Markdown-bestand per les, met stappen en plaatjes in
  `lessen/afbeeldingen/`). Rechts in het tabblad Scripts loopt de student er met pijltjes doorheen. Een les
  toevoegen is een bestand toevoegen: zie `lessen/README.md`.
- **Les-paneel:** de knop **Les** in de bovenbalk opent interactieve lessen in een zijpaneel (voortgang lokaal, weg bij de Admin-reset).
  Lessen bijwerken: vervang `lessons-source/` en draai `python tools/maak_cursus.py` (daarna `python tools/check_lessen.py`).
- Past een student een standaard script aan, dan wordt dat een eigen kopie in `scripts/`. Met
  Terugzetten komt het standaard script terug. Eigen scripts en kopieën staan in `scripts/`.
- `import cf_script` geeft de radio-adressen uit de instellingen: `cf_script.uri("A")`.
- Gebruik `cflib` zoals in de Bitcraze-voorbeelden (`SyncCrazyflie`, `MotionCommander`).
- De Crazyradio kan maar door één programma tegelijk gebruikt worden. Is een drone verbonden
  met het paneel, dan vraagt het paneel eerst of die verbinding dicht mag. Een drone die vliegt
  houdt het script tegen.
- **Noodstop** (in de console, bovenin, of de spatiebalk) stopt het script direct, laat het
  paneel alle drones landen en stuurt daarna een stopcommando naar elke drone. De drone stopt
  ook zelf als er geen commando's meer binnenkomen.
- In simulatie (`--sim`) werken scripts die een echte drone nodig hebben niet. De voorbeelden
  melden dat netjes.

### Admin

De eerste keer vraagt `/admin` om een wachtwoord te kiezen (minstens 8 tekens). Het wordt
alleen als hash (scrypt) bewaard in `admin.json`. Na 5 foute pogingen is inloggen een minuut
geblokkeerd. Je vergeet het wachtwoord? Stop het paneel, verwijder `admin.json` en kies een nieuw
wachtwoord (de overige admin-instellingen zijn dan ook weer standaard).

Functies (Admin): **Mapping** zet de missie, de live kaart en Eerdere vluchten in het paneel aan
(standaard uit). **Meerdere drones gebruiken** laat meer dan één drone meedoen, tot 9 (standaard één). Extra drones blijven in
`settings.json` bewaard als hij uit staat.

Instelbaar: handleiding-URL, radio-adres per drone (radio, kanaal, snelheid, adres), poort
en luisteradres, scriptmap, maximale scripttijd en automatisch openen van de browser.

### Handleiding, volledig scherm en meer

- **Handleiding:** de knop opent een zijpaneel rechts (geen nieuw tabblad). Standaard staan daar de
  Bitcraze-tutorials. Het webadres pas je aan op de admin-pagina. Pagina's van bitcraze.io gaan via
  het paneel zelf, in een afgeschermd venster; andere sites worden direct getoond en kunnen
  weigeren om ingesloten te worden. De laptop heeft internet nodig.
- **Positie en gyroscoop:** de drone bepaalt zijn positie met de Kalman-schatter in de firmware. Die
  combineert de gyroscoop en versnellingsmeter met het Flow deck (beweging over de vloer) en de
  hoogtemeter. Alleen met de gyroscoop kan een positie niet: die geeft draaisnelheid, en na een paar
  seconden loopt een positie uit de versnelling zelf weg. Vóór opstijgen en vóór een missie wacht het paneel
  nu tot de gyroscoop en versnellingsmeter stilstaan, zet de Kalman-schatter aan, reset de positie en wacht
  tot de schatting rustig is. Drijft hij daarna toch weg: zorg voor een vloer met een patroon (geen
  effen kleur of glanzend), genoeg licht, hoogte tussen 0,2 en 3 m en een schoon Flow deck.
- **Volledig scherm:** het icoon, de browser bij het inloggen en `start_interface.py` openen het paneel
  in volledig scherm (Chrome/Chromium: F11 om te stoppen; Firefox kioskmodus: Alt+F4 sluit het
  venster). Uitzetten kan op de admin-pagina. De knop ⛶ rechtsboven schakelt volledig scherm.

### Veiligheid van het paneel

- Standaard luistert het paneel alleen op `127.0.0.1`. Andere websites in je browser kunnen het
  niet bedienen: aanvragen met een vreemde `Origin` of `Host` worden geweigerd.
- Wil je erbij vanaf een andere computer, zet dan op de admin-pagina het luisteradres op
  `0.0.0.0` en herstart. Iedereen met toegang kan dan scripts uitvoeren op deze computer
  en de drones bedienen, dus doe dat alleen op een vertrouwd netwerk.

---

# Kamer in kaart brengen (de missie)

Eén of meer Crazyflies (met Flow deck v2 en Multi-ranger deck) vliegen zelf door een
kamer en maken er een plattegrond van. Elke drone vliegt op zijn eigen hoogte en in
zijn eigen strook van de kamer. Na de vlucht krijg je een kaart, exportbestanden en
een verslag.

## In 6 stappen

(Op Ubuntu: zie hierboven. Voor Windows gelden de `.bat`-bestanden.)

1. **Installeren.** Installeer Python 3.10 of nieuwer. Op Windows heeft de Crazyradio
   een USB-driver nodig: installeer die één keer met Zadig (zie de Bitcraze-handleiding
   "Crazyradio on Windows").
2. **Proberen zonder drones.** Dubbelklik `start_simulatie.bat`. De eerste keer worden de
   Python-pakketten geïnstalleerd. De browser opent vanzelf. Druk op **Start** en kijk hoe
   twee nepdrones de nepkamer in kaart brengen.
3. **Instellen.** Dubbelklik `start.bat` (echte drones) en klik rechtsboven op
   **Instellingen**. Vul in:
   - de lengte en breedte van de kamer
   - per drone het radio-adres, de vlieghoogte en de startplek. Meet de startplek vanaf de
     hoek linksonder van de kamer (x langs de lengte, y langs de breedte).
4. **Zoeken en testen.** Zet de drones aan. De interface zoekt bij het opstarten zelf
   naar drones en laat zien welke gevonden zijn. Klik **Zoeken, verbinden en motortest**:
   alle gevonden drones worden verbonden, gecontroleerd, en daarna draaien bij elke drone
   de motoren één voor één kort. Een nieuwe drone die nog niet in de instellingen staat,
   voeg je toe met **Toevoegen**. Zonder interface: dubbelklik `zoek_en_test.bat`.
5. **Klaarzetten.** Zet elke drone plat op zijn startplek met de neus in de x-richting
   (of de richting die je bij "Richting" invulde). Zet de drones aan.
6. **Starten.** Druk op **Start**. De rest gaat vanzelf: verbinden, controle, opstijgen,
   verkennen, landen, kaart en verslag. **Noodstop** (of de spatiebalk) zet alle motoren direct uit en ontarmt.

De resultaten staan in `data/<datum_tijd>/` en onder **Eerdere vluchten** in de interface.

## Wat je krijgt na een vlucht

| Bestand | Inhoud |
|---|---|
| `verslag.md` | samenvatting: dekking, duur, afstand, accu, kleinste afstand tussen drones |
| `kaart.png` | kaart per drone en samen |
| `kaart_raster.csv` | elke kaartcel met kans op bezet (voor Excel of Python) |
| `punten.csv`, `puntenwolk.ply` | gemeten punten op muren en obstakels, als 3D-puntenwolk (MeshLab, CloudCompare) |
| `drone_A.csv`, ... | alle ruwe metingen, 20 per seconde |
| `logboek.txt` | elke melding met tijd |
| `info.json` | instellingen die bij deze vlucht hoorden |

Onder **Eerdere vluchten** kun je een vlucht opnieuw afspelen op de live kaart (1x, 4x, 10x).
Kaart en verslag opnieuw maken: `python build_map.py data/<map>`.

## Zoeken en motortest

- **Zoeken:** de Crazyradio zoekt op alle kanalen. Hij vindt alleen drones waarvan hij het
  adres kent, daarom zoekt hij op het standaardadres (E7E7E7E7E7) en op elk adres uit de
  instellingen. Dat duurt een paar seconden per adres.
- **Motortest:** elke motor draait 0,8 s op laag vermogen (12000 van 65535), te weinig om op
  te stijgen. De test controleert of elke motor het vermogen echt krijgt. Of de motor ook
  draait, zie en hoor je zelf: kijk tijdens de test naar de drone. Noodstop of
  **Motoren uit** breekt de test af.
- Een motor die "geen vermogen" krijgt: de firmware ondersteunt `motorPowerSet` niet, of er
  is iets mis met de verbinding. Draait een motor niet terwijl hij wel vermogen krijgt,
  controleer dan de stekker van die motor en of de propeller vrij draait.

## Veiligheid

- **Noodstop** bovenaan (spatiebalk, of Back op de gamecontroller) zet bij alle drones direct de motoren uit, ontarmt ze en stopt de missie. Rustig landen doe je met Landen.
  **Motoren uit** per drone zet de motoren direct uit; de drone valt dan.
- **Controle voor de start:** accu, decks, sensordata, recht op de grond, niets boven de drone,
  radiokwaliteit. Een drone die niet door de controle komt, stijgt niet op.
- **Accu:** onder de ingestelde spanning landt de drone vanzelf, ook bij handbesturing.
- **Radio weg:** de interface probeert 3 keer opnieuw te verbinden. Hangt de drone dan nog
  in de lucht, dan landt hij. Zonder commando's stopt een Crazyflie zelf na ongeveer 2 seconden.
- **Afstand:** drones komen niet dichter bij elkaar dan de ingestelde afstand. De laagste drone
  wacht, de hoogste heeft voorrang.
- **Kamer:** drones blijven binnen de kamer, op de ingestelde afstand van de rand. Ook bij
  handbesturing kun je niet de kamer uit vliegen.
- **Uitval:** valt een drone uit, dan vliegt de rest door en neemt zijn strook over.

## Zoekpatronen

- **Muur volgen:** zoekt een muur en houdt die rechts. Goed voor de omtrek van de kamer.
- **Raster:** vliegt heen en weer in banen van 50 cm. Snelste dekking in een lege kamer.
- **Willekeurig stuiteren:** rechtdoor tot er iets voor zit, dan een willekeurige draai.
  Werkt ook in een rommelige kamer.

De missie stopt als het ingestelde deel van de kamer gezien is (standaard 90 %) of als de
vliegtijd op is.

## Handbesturing in de interface

Kies een drone (1, 2, ...), klik **Controle voor de start**, dan `T` om op te stijgen.
`W A S D` bewegen, `Q E` draaien, `R F` hoger en lager, `L` landen.
Rechts zie je het 3D-model, de afstandssensoren, gyro, versnelling, motoren, LED's en
kun je elke parameter lezen en schrijven.

## Zonder interface

```
python main.py                 hele missie, wacht op Enter voor het opstijgen
python main.py --drones A      alleen drone A
python main.py --sim --yes     met nepdrones, zonder te wachten
python simulate.py             snelle simulatie (een paar seconden)
python simulate.py --fail A:30 drone A valt na 30 s uit
python zoek_en_test.py         zoeken, verbinden en motortest (of zoek_en_test.bat)
python test_sensors.py A       sensoren van A uitlezen zonder te vliegen (of test_sensoren.bat)
python test_alles.py           alle tests, ongeveer een minuut
```

## Mapstructuur

```
CrazyflyClaude/
├── start.bat, start_simulatie.bat, zoek_en_test.bat, test_sensoren.bat   dubbelklikken
├── install_ubuntu.sh    installatie op Ubuntu (--service voor systemd), start.sh start het panel
├── deploy/              udev-regels voor de Crazyradio en het sjabloon van de systemd-service
├── settings.json        jouw instellingen (wordt gemaakt bij Opslaan)
├── admin.json           admin-instellingen en de wachtwoordhash (alleen leesbaar voor jou)
├── standaard_scripts/   standaard scripts voor alle laptops (in git)
├── scripts/             eigen scripts en aangepaste kopieën (alleen op deze laptop)
├── lessen/              lesmateriaal: een bestand per les, plaatjes in lessen/afbeeldingen/
├── handleiding/         handleiding (Markdown), plaatjes in handleiding/afbeeldingen/, hulp.json
├── tools/maak_handleiding_plaatjes.py   maakt de schermafbeeldingen voor handleiding en lessen opnieuw
├── cf_script.py         hulpje voor scripts (radio-adressen uit de instellingen)
├── test_panel.py        tests van scripts, admin en paneel
├── config.py            standaardwaarden en controle van de instellingen
├── start_interface.py   interface starten
├── main.py              missie zonder interface
├── zoek_en_test.py      zoeken, verbinden en motortest zonder interface
├── simulate.py          snelle simulatie
├── build_map.py         kaart, export en verslag van een vlucht
├── test_alles.py        tests
├── core/                de logica, los van de drone
│   ├── safety.py        veiligheidsregels: kamer, strook, afstand, accu, tijd
│   ├── explorer.py      zoekpatronen
│   ├── flight.py        opstijgen, verkennen, landen
│   ├── commander.py     het enige punt waar de vlucht de drone aanstuurt
│   ├── mapping.py       kaart (occupancy grid) en dekking
│   ├── export.py        CSV en PLY
│   ├── report.py        verslag.md
│   ├── plotting.py      kaart.png
│   ├── data_logger.py   CSV, logboek en info.json
│   ├── drone_state.py   gedeelde toestand van de drones
│   ├── sensors.py       hulpfuncties voor de sensoren
│   ├── errors.py        foutmeldingen in gewone taal
│   └── decks.py         welke decks er zijn en hoe je ze test
├── drivers/             de verbinding met de drone
│   ├── crazyflie.py     echte Crazyflie via de Crazyradio
│   ├── sim.py           nepdrone (A: buzzer, B: LED-ring, nieuwe drone: AI-deck zonder Flow)
│   ├── sim_aideck.py    nep-AI-deck camera
│   └── sim_world.py     nepkamer
├── gui/                 interface-server
│   ├── hub.py           drones, missie en logboek bij elkaar
│   ├── drone_link.py    één drone: verbinden, controle, handbesturing, parameters
│   ├── mission.py       de missie van begin tot eind
│   ├── aideck.py        camerabeeld van het AI-deck via wifi
│   └── server.py        webserver en websocket
└── web/                 de pagina in de browser
```

**Ander type drone of sensor aansluiten:** schrijf een nieuw bestand in `drivers/` met een
functie `open_link()` (zie de uitleg bovenin `drivers/crazyflie.py`) en kies het in
`drivers/__init__.py`. Een ander zoekpatroon: voeg een klasse toe in `core/explorer.py`.
De rest blijft hetzelfde.

## Andere drones en decks testen

Elke Crazyflie verbindt, welke decks er ook op zitten. Bij het verbinden leest de app welke
decks erop zitten (chips op de dronekaart). Rechts onder **Decks** staat per deck een test:

| Deck | Test |
|---|---|
| Buzzer | speelt een deuntje; ook zelf geluiden kiezen en afspelen |
| LED-ring | rood, groen, blauw, wit en koplampen; zelf effect en kleur kiezen, kleurknoppen en een regenboogtest (ook tijdens het vliegen) |
| Color LED deck | kleur kiezen voor de onder- en bovenkant, kleurknoppen en een regenboogtest |
| AI-deck | camerabeeld via wifi (zie hieronder) |
| Micro SD | controleert of de kaart klaar is om te loggen |
| Flow deck / Z-ranger | drone optillen: de hoogte moet meeveranderen |
| Multi-ranger | hand voor elke sensor houden |
| Active marker | LED's even aan |
| alle andere | herkend; lees en schrijf hun parameters en volg hun logwaarden |

Onder **Logwaarden volgen** kies je elke sensorwaarde die de firmware kent (tot 6 tegelijk).
Het parameterveld vult zich met alle parameters van die drone.

**Zoeken, verbinden en motortest** doet ook de decktests die geen handwerk nodig hebben
(buzzer, LED-ring, SD-kaart, marker).

Een drone zonder Flow-, Lighthouse- of Loco-deck kan niet zelf blijven hangen. Die kun je
verbinden en testen, maar opstijgen weigert de app. Aan het in kaart brengen doen alleen
drones mee met een Flow deck (of ander positiedeck) en een Multi-ranger.

**AI-deck camera (beta):** het deck draait NanoCockpit. Zie de sectie "AI deck (beta)" onderaan.

## Motoren draaien bij de motortest, maar niet bij opstijgen

De motortest stuurt de motoren rechtstreeks aan. Opstijgen gaat via de **supervisor** in de
firmware, en die laat de motoren pas draaien als de drone gearmd is en niets mis is.
De app leest die toestand uit (regel **Firmware** rechts) en armt de drone zelf vlak voor
het opstijgen. Lukt het toch niet, dan staat in het logboek waarom:

| Firmware | Wat te doen |
|---|---|
| vergrendeld | na een noodstop of crash: drone uit en weer aan |
| gecrasht | recht neerzetten; lukt het niet, uit en weer aan |
| ligt scheef | plat en recht neerzetten |
| controle niet gehaald | decks controleren, uit en weer aan |
| onbekend | oude firmware: update via de cfclient (Connect > Bootloader) |

Meldt hij dat cflib niet kan armen: `python -m pip install -U cflib`.

## Bekende beperkingen

- De Flow deck drift. Na een paar minuten kan de positie tientallen centimeters afwijken.
  Houd vluchten kort en zet de drones steeds op dezelfde plek. Met het Lighthouse-systeem
  wordt de kaart veel nauwkeuriger.
- Vliegt een drone boven een andere, dan meet de Flow deck van de bovenste de onderste als
  vloer en verspringt zijn hoogte. De stroken zijn er om dat te voorkomen.
- Alles is getest in simulatie. Bij de eerste echte vlucht: begin met één drone en een
  korte vliegtijd (30 s), en houd de noodstop onder je vinger.
- Kantelt de neus in het 3D-model de verkeerde kant op, zet dan `PITCH_SIGN` bovenaan
  `web/drone3d.js` op -1.

## Drone zoeken en verbinden

Standaard staat er geen drone in het paneel. Zet je drone aan en klik op **Zoeken, verbinden en
motortest**. Wordt er precies één nieuwe drone gevonden, dan komt die er meteen bij als drone A,
wordt hij verbonden en worden de motoren getest. Staan er meer drones aan in het lokaal, dan kies je je
eigen drone met **Toevoegen** in de lijst onder de zoekknoppen. Eén drone die op buurkanalen of een
andere snelheid antwoordt, telt maar één keer. Later kan een laptop een vaste drone krijgen.

## Handleiding

De eigen handleiding voor cursisten staat als Markdown in `handleiding/`: een hoofdstuk "Begin hier", dan
drone, veiligheid, accu en lampjes, het paneel, verbinden, vliegen, sensoren, Python-scripts, problemen
oplossen, een deel voor docenten en een overzicht van commando's. Alle plaatjes staan in
`handleiding/afbeeldingen/`. De knop **Handleiding** in het paneel toont hem, ook zonder internet
(`/handleiding/`).

De handleiding past zich aan op waar de student mee bezig is: de knop opent het hoofdstuk bij het
huidige onderdeel (verbinden, vliegen, scripts, instellingen, ...), naast veel titels staat een **?** met
uitleg bij dat onderdeel, en bovenin de handleiding staat "Nu: ..." met een knop naar het bijbehorende
hoofdstuk. Welk hoofdstuk bij welk onderdeel hoort, staat in `handleiding/hulp.json`.

Pas een bestand aan, push, en na een update staat de nieuwe tekst op alle laptops. De schermafbeeldingen
maak je opnieuw met `python tools/maak_handleiding_plaatjes.py`. In Admin kun je de knop ook naar een
webadres laten wijzen.

## Buzz, de AI-assistent

Buzz zit er tijdelijk niet in; een collega voegt hem later zelf toe. De vorige versie staat in de
geschiedenis van git (tot en met versie 1.41).

## Grenzen

Grenzen werken in drie lagen: een vaste grens in de code, een plafond van Admin en de waarde van de
student (Instellingen en het schuifje in het paneel). De student kan nooit voorbij het plafond, en het
plafond nooit voorbij de vaste grens. De hoogte kan nooit boven 1,2 m.

| Grens | Standaard | Plafond (Admin) | Vaste grens |
| --- | --- | --- | --- |
| Maximale hoogte | 0,8 m | 1,0 m | 1,2 m |
| Maximale snelheid | 0,3 m/s | 0,5 m/s | 1,0 m/s |
| Afstand tot obstakel (minimaal) | 0,3 m | 0,3 m | 0,15 m |
| Automatisch landen onder | 3,4 V | 3,4 V | 3,0 V |
| Opstijgen vanaf | 3,7 V | 3,7 V | 3,3 V |

Bij een **obstakel** (Multi-ranger) remt de drone af voor de ingestelde afstand (25 cm
ervoor, plus 0,6 s reactietijd keer de snelheid) en gaat hij niet verder dan die afstand. Komt hij er
toch binnen, dan duwt hij zich met hooguit 0,15 m/s terug. Bij handbesturing zijn er geen muren op basis van de geschatte
positie (geen kamerrand en geen border): die schatting van het Flow deck loopt weg, en dan stopte de
drone voor een muur die er niet was.

## Besturen: de stappen

1. **Zoeken, verbinden en motortest** (links) zoekt de drones, verbindt en test de motoren.
2. **Controle voor de start** laat zien of alles klaar is.
3. **Armen** zet de motoren klaar; de drone stijgt nog niet op. **Ontarmen** zet ze weer vast.
4. **Opstijgen** (T). Is de drone net gearmd, dan wacht hij 1 seconde. Niet gearmd? Dan armt hij eerst zelf.
5. Bewegen met W A S D, draaien met Q E, hoger en lager met R F. **Landen** met L.
6. **Noodstop** (spatiebalk) zet alle motoren direct uit en ontarmt.

Na het armen zet de firmware het bit "kan gearmd worden" uit. Dat werd eerder als fout gezien, waardoor
opstijgen werd geweigerd. Gearmd telt nu als klaar.

## Bronvermelding

Dit project is gebaseerd op het originele project **CrazyflieDroneCoding**
(https://github.com/BasDijkstra1/CrazyflieDroneCoding).


## AI deck (beta)

**BETA.** Het camerabeeld van het AI deck verschijnt als klein paneel onderin de 3D-weergave en is in scripts beschikbaar als `cf_script.camera.get_frame()`. Het kan nog veranderen.

- Het AI deck (1.1 op een Crazyflie 2.1) draait NanoCockpit: de ESP32 met de NanoCockpit-firmware en de GAP8 met `aideck_gap8_nanocockpit_streamer.bin`.
- **Elke drone heeft een geflasht AI deck nodig** (flashen met JTAG, per drone).
- Het deck maakt zelf het wifi-netwerk **aideck-nanocockpit**. Verbind de laptop daarmee. Het IP-adres van het deck is **192.168.4.1** (instelbaar; `aideck.local` werkt niet op Ubuntu 24).
- **Op dat wifi heeft de laptop geen internet.** Doe updates en Buzz dus eerst, of gebruik een tweede wifi-adapter of een kabel.
- **Wifi automatisch verbinden (Linux, standaard aan):** bij **Camera aan** onthoudt de app de actieve verbinding (`nmcli`), verbindt met `aideck-nanocockpit` (eerst een opgeslagen profiel, anders een open netwerk), wacht maximaal ~15 s op een IP in 192.168.4.x en start dan pas de ontvanger. Bij **Uit** sluit de app eerst de verbinding met het deck en zet daarna de oorspronkelijke wifi weer aan (was er alleen een kabel, dan blijft die gewoon actief). Uitzetten kan in Instellingen, "Camera (beta)": "Wifi van het AI deck automatisch verbinden". Er worden geen wachtwoorden opgeslagen; heeft het netwerk er een nodig, dan meldt het paneel dat en verbind je handmatig. Zolang de pc met het deck-wifi verbonden is, meldt het paneel dat er geen internet is.
- **Optioneel, alleen nodig als de service geen wifi mag wisselen** (melding "Not authorized to control networking": de service draait zonder bureaubladsessie). Bas installeert dit zelf, de app doet dat nooit. Maak als root het bestand `/etc/polkit-1/rules.d/50-crazyfly-wifi.rules`:

  ```
  polkit.addRule(function(action, subject) {
      if (subject.user == "dccadmin" && action.id.indexOf("org.freedesktop.NetworkManager.") == 0 &&
          (action.id.indexOf("network-control") > 0 || action.id.indexOf("wifi.scan") > 0 ||
           action.id.indexOf("settings.modify") > 0 || action.id.indexOf("enable-disable-wifi") > 0)) {
          return polkit.Result.YES;
      }
  });
  ```

  Daarna `sudo systemctl restart polkit` (of herstart de pc) en `sudo systemctl restart crazyfly-coding`. Verwijderen: het bestand weghalen. Dit geeft de gebruiker dccadmin de rechten om netwerkverbindingen te wisselen; gebruik het alleen op de eigen pc.
- Controleren na **Uit**: `ss -tn dst 192.168.4.1` mag niets tonen (geen halve verbinding meer). Na het stoppen of herstarten van de service sluit de app ook alles netjes.
- Na een power cycle van de drone: ziet de app 10 s geen beeld, dan sluit hij de verbinding helemaal en maakt hij er één nieuwe (eerste poging na ~3 s, daarna 5, 10, 20, 30 s). Het logboek meldt elke poging en elke reden van sluiten.
- **Accu in het paneel:** de spanning (gefilterd) is het hoofdgetal; het percentage is een schatting uit de spanning in rust (curve in `web/app.js`, niet uit de drone) en daalt tijdens het vliegen langzaam ("onder belasting"). De waarschuwing "Accu bijna leeg" gaat op de ruwe spanning (onder 3,50 V, aanhoudend 1,5 s; leeg onder 3,35 V). De firmware van de drone is niet aangepast.
- De drone blijft gewoon via de Crazyradio gaan; het beeld komt los daarvan via wifi.
- Snel aanzetten: in het deckspaneel van een drone met AI deck op **Camera aan** klikken (alleen voor deze sessie). Vast aanzetten: in Instellingen onder "Camera (beta)": "AI-deck camerabeeld" op Ja en vul het IP-adres in. Standaard staat het uit. Zonder deck meldt het paneel rustig "Geen AI deck verbinding" en probeert het stil opnieuw.
- In een script: `cf_script.camera.is_connected()` en `cf_script.camera.get_frame()` (numpy-array, grijs, hoogte x breedte).
- Techniek: een kleine eigen ontvanger (`gui/aideck_nc.py`) voor het NanoCockpit-protocol (CPX over TCP, poort 5000), omdat de viewer van Bitcraze Python 3.14 vraagt. Alleen het protocol is nagebouwd, geen code overgenomen. De bron is `aideck_cpx_streamer` in bitcraze/aideck-gap8-examples (nanocockpit/client, Elia Cereda e.a., IDSIA), Apache-2.0 volgens de pyproject.toml van die viewer; een los LICENSE-bestand vond ik daar niet. Het artikel: Cereda, Giusti, Palossi, "NanoCockpit".
- Werkt het beeld niet? Sluit de viewer en zet het camerabeeld in het panel uit (het deck praat met één client tegelijk), en draai `python3 tools/aideck_probe.py` (optioneel met IP, poort en seconden). Stuur de uitvoer door.
- Het paneel is te verslepen aan de kop, te vergroten met het handvat rechtsonder; dubbelklik op de kop klapt in. Positie en grootte worden per browser onthouden. Het Scripts-tabblad toont het beeld ook; voorbeeld: `16_camera_lezen.py`.
- Afhankelijkheden: numpy en Pillow (Pillow komt al mee met matplotlib). Er is niets nieuws te installeren.

## Handgebaren (beta)

**BETA, prototype, alleen herkennen.** Niets met de drone en niets in de web-app; de app heeft deze pakketten niet nodig. Plan voor later: `docs/GEBAREN_PLAN.md`.

Herkend: open hand (5 vingers), 1, 2, 3 en 4 vingers (4 = duim tegen de hand), vuist, duim omhoog, duim omlaag, wijzen (links, rechts, omlaag) en geen hand, met het aantal gestrekte vingers (met hysterese tegen flikkeren), met de positie van de hand (x, y van 0 tot 1) en een grove afstand (handgrootte). Een gebaar telt pas na ~0,4 s stabiel.

**Installeren en starten op de Ubuntu-pc** (Python 3.12, aparte omgeving):

```
python3 -m venv .venv-gebaren
source .venv-gebaren/bin/activate
pip install -r requirements-gebaren-beta.txt
python tools/gesture_probe.py              # met venster
python tools/gesture_probe.py --headless   # alleen tekst
python tools/test_gesture_logic.py         # tests, zonder camera
```

**Modelbestand (zelf neerzetten, het script downloadt niets).** MediaPipe 1.x heeft alleen de nieuwe Tasks-API (`HandLandmarker`); de oude `solutions.hands` bestaat daar niet meer. Die API heeft een modelbestand nodig:

- Bestand: `hand_landmarker.task` (ongeveer 7 MB)
- Van: https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task
- Naar: `tools/models/hand_landmarker.task` (map zelf aanmaken), of ergens anders met `--model pad`

Bijvoorbeeld: `mkdir -p tools/models && wget -O tools/models/hand_landmarker.task <de URL hierboven>`

Meldingen: geen rechten op `/dev/video0` (voeg jezelf toe aan de groep `video`), camera in gebruik (sluit browser of Zoom), geen scherm (gebruik `--headless`).

### Gebaren: beeld van het AI deck en gezichten (beta)

Hetzelfde script leest ook het deckbeeld (`--bron aideck`, standaard `--host 192.168.4.1 --poort 5000`) en kan gezichten opmerken (`--gezichten`: alleen dát er een gezicht is, met positie en grootte; geen herkenning van personen, niets wordt opgeslagen). Het deck laat **maar één verbinding tegelijk** toe: zet de camera in de app uit (knop Uit) en sluit andere kijkers. De pc moet zelf op de wifi van het deck zitten (`aideck-nanocockpit`); dit script wisselt geen wifi. Beperkingen: `docs/GEBAREN_PLAN.md`.

**Extra modelbestand voor gezichten (zelf neerzetten, niets wordt automatisch gedownload):**

- Bestand: `blaze_face_short_range.tflite` (klein, ongeveer 0,2 MB)
- Van: https://storage.googleapis.com/mediapipe-models/face_detector/blaze_face_short_range/float16/latest/blaze_face_short_range.tflite
- Naar: `tools/models/blaze_face_short_range.tflite` (of `--face-model pad`)

Starten met de drone aan en de pc op het deck-wifi:

```
source .venv-gebaren/bin/activate
python tools/gesture_probe.py --bron aideck                       # gebaren, met venster
python tools/gesture_probe.py --bron aideck --gezichten --headless
python tools/gesture_probe.py --bron aideck --vergroting 3 --drempel FINGER_MARGIN=0.2
```

De deckdrempels staan apart in `tools/gesture_profiles.py` (profiel `aideck`), zodat de webcamwaarden gelijk blijven.

### Gebaren en gezichten in de app (beta)

**BETA, alleen tonen.** Er gaat niets naar de drone. De app zelf heeft mediapipe niet nodig: de herkenning is een los, optioneel proces (`tools/gesture_worker.py`) dat met de Python van `.venv-gebaren` draait (instelbaar met `GESTURE_PYTHON` in `config.py`, of de omgevingsvariabele `CF_GESTURE_PYTHON`). Het proces maakt **geen** verbinding met het deck: het haalt de beelden bij de app op (`/api/aideck/raw`, zoals `camera.get_frame()`) en geeft de uitkomst terug. Er wordt niets opgeslagen en geen enkele persoon herkend.

- Maak de omgeving en de modelbestanden eerst klaar, zie "Handgebaren (beta)" hierboven (`.venv-gebaren`, `hand_landmarker.task`; voor gezichten ook `blaze_face_short_range.tflite`, beide in `tools/models/`).
- Zet de camera aan en klik bij het camerabeeld onder de 3D-weergave op **Herkenning: uit** (standaard uit, wordt niet onthouden). Het paneel toont een regel met het gebaar, of er een gezicht is en de beelden per seconde, en kaders om de hand (groen) en het gezicht (oranje). Alles is als BETA gemarkeerd.
- Ontbreekt `.venv-gebaren`, mediapipe of een modelbestand, dan staat in het paneel wat er ontbreekt en werkt de app gewoon door. Een fout of crash van het proces stopt alleen de herkenning. Ontbreekt alleen het gezichtsmodel, dan werken de gebaren en staat "gezichten uit" in de regel.
- Het proces stopt bij Camera uit, bij Herkenning uit, bij het stoppen van de app, en als de app niet meer bereikbaar is (geen weesproces). Controleren op de pc: `pgrep -af gesture_worker` mag daarna niets tonen.
- In scripts: `cf_script.camera.get_gesture()` geeft `"open_hand"`, `"fist"`, `"thumb_up"`, `"thumb_down"`, `"one_finger"`, `"two_fingers"`, `"three_fingers"`, `"four_fingers"`, `"point_left"`, `"point_right"`, `"point_down"` of `"unknown"`, en `None` bij geen hand of als de herkenning uit staat. `cf_script.camera.face_present()` geeft `True` of `False`. De herkenning moet dan aan staan. Voorbeeld: `17_gebaar_lezen.py`.

### Vliegen op handgebaren (beta, script 18)

**BETA.** Voorbeeldscript `standaard_scripts/18_vliegen_op_gebaren.py` (niveau normaal). Het gebruikt `camera.get_gesture()`-herkenning uit de vorige sectie en alleen de bestaande aansturing van scripts: cflib `MotionCommander` (`start_linear_motion`, `stop`, opstijgen en landen via het `with`-blok), met arming zoals de andere vliegscripts. Geen eigen setpoints.

- **DROOG = True (standaard):** het script print alleen wat het zou doen ("zou nu naar links bewegen"). Zet DROOG op False om echt te vliegen, buiten, met de noodstop binnen bereik.
- **Start:** herkenning aan en beeld aanwezig, anders stopt het met een duidelijke melding. Dan 5 s aftellen en opstijgen naar HOOGTE (0,5 m).
- **Gebaren:** open hand = hoveren, vuist = landen en stoppen, wijzen links/rechts = zijwaarts (links en rechts van de drone), duim omhoog/omlaag = hoger/lager. Geen vooruit of achteruit. **Manoeuvres** (even vasthouden, HOUD_MANOEUVRE 0,8 s): 1 vinger = 360° naar links draaien, 2 vingers = 360° naar rechts, 3 vingers = ja-knikje (2× 0,2 m omhoog en omlaag), 4 vingers = nee-schudden (2× 25° links en rechts). Een manoeuvre start alleen als de drone hovert op minimaal HOOGTE_MIN, de vliegtijd niet bijna om is, en na een wachttijd van WACHT_MANOEUVRE (2 s) sinds het vorige; hetzelfde gebaar moet eerst wisselen voor het opnieuw start. Tijdens een manoeuvre staan de geen-hand- en herkenningstimers stil en worden gebaren genegeerd; daarna beginnen de timers opnieuw. Duurt een manoeuvre langer dan MAX_MANOEUVRE (25 s) of gaat er iets fout: landen. Gebruikte cflib-functies: `MotionCommander.turn_left`, `turn_right`, `up`, `down`, `start_linear_motion`, `stop`. Elke stap duurt STAP (0,5 s) en wordt herhaald zolang het gebaar blijft, hoogstens MAX_STUK (3 s) aan een stuk; daarna hoveren tot een ander gebaar.
- **Veiligheid:** snelheid nooit boven 0,3 m/s, hoogte tussen 0,2 en 1,2 m (instelbaar binnen die grens), vliegtijd MAX_TIJD (90 s). Geen hand 2 s: hoveren; 6 s: landen. Herkenning stopt of beeld ververst niet meer (ongeveer 4 s): landen. Elke fout: landen.
- **Stop en Noodstop in de app:** Stop stuurt Ctrl+C naar het script, het `with`-blok landt de drone, en na ongeveer 2 s wordt het script hard gedood (de firmware zet de motoren dan zelf uit als er geen commando's meer komen). Noodstop doodt het script meteen en zet de motoren uit. Dat is gelezen in `gui/scripts.py`, niet met een echte drone geprobeerd.
- **Instellingen bovenin het script:** DROOG, DRONE, HOOGTE, HOOGTE_MIN, HOOGTE_MAX, SNELHEID, STAP, MAX_STUK, MAX_TIJD, GEEN_HAND_HOVER, GEEN_HAND_LAND, VERLIES_LAND, DRAAI_SNELHEID (45°/s, nooit boven 90), KNIK_AFSTAND, SCHUD_HOEK, HOUD_MANOEUVRE, WACHT_MANOEUVRE, MAX_MANOEUVRE, VOOR_HOVER.
- **Gebaardrempels** staan apart voor webcam en deck in `tools/gesture_profiles.py` (o.a. FINGER_MARGIN, FINGER_HYST, ONE_ANGLE, SIDE_ANGLE, DOWN_ANGLE). 1 vinger = wijsvinger binnen ONE_ANGLE van recht omhoog; wijzen links/rechts binnen SIDE_ANGLE van horizontaal; ertussen is het "onbekend", dus ze overlappen nooit. `tools/gesture_probe.py` toont het aantal gestrekte vingers en de duim om de drempels af te stellen. Let op: een open hand met de duim half naar binnen kan als 4 vingers gelden (dat is dan nee-schudden na 0,8 s vasthouden).
- Tests: `python test_gebaar_vliegen.py` (nagemaakte gebaren en klok, geen drone).

### Na een script weer verbinden (beta.12)

Het paneel koppelt de drone los voordat een script start (de Crazyradio kan maar één verbinding tegelijk). Sinds beta.12 verbindt het paneel de drone na het script weer (`gui/scripts.py`, `_reconnect_after`), hoe het ook eindigde: klaar, vuist, Stop, Noodstop, fout of maximale tijd. Er zijn maximaal 3 pogingen met een logregel per poging. Na een Noodstop gebeurt het pas als de motoren uit zijn. Lukt het niet, dan staat in het logboek dat je op Verbinden moet klikken (is de drone aan en de accu vol?). Een drone die niet voor het script verbonden was, wordt niet verbonden.

### Vingers afstellen (beta.12)

Werken 1 tot 4 vingers niet bij jou, zet dan in het camerapaneel de herkenning aan en klap "Vingers (debug)" open. Daar staat per vinger de waarde (tip-pols minus middelste gewricht-pols, in handlengtes), of hij als gestrekt telt, de drempels (aan/uit), de duimwaarde en de hoek van de wijsvinger. `tools/gesture_probe.py` toont dezelfde regels onderin het beeld (`--debug` ook in de terminal). Meld die getallen bij een gebaar dat niet werkt. Zet drempels in `tools/gesture_profiles.py` of tijdelijk met `--drempel NAAM=WAARDE`. Deck-wijzigingen in beta.12: FINGER_MARGIN 0,16 naar 0,12 (een vinger die schuin naar de camera wijst is korter in beeld), THUMB_UP_RISE 0,90 naar 0,75 (duim omhoog/omlaag haalde die hoogte niet), ONE_ANGLE 35 naar 40 graden (de zones blijven onder 90 graden samen, dus overlappen nooit). Webcam en bestaande gebaren (open hand, vuist, wijzen links/rechts) zijn niet veranderd.

### Meetstand voor de gebaren (beta.13)

`tools/gesture_probe.py --kalibreer` is een begeleide meting. Per gebaar (open hand, vuist, 1, 2, 3 en 4 vingers, duim omhoog, duim omlaag, wijzen links en rechts) staat er een aftelling van 3 s, daarna wordt ongeveer 3 s gemeten. Per gebaar komt in de terminal een tabel met minimum, mediaan en maximum van de waarde per vinger, de duim (uitstrek en hoogte), het aantal gestrekte vingers, de hoek van de wijsvinger en de handgrootte, plus hoe vaak het gevraagde gebaar herkend werd en wat het anders gaf. Aan het eind staat een overzichtstabel (plak die gerust) en een VOORSTEL voor drempels. Het voorstel wordt niet toegepast: probeer het met `--drempel NAAM=WAARDE` of zet het in `tools/gesture_profiles.py`. Er wordt niets opgeslagen (geen beelden, geen landmarkpunten, geen bestanden).

```
source .venv-gebaren/bin/activate
python tools/gesture_probe.py --kalibreer                       # webcam, met venster
python tools/gesture_probe.py --kalibreer --headless            # webcam, alleen terminal
python tools/gesture_probe.py --kalibreer --bron aideck         # deck (drone aan, pc op de wifi van het deck, camera in de app uit)
python tools/gesture_probe.py --kalibreer --bron aideck --headless
```

Duim omhoog (beta.13): de duim is ongeveer een handlengte lang, dus een duim die bijna loodrecht staat haalde de oude drempels (webcam 0,80, deck 0,75) amper. THUMB_UP_RISE is nu webcam 0,65 en deck 0,55, en bij duim omhoog/omlaag hoeft de duim minder ver uit te staan (THUMB_OUT_VERT 0,80 van THUMB_OUT). Omhoog en omlaag zijn elkaars spiegel (teken van de hoogte), dus ze lopen niet in elkaar over; de vuist met duim tegen de vingers blijft een vuist (test). Script 18 gebruikt de naam `thumb_up` goed (hoger). Of dit op een echte hand klopt moet de meetstand laten zien.

### Gebaren in het Scripts-tabblad (beta.13)

Bij een draaiend script toont het camerabeeld in het Scripts-tabblad nu ook het kader om hand en gezicht, de gebaarnaam, het aantal vingers, de uitklapbare debugregel en een regel "Script:" met de laatste regel die het script print (script 18 logt elk gezien gebaar en elke actie). Het gebruikt dezelfde statusopvraag als het paneel in de 3D-weergave, dus er komt geen extra belasting op het beeld bij. Staat de herkenning uit, dan staat er dat die aan moet (knop "Herkenning" bij het camerapaneel in de 3D-weergave).

### Duimgebaren op duimlengte (beta.14)

Gemeten op het deck: de duimhoogte alleen scheidt duim omhoog/omlaag niet van een vuist, de duimlengte wel (vuist max 0,66, duim omhoog min 1,11). Nu geldt: vier vingers gebogen en duimlengte boven `THUMB_LEN` (deck 0,95) is een duimgebaar; hoogte boven +`THUMB_UP_RISE` (deck 0,20) is omhoog, onder -0,20 omlaag, ertussen "onbekend" (geen vuist). Een korte duim tegen de vingers blijft een vuist. Open hand, 4 vingers en wijzen zijn niet veranderd. Webcam: `THUMB_LEN` 0,68 en `THUMB_UP_RISE` 0,65 (zelfde gedrag als voorheen; de webcammeting was niet bruikbaar). Nieuw: een lange duim opzij met vier gebogen vingers is nu "onbekend" in plaats van vuist. De meetstand stelt `THUMB_LEN` en `THUMB_UP_RISE` voor op basis van lengte en hoogte.

### Meetstand en vingers in de app (beta.15)

Bij `--kalibreer --bron aideck` staat bij wijzen links/rechts "(vanuit jouw kant; het deck ziet dit gespiegeld)": het deckbeeld is niet gespiegeld, dus de omgekeerde uitkomst is daar de verwachting en telt als goed. Script 18 is niet aangepast. Na het aftellen wacht de meting `--wacht` seconden (standaard 1) en beelden waarin de hand sterk verspringt of niet in beeld is tellen niet mee.

Vingers werken in de probe maar niet in de app: ik heb in de code geen verschil gevonden. Worker en probe halen dezelfde pixels (`decode_frame`), gebruiken hetzelfde deckprofiel, dezelfde vergroting en conversie, en nu ook dezelfde stap (`gesture_logic.step`). Het aantal vingers gaat mee naar het paneel; script 18 gebruikt `one_finger` tot `four_fingers` goed gespeld. Controleer dus eerst: (1) herstart de service (`systemctl restart crazyfly-coding`) zodat de nieuwe code en drempels draaien, (2) klap in het paneel "Vingers (debug)" open: de regel `nu: ..., stabiel: ...` laat zien of het gebaar wel herkend maar niet stabiel wordt (de app wacht 8 opeenvolgende beelden). Meld die regel als het nog niet werkt.

### Zien waarom script 18 iets niet doet (beta.16)

Het script logt nu elke verandering van het gezien gebaar (naam zoals het script die ontvangt, hoe lang het vorige stabiel was, en de hoogte met bron: gemeten of geschat) en, bij een manoeuvregebaar dat niet start, de reden in gewone woorden: te kort vastgehouden (x van y s), wachttijd loopt nog, drone hovert nog niet (voorhover), hoogte te laag, vliegtijd bijna om, zelfde gebaar als vorige keer (eerst wisselen) of manoeuvres uit. Alleen bij een verandering of nieuwe reden, dus het logboek loopt niet vol. Nieuwe instellingen: `HOOGTE_CHECK_MANOEUVRE` (standaard True; False negeert de hoogtecontrole) en `MANOEUVRES_AAN`. Het script leest nu de echte hoogte van het Flow deck (`stateEstimate.z`, alleen lezen via een log-variabele zoals scripts 01 en 05) en gebruikt die boven de schatting; lukt dat niet, dan staat dat in het logboek en schat het de hoogte (snelheid x tijd, begrensd op HOOGTE_MIN tot HOOGTE_MAX). Een onbekend gebaar (`unknown`), ook een onbekend duimgebaar, laat het script niet landen: alleen een echte vuist. De namen `one_finger` tot `four_fingers`, `thumb_up` en `thumb_down` komen ongewijzigd van de worker bij `camera.get_gesture()` (getest). Dat de worker voor dezelfde pixels dezelfde naam geeft als de probe is ook getest (gedeelde stap `gesture_logic.step`).

Aantal beelden dat een gebaar gelijk moet zijn: `GESTURE_FRAMES` in `config.py` (standaard 8, of omgevingsvariabele `CF_GESTURE_FRAMES`; de probe gebruikt 6). De worker logt bij het aanzetten welke versie van `gesture_logic` en `gesture_profiles` (gewijzigd-tijd), welk deckprofiel en hoeveel beelden hij gebruikt ("Herkenning draait: ..."), en daarna de verwerkte beelden per seconde. De app stopt de oude worker altijd voor een nieuwe start. Zie je die tijden niet veranderen na een update, herstart dan de service.

### Standaardscripts en eigen kopieën (beta.17)

Een kopie in `scripts/` ontstaat zodra je een standaardscript opslaat of uitvoert met code die afwijkt van het standaardscript (`ScriptRunner.save` in `gui/scripts.py`). Die kopie ging vroeger nooit mee met een update van `standaard_scripts/`. Nu bewaart de app bij het maken van de kopie een stempel in `scripts/.standaard_stempel.json` (hash van de standaardversie waar de kopie van afstamt, en van de kopie). Bij het starten van de app en bij het openen van het Scripts-tabblad vergelijkt de app elke kopie:

- Kopie nog gelijk aan de oude standaardversie en de standaard is nieuwer: de kopie wordt automatisch vervangen door de standaard, met een regel in het logboek.
- Jij hebt de kopie aangepast: ze blijft staan. Het tabblad toont bij dat script "Nieuwe standaardversie beschikbaar", met knoppen "Verschillen zien" en "Vervangen" (je oude kopie blijft bewaard als `<naam>.oud`).
- Kopie zonder stempel (van vóór deze versie): telt als aangepast en toont dezelfde melding, zodat je bestaande kopieën niet worden aangeraakt. Wil je de nieuwe standaard, klik dan op Vervangen.
- Bij elk start staat in het scriptlogboek en het paneellogboek de versie en bron, bijvoorbeeld "Script 18 (18_vliegen_op_gebaren.py), standaardversie 3fa9… (standaard)" of "(eigen kopie: aangepast door jou), NIEUWE STANDAARDVERSIE … beschikbaar".

Draait script 18 nog oude code (geen "Gezien:" regels)? Open het Scripts-tabblad en klik bij 18 op Vervangen.
