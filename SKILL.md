---
name: toledo-cursus-sync
description: Download al het cursusmateriaal van Toledo (KU Leuven/Odisee, Blackboard Ultra) naar een lokale map per fase en vak, voeg het samen met bestaande mappen zonder dubbels, en bouw een gelaagde index (INDEX.md → README per vak → tekst per document) zodat een LLM-agent het materiaal later snel terugvindt. Gebruik bij "download mijn Toledo-cursussen", "zet al mijn cursusmateriaal op mijn schijf", "maak een index van mijn cursusmap" of om zo'n index bij te werken.
---

# Toledo-cursus-sync

Haalt cursusmateriaal uit Toledo naar een map op de pc van de student en maakt die map
doorzoekbaar voor agents, zonder dat een agent alle bestanden moet openen.

Resultaat in de cursusmap (`<ROOT>`):

```
<ROOT>/INDEX.md                     niveau 0: alle vakken per fase + 1 regel inhoud
<ROOT>/<n>e Fase/<Vak>/README.md    niveau 1: samenvatting, hoofdstukken, per bestand titel + kopjes
<ROOT>/_llm/tekst/<pad>.md          niveau 2: volledige tekst per document (## Pagina N / ## Slide N)
<ROOT>/_llm/index.json              machineleesbaar, incrementeel
<ROOT>/_llm/vakken.json             map -> vakcode + bron
<ROOT>/_llm/negeer.txt              mappen die de indexeerder overslaat
<ROOT>/_llm/tools/build_index.py    de indexeerder (blijft bij de data voor latere sessies)
```

## Vereisten

- Claude met **Claude in Chrome** (het zijpaneel), ingelogd op Toledo.
- De Claude desktop-app op de pc, met de cursusmap gekoppeld aan de chat (of vraag die via
  `device_request_folder_access`). Later ook de Downloads-map.
- Scripts in deze skill: `scripts/toledo_crawl.js`, `scripts/extract_zips.py`, `scripts/build_index.py`.

## Werkwijze

Maak een takenlijst. Stel vragen alleen waar het antwoord echt iets verandert (zie stap 1 en 6).

### 1. Situatie opnemen
1. Vraag (of lees uit het bericht) het pad van de cursusmap. Koppel ze en bekijk de structuur met
   `device_list_dir` (niet-recursief: recursief op OneDrive is traag).
