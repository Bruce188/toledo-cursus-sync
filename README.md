# toledo-cursus-sync

Een Claude-skill voor studenten van KU Leuven / Odisee. De skill doet drie dingen:

1. **Downloaden**: al het cursusmateriaal uit Toledo (Blackboard Ultra), één zip per vak.
2. **Ordenen**: alles uitpakken in `<n>e Fase/<Vak>/` volgens je ISP, samengevoegd met wat je al
   had. Bestanden die er al zijn worden overgeslagen, en er wordt niets overschreven.
3. **Indexeren**: een gelaagde index maken, zodat een LLM-agent in latere sessies snel vindt wat hij
   zoekt zonder je hele map te lezen:
   - `INDEX.md`: alle vakken met een omschrijving van één regel
   - `<Fase>/<Vak>/README.md`: samenvatting, hoofdstukken en per bestand de titel en kopjes
   - `_llm/tekst/…md`: de volledige tekst per document, met markers per pagina en per slide

## Wat je nodig hebt
- Claude (claude.ai of de desktop-app) met de **Claude in Chrome**-extensie
- De **Claude desktop-app** op je pc, met je cursusmap gekoppeld aan de chat
- Je bent ingelogd op Toledo

## Installeren
Voeg `toledo-cursus-sync.skill` toe als skill in Claude (als je organisatie dat toelaat), of kopieer
deze map naar je skills.

## Gebruik
Open Toledo in Chrome, open het Claude-zijpaneel en vraag bijvoorbeeld:

> Download al mijn Toledo-cursusmateriaal naar `C:\Users\<jij>\OneDrive\Documenten\SCHOOL` en maak er een index van.

Claude stelt dan alleen de vragen die nodig zijn: welke ruimtes geen cursus zijn, en of vakken uit
een oud curriculum samengevoegd moeten worden.

## Goed om te weten
- Vakken van vorige academiejaren worden afgesloten (403). Download dus voor het einde van het jaar.
- Gebruik je OneDrive, zet je cursusmap dan op **"Altijd behouden op dit apparaat"**. Anders staan de
  bestanden niet echt op je schijf en kan de index ze niet lezen.
- Quizzen, LTI-tools (bijvoorbeeld video-platforms en NetAcad) en externe links zijn geen bestanden en
  worden niet gedownload.

## Bestanden
- `SKILL.md`: de werkwijze voor Claude
- `scripts/toledo_crawl.js`: Toledo-crawler en zip-downloader (draait in het Toledo-tabblad)
- `scripts/extract_zips.py`: uitpakken zonder dubbels
- `scripts/build_index.py`: de gelaagde index (incrementeel, verdraagt een onderbroken run)
