# toledo-cursus-sync

[![CI/CD](https://github.com/Bruce188/toledo-cursus-sync/actions/workflows/ci.yml/badge.svg)](https://github.com/Bruce188/toledo-cursus-sync/actions/workflows/ci.yml)

Een agent-skill (Claude, OpenCode, Codex, Antigravity) voor studenten van de **Associatie KU Leuven**: iedereen die Toledo gebruikt (KU Leuven, Odisee, UCLL, Thomas More, VIVES, LUCA). De skill doet drie dingen:

1. **Downloaden**: al het cursusmateriaal uit Toledo (Blackboard Ultra), één zip per vak.
2. **Ordenen**: alles uitpakken in `<n>e Fase/<Vak>/` volgens je ISP, samengevoegd met wat je al
   had. Bestanden die er al zijn worden overgeslagen, en er wordt niets overschreven.
3. **Indexeren** (plus de Toledo-tekstpagina's als .md en een FTS5-zoekindex): een gelaagde index maken, zodat een LLM-agent in latere sessies snel vindt wat hij
   zoekt zonder je hele map te lezen:
   - `INDEX.md`: alle vakken met een omschrijving van één regel
   - `<Fase>/<Vak>/README.md`: samenvatting, hoofdstukken en per bestand de titel en kopjes
   - `_llm/tekst/…md`: de volledige tekst per document, met markers per pagina en per slide

## Wat je nodig hebt
- Een agent die SKILL.md leest: **Claude**, **Codex**, **OpenCode**, **Antigravity**, Cursor, Gemini CLI …
- Een koppeling met je **eigen, ingelogde Chrome**: Claude in Chrome, Chrome DevTools MCP (`--autoConnect`) of Playwright MCP (`--extension`). De agent logt nooit zelf in; 2FA doe je zoals altijd zelf in Chrome. Zie `references/agents.md`.
- Python 3.9+ voor uitpakken, indexeren en zoeken.

## Installeren
- Claude: voeg `toledo-cursus-sync.skill` toe als skill (als je organisatie dat toelaat).
- Andere agents: `npx skills add Bruce188/toledo-cursus-sync` (kies je agent met `-a`), of kopieer deze map naar de skills-map van je agent (Codex/OpenCode: `.agents/skills/`, Antigravity: `~/.gemini/antigravity/skills/`).

## Gebruik
Open Toledo in Chrome, open het Claude-zijpaneel en vraag bijvoorbeeld:

> Download al mijn Toledo-cursusmateriaal naar `C:\Users\<jij>\OneDrive\Documenten\SCHOOL` en maak er een index van.

Claude leest eerst je ISP en vraagt of je **alle vakken uit je ISP** wilt downloaden of **alleen de
vakken die je opgenomen hebt**. Daarna vraagt het alleen nog of vakken uit een oud curriculum
samengevoegd moeten worden.

## Zuinig met tokens
De skill zelf is ongeveer 1,5 KB. De crawler wordt in Toledo via jsDelivr geladen met een script-tag van
één regel, in plaats van de code in de chat te plakken. Python-scripts worden alleen uitgevoerd, niet
gelezen. Details en valkuilen staan apart in `references/details.md` en worden alleen geladen als er
iets misloopt.

## Goed om te weten
- Vakken van vorige academiejaren worden afgesloten (403). Download dus voor het einde van het jaar.
- Gebruik je OneDrive, zet je cursusmap dan op **"Altijd behouden op dit apparaat"**. Anders staan de
  bestanden niet echt op je schijf en kan de index ze niet lezen.
- Quizzen, LTI-tools (bijvoorbeeld video-platforms en NetAcad) en externe links zijn geen bestanden en
  worden niet gedownload.

## Verwante projecten
Algemene Blackboard-downloaders bestaan al, bijvoorbeeld [BlackboardSync](https://github.com/sanjacob/BlackboardSync)
(periodieke download) en [blackboard-mcp](https://github.com/Mattlo0546/blackboard-mcp) (MCP-server voor Ultra).
Deze skill is specifiek voor Toledo (Associatie KU Leuven): hij gebruikt de fases uit je ISP, voegt samen met de mappen die je
al hebt en bouwt een index voor LLM-agents.

## Bestanden
- `SKILL.md`: de werkwijze voor Claude
- `scripts/toledo_crawl.js` / `.min.js`: Toledo-crawler en zip-downloader (draait in het Toledo-tabblad; `.min.js` wordt geladen)
- `references/details.md`: valkuilen en exacte commando's
- `references/agents.md`: setup per agent (Claude, Codex, OpenCode, Antigravity)
- `tests/test_index.py`: indexeerder + FTS5-zoekindex (ook op Windows in CI)
- `tests/check_pin.py`: controleert of de .min.js bij de bron horen en of de gepinde CDN-commit dezelfde code bevat
- `.github/workflows/ci.yml`: CI (tests op Ubuntu + Windows) en CD (bouwt `toledo-cursus-sync.skill`; bij een tag `v*` een GitHub Release)
- `tests/test_portability.py`: test van de scripts onder CDP (zoals de browser-MCP's), tegen een nagebootste Toledo
- `scripts/extract_zips.py`: uitpakken zonder dubbels
- `scripts/build_index.py`: de gelaagde index + FTS5-zoekindex `_llm/zoek.db` (incrementeel, verdraagt een onderbroken run)
- `scripts/zoek.py`: snel zoeken (BM25) → bestand + pagina/slide + fragment
