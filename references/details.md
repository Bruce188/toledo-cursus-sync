# Details en valkuilen (enkel lezen bij nood)

Geldt voor heel de Associatie KU Leuven: Toledo, KU Loket/ISP en de inschrijfpagina worden gedeeld. Cursus-ID's hebben de vorm `ULTRA-<B|C>-<INSTELLING>-<code>-<jaar>` (bv. ODISEE, UCLL); de scripts herkennen elke instelling.

## Toledo / Blackboard Ultra
- `document.baseURI` wijst naar CloudFront: gebruik altijd **absolute** API-URL's (`https://ultra.edu.kuleuven.cloud/learn/api/public/v1/...`). Doe je dat niet, dan krijg je een S3-404 "NoSuchKey".
- De JS-tool van Claude in Chrome wacht niet op promises. Start async werk, zet de status in `window.TC.status` en poll die.
- API: `users/me` → `users/{id}/courses?expand=course` → `courses/{id}/contents` (+ `/children`, `/attachments/{aid}/download`). Ingebedde bestanden staan in de body als `data-bbfile` en `bbcswebdav`-links. Voor bestanden zonder naam haal je de bestandsnaam uit `response-content-disposition` in de redirect-URL.
- 403 op `/contents` betekent een afgesloten jaar of geen toegang. 403/404 op een los bestand is meestal een afbeelding in een lespagina of een item dat nog niet is vrijgegeven.
- Niet-cursussen die je best uitsluit: stage- en mobiliteitsruimtes (Traineeship Outside Europe, Study Mobility, Academische mobiliteit, Buiten Europa), Turnitin en testcursussen.

## ISP
- URL: `webwsp.aps.kuleuven.be` (via KU Loket). `get_page_text` geeft per vak: code, naam, fasecijfer en een semestersymbool (◖ semester 1, ◗ semester 2, ⬤ jaarvak).
- Of een vak geselecteerd is, zie je niet in de tekst: gebruik `read_page` met `filter: interactive` en kijk naar de aangevinkte checkboxes, of gebruik het overzicht "Feitelijk opgenomen".
- Vakken onder "niet meer aangeboden" en "overgangsmaatregelen" komen uit het oude curriculum. Gebruik ze om opvolgers te herkennen.

## Op de pc (device_bash)
- Een recursieve `find`/`du` over OneDrive op Windows is erg traag. Elke call duurt hoogstens ~3 min, dus werk met budgetten.
- Bestanden die in OneDrive "alleen online" staan, geven `Errno 22` bij het openen. Dan moet de student de map op "Altijd behouden op dit apparaat" zetten. `device_stage_files` haalt een los bestand wel binnen.
- Scripts op de pc zetten: schrijf ze naar `/mnt/user-data/outputs/` en zet ze met `device_commit_files` op hun plaats. Voer nooit een script uit vanuit de Downloads-map.
- Verwijderen vraagt `device_request_delete_permission` (één keer, met precies de nodige mappen).

## build_index.py
- Werkt incrementeel (grootte en mtime), slaat de index atomair op en onthoudt welke vakken in de huidige ronde klaar zijn.
- Slaat automatisch over: bin/obj/node_modules/.git, binaire bestanden, geïnstalleerde software (Eclipse/Talend) en mappen met meer dan 400 bestanden. Extra mappen zet je in `_llm/negeer.txt`.
- Extraheert pdf (pdftotext), pptx, docx, xlsx, ipynb en zip (inhoudslijst), en via libreoffice ook ppt/doc/xls. Code wordt alleen geteld.
- `vakken.json`: `{"<Fase>/<Vak>": {"code": "OBI66A", "bron": "Toledo 2026-27"}}`.
- Samenvattingen tussen de markers blijven bewaard bij elke herbouw. Om alleen INDEX.md te verversen:
  `python3 -c "import sys,json;sys.path.insert(0,'_llm/tools');import build_index as b;b.write_index('.',json.load(open('_llm/index.json'))['bestanden'],json.load(open('_llm/vakken.json')))"`

## In- en uitschrijven (b/c)
- Snelste weg: pagina "Schrijf in als student" (`icts-p-toledo-bizz-ui.cloud.icts.kuleuven.be/learningUnits/enroll?query=<code>`). Per jaargang zie je een rij met Inschrijven, Uitschrijven of Gesloten. De formulieren (`_csrf`, `lu_id`, `method=enroll|delete`, `enrollmentId`) post je naar dezelfde URL. `toledo_enroll.js` doet dit en controleert achteraf of het gelukt is.
- Codes die Toledo niet kent (bv. HBI06C/HBI07C): zoek op naam. Het vak heeft dan vaak een nieuwe code (HBI28c/HBI65b).
- Gesloten: zelf inschrijven kan niet; de docent of de Toledo-beheerder moet je toevoegen.
- Toledo-portal, tegel → ⋯ ("Informatie en instellingen"): het tabblad Informatie toont "Reden van inschrijving" (Automatische/Manuele inschrijving) en de status (Beschikbaar/Onbeschikbaar). Het tabblad Instellingen → Beheer → "Schrijf uit" werkt alleen bij een manuele inschrijving.
- In de API (`users/{id}/courses`) zie je geen reden. Gebruik het veld `created` (de datum van de inschrijving), of vergelijk met de lijst van vóór de manuele inschrijvingen.
- Status "Onbeschikbaar" (vaak semester 2) geeft 403. Dat vak kan pas gedownload worden als de docent het opent.

## Zoeken (FTS5)
- `build_index.py` bouwt `_llm/zoek.db`: SQLite FTS5 met één rij per pagina/slide/notebook-cel, plus Toledo-pagina's (.md/.txt) en de samenvatting van elk vak. De database wordt lokaal gebouwd en atomair teruggezet, omdat SQLite niet betrouwbaar werkt op een OneDrive-map. Een update is incrementeel.
- `zoek.py "q" [--vak] [--fase] [-n]` rangschikt met BM25 (kop van de sectie ×4, vak ×2). Syntax: `"frase"`, `OR`, `NEAR(a b, 5)`, `prefix*`.
- Toledo-tekstpagina's (x-bb-document) bewaart de crawler als `<map>/<titel>.md`. Met `TC.downloadAll({pagesOnly:true})` haal je alleen die pagina's op.
- Getest op 11/12/2026: inschrijven in een oude jaargang (bv. OBI64a-2526) geeft "Succes", maar er verandert niets. De cursus zelf geeft 403 en de bestaande inschrijving blijft dezelfde. Oude inhoud krijg je dus alleen via de huidige jaargang.
- De CDN-lader gebruikt een vaste commit (`@<hash>`). `@main` wordt door jsDelivr tot 12 uur gecachet, waardoor je een oude versie kunt krijgen. Na een wijziging aan de scripts: de nieuwe commit-hash in SKILL.md zetten.