2. **Fase per vak**: laat de student het ISP openen (KU Loket → "Jouw individueel
   studieprogramma", `webwsp.aps.kuleuven.be`) en lees de pagina met `get_page_text`. Per vak staat
   daar de code (bv. `OBI66A`) en het fasenummer (1/2/3). Dat is de bron voor de mapindeling.
3. Mapnaam = `<n>e Fase/<volledige vaknaam>`. Bestaat er al een map voor hetzelfde vak (ook onder een
   afkorting, bv. `ADF` = Application Development Fundamentals), gebruik dan **die** map.

### 2. Toledo inventariseren (in het Toledo-tabblad)
1. Navigeer het tabblad naar `https://ultra.edu.kuleuven.cloud/ultra/course`.
2. Voer de volledige inhoud van `scripts/toledo_crawl.js` uit met de JavaScript-tool. Daarna, elk als
   aparte call en telkens `TC.progress()`/`TC.status` pollen (de JS-tool wacht **niet** op promises):
   - `TC.listCourses()` → `TC.summary()` toont code | jaar | naam.
   - `TC.select('OBI85a|OWL50a|Turnitin|Test ')` sluit niet-cursussen uit: stage-/mobiliteitsruimtes,
     Turnitin, testcursussen. Vraag de student wat weg mag als het niet evident is.
   - `TC.crawl()` → wacht tot `CRAWLDONE`, dan `TC.report()`.
3. Lees het rapport: `AFGESLOTEN(403)` = vak van vorig jaar of zonder toegang (kan niet gedownload worden,
   meld dat); `GEEN BESTANDEN` = alles loopt via quizzen/LTI/NetAcad.

### 3. Downloaden
1. `TC.setMap({OBI66a:['3e Fase','Machine learning'], ...})` met de korte code (zoals in `TC.summary()`).
   Antwoord `ok` = alles gemapt.
2. `TC.downloadAll()`; poll tot `ALLDONE`. Per vak komt er één `TOLEDO__<code>.zip` (zonder compressie,
   paden al in de vorm `<Fase>/<Vak>/<Toledo-map>/<bestand>`) in Downloads. Chrome kan één keer vragen
   om meerdere downloads toe te staan: de student klikt op Toestaan.
3. Losse fouten in `TC.log` (403/404) zijn meestal afbeeldingen in lespagina's of nog niet vrijgegeven
   items: vermelden, niet blijven proberen.

### 4. Uitpakken zonder dubbels
1. Vraag toegang tot de Downloads-map (`device_request_folder_access`).
2. Kopieer `scripts/extract_zips.py` naar de pc (zie "Scripts op de pc zetten") en voer uit:
   `python3 -I extract_zips.py "$HOME/mnt/Downloads" "$HOME/mnt/<cursusmap>"`.
   Bestaat in de vakmap al een bestand met dezelfde naam en grootte, dan wordt het overgeslagen.
   Er wordt nooit iets overschreven: bij dezelfde naam maar een andere grootte krijgt het nieuwe
   bestand het achtervoegsel " (Toledo)". Het script kan veilig opnieuw starten.

### 5. Samenvoegen
- Zoek bestaande mappen die over hetzelfde vak gaan: afkortingen (ADF, BWD, DWD), en **opvolgers**
  uit een oud curriculum (bv. Workfield 1 → Professional Development 1, Datacenter & Cloud → …
  Essentials). Vergelijk eerst de inhoud (`ls` van beide mappen).
- Een identiek vak voeg je samen in de bestaande map. Bij een opvolger: **vraag het de student**, en
  zet het oude vak als submap `"<oude naam> (oud curriculum)"` in de nieuwe map. Als de student vakken
  gescheiden wil houden, gebruik dan aparte submappen.
- Gebruik `mv` (een hernoeming in dezelfde koppeling is snel en verwijdert niets).

### 6. Opruimen (alleen met toestemming)
Lege mappen en de `TOLEDO__*.zip` in Downloads: vraag één keer `device_request_delete_permission` voor
precies die mappen, gebruik `rmdir` voor de lege mappen en verwijder alleen zips die in
`.toledo_extract_done.json` staan.

### 7. Index bouwen
1. Zet `scripts/build_index.py` op `<ROOT>/_llm/tools/` en maak `_llm/vakken.json` aan
   (`{"<Fase>/<Vak>": {"code": "OBI66A", "bron": "Toledo 2026-27"}}`).
2. Draai in herhaalde calls (elke device_bash-call mag hoogstens ~3 min duren):
   `cd "$HOME/mnt/<cursusmap>" && timeout -s KILL 160 python3 -I _llm/tools/build_index.py . --budget 100`
   tot de uitvoer `KLAAR` meldt. Het script onthoudt welke vakken in de ronde al klaar zijn en schrijft
   de index atomair weg, dus een onderbroken run is niet erg.
3. Zet geïnstalleerde software in de cursusmap (IDE's, runtimes, SDK's) in `_llm/negeer.txt`.
   Eclipse-/Talend-installaties en `bin/obj/node_modules` worden al automatisch herkend.
4. **OneDrive "alleen online"**: geeft het script veel fouten met "niet leesbaar", dan staan die
   bestanden niet lokaal. Vraag de student om met de rechtermuisknop op de cursusmap te klikken en
   **"Altijd behouden op dit apparaat"** te kiezen, en draai daarna opnieuw (foutieve bestanden worden
   automatisch opnieuw geprobeerd).

### 8. Samenvattingen per vak (niveau 1 → niveau 0)
Per vak schrijft de agent in `README.md` tussen `<!-- samenvatting:start -->` en
`<!-- samenvatting:end -->` 3 tot 6 zinnen. De eerste zin is een omschrijving van het vak in één regel;
die verschijnt in INDEX.md. Daarna volgen de hoofdthema's in volgorde, wat voor materiaal er is
(slides, oefeningen, eigen projecten, examens) en waar je moet beginnen.
- Werk op basis van de inhoudstafel en de titels/kopjes in de README. Open alleen bij twijfel 1 of 2
  tekstbestanden, en daarvan alleen de eerste pagina's (`head -60`).
- Pas de README aan met een python-replace tussen de markers (niet de hele README overtypen).
- Draai daarna `build_index.py` nog één keer, zodat INDEX.md de omschrijvingen overneemt. Samenvattingen
  blijven bewaard bij elke herbouw.

### 9. Afronden
Meld kort: aantal nieuwe bestanden per fase, wat afgesloten of onbereikbaar was, wat samengevoegd is,
en dat `INDEX.md` het startpunt is voor latere sessies.

## Scripts op de pc zetten
Schrijf het script naar `/mnt/user-data/outputs/` in de cloud-werkruimte en zet het met
`device_commit_files` op de juiste plaats in de gekoppelde map, bv.
`<ROOT>\_llm\tools\build_index.py`. Een script uit de Downloads-map nooit vanuit die map uitvoeren.

## De index later gebruiken (andere sessies)
1. Lees `INDEX.md`. Kies het vak.
2. Lees `<Fase>/<Vak>/README.md`. Kies het hoofdstuk en het bestand aan de hand van titels en kopjes.
3. Zoek in `_llm/tekst/…md` met `grep -n "<term>"` en lees alleen die pagina of slide.
4. Zoek je over vakken heen? Doe dan een `grep -rln "<term>" _llm/tekst` en ga daarna terug naar stap 2.

## Valkuilen (uit de praktijk)
- `document.baseURI` in Toledo Ultra is een CloudFront-adres: gebruik **absolute** API-URL's, anders
  krijg je S3-404's ("NoSuchKey").
- De Claude in Chrome JS-tool geeft promises niet terug: start async werk en bewaar de status in `window`.
- Cursussen van vorige academiejaren geven 403: ze zijn afgesloten. Download elk jaar vóór de sluiting.
- Toledo-paginatitels `ultraDocumentBody` worden weggefilterd uit de paden.
- Een recursieve `find`/`du` over een OneDrive-map op Windows is erg traag. Gebruik `device_list_dir`
  per map of het budget-mechanisme van `build_index.py`.
- Verwijderen in een gekoppelde map vraagt aparte toestemming. Vraag die maar één keer en gebruik
  daarna nog steeds de minst destructieve optie.
