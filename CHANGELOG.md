0.1 - Startpunt: kopie van het originele project, ongewijzigd behalve versienummer.
Build 0.1: gelukt (geen compilatiestap in dit Python-project; syntaxiscontrole van alle code zonder fouten). Opdracht: python -m compileall -q -x "external|vendor" .
0.2 - UI volgens de Saxion-stijlgids: nieuw lichtthema (Saxion) met alle stijl in web/theme.css; donker thema ongewijzigd.
Build 0.2: gelukt (python -m compileall zonder fouten; node --check op de gewijzigde JS-bestanden zonder fouten). Opdracht: python -m compileall -q -x "external|vendor" .
0.3 - Licht thema heeft dezelfde layout en vormgeving als donker; alleen de kleuren volgen de Saxion-stijlgids.
Build 0.3: gelukt (python -m compileall zonder fouten; node --check op de gewijzigde JS-bestanden zonder fouten). Opdracht: python -m compileall -q -x "external|vendor" .
0.3.1 - README bijgewerkt (naam, versie, starten, thema's, bronvermelding).
0.4 - Installatie en update wijzen naar CrazyflyClaude; naam "Crazyfly Coding" (map ~/CrazyflyCoding, service crazyfly-coding); nieuwe_laptop.sh stapt veilig over van de oude installatie (back-up, bevestiging, --droogloop, --ja).
0.5.0 - Interactieve lessen in een zijpaneel (knop "Les" in de bovenbalk): automatische stappen vanuit echte gebeurtenissen, checklist met handmatige controle, voortgang lokaal opgeslagen (data/lessen_voortgang.json) en weg bij de Admin-reset.

0.5.1 - Lessen staan in de repo en komen mee met bijwerken.
0.5.2 - Oude lessenfunctie uit het tabblad Scripts gehaald (knop Lessen, lessenlijst, lesweergave, Terug/Verder); lessen staan nu alleen in het Les-paneel. Commando's blijft in Expert.
0.5.3 - Buzz (figuur, spraakbel en chat) schuift links van het Les-paneel als dat open is; gedeelde breedte --les-w.
0.6.0 - Buzz: mag over het Les-paneel heen (rustplek blijft links ervan), dock in de bovenbalk, lang indrukken (of Alt+B, of het dock-knopje) stuurt hem naar zijn dock; in het dock zegt hij niets uit zichzelf, de chat blijft werken; dock-toestand wordt onthouden.
0.6.1 - Dock van Buzz is een klein huisje met luik: Buzz vliegt ernaartoe, het luik gaat open en alleen zijn oogjes en propeller steken boven de rand uit; zonder animatie bij prefers-reduced-motion.
0.6.2 - Buzz-huisje: geen tweede Buzz meer in het huisje (leeg met dicht luik als hij weg is); Buzz vliegt kleiner wordend naar het huisje en groter terug; checklist in het Les-paneel is gewone tekst met één knop "Ik heb alles gecontroleerd".
0.6.3 - Lessen krijgen afbeeldingen uit de eigen app (tools/lesplaatjes.json, tools/maak_lesplaatjes.py); plaatsaanduidingen uit de bron worden weggefilterd en gecontroleerd.
0.6.3 (aanvulling) - Lesplaatjes: simulatie-onderdelen (accuwaarden, deckmelding, decklijst, storingskeuze, zoekresultaat van de nepdrone) worden uit de uitsnede weggelaten (veld "verberg" in tools/lesplaatjes.json).
0.7.0 - Hulphints in het Les-paneel: duurt een stap te lang (30/90/180 s, ?hintsnel=1 voor test), dan vliegt Buzz naar een plek die kan helpen; zonder Buzz toont het paneel de tip met een rand om het doel; in het dock geen hint; veiligheid/checklist alleen een herinnering. buzz_hints in les.json, doelen en standaardhints in gui/lesson_events.py, controle in check_lessen.py.
0.7.1 - Hints uit de bronstappen vervallen; eigen hints per stap in tools/eigen_hints.json (vóór de standaardhints); check_lessen faalt op "Studio" in een hinttekst en op een onbekende stap in eigen_hints.json.
0.8.0 - Geluidjes (Web Audio, web/sfx.js) en visuele feedback in het Les-paneel en bij Buzz: stap klaar, automatisch door, checklist, verbinding, hint, Buzz vliegt en dockt, les klaar; luidspreker-knop in de kop (standaard aan, laag volume, bewaard); vinkje groeit en de les licht kort op; niet bij reduced motion.

## 0.8.2
0.8.2 - Waarschuwing voor een lege accu: een band onder de bovenbalk bij minder dan 5% (bijna leeg) en bij 1% of lager (leeg, met laadstation), per drone, sluitbaar, terug bij verslechtering, verdwijnt boven 7%; geen geluid en geen actie op de drone; simulatie-optie "Accu 4%".
0.9.2 - Foutherstel: losse --- als lijn in het Les-paneel (#011), test_browser.py en maak_handleiding_plaatjes.py voor het Les-paneel (#012), tekst "De lessen staan in lessen/" weg (#013), versienummer komt alleen uit VERSION (version.py), beschadigde voortgang geeft geen crash, ongeldige accumeting wordt genegeerd, ongeldige eerdere stap trekt het Les-paneel terug. Zie BUGS-RAPPORT.md.
0.9.3 - Rondleiding (tour.json, gui/tour.py, web/tour.js, web/tourguard.js, tools/check_tour.py): donkere wazige laag met uitsparing, Buzz vliegt mee of een tekstballon, kijk- en klik-stappen, start-kaart, knop in Instellingen, keuze in data/rondleiding.json; tijdens de rondleiding gaat geen dronecommando van toetsenbord of controller naar de drone (alleen Spatie en Escape).
0.9.4 - Optionele controller-rondleiding met getekende controller (web/tour-pad.js): veiligheidsstap, controller zoeken, uitleg per knop en stick uit de bestaande indeling, oefenmodus waarin de drone niet reageert; de controller stuurt pas weer als alle sticks en knoppen los zijn (ook op de server, gui/gamepad.py).
0.9.5 - Volledige rondleiding in tour.json: bovenbalk, Panel, Scripts, Les-paneel, handleiding, Noodstop met spatie, accuband, Buzz, en een stap met uitleg per instellingsgroep en instelling (veiligheid, drones en controller: alleen met je docent); stappen met "open" en "optioneel" in de motor, doelen met " => .x".
0.9.6 - Slot van de rondleiding: Buzz vliegt een cirkel (negen punten) terwijl de laag met een meedraaiend masker wordt weggeveegd, anders een fade (stoppen, reduced motion, zonder Buzz); geluiden tour_stap, tour_zoem en tour_klaar in sfx.js; de laag verdwijnt altijd (noodtimer), ook bij dubbel klikken of een nieuwe start tijdens het slot.
