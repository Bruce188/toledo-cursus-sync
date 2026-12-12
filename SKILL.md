---
name: toledo-cursus-sync
description: Toledo-cursusmateriaal (Associatie KU Leuven: KU Leuven, Odisee, UCLL, Thomas More, VIVES, LUCA) downloaden per fase/vak volgens ISP, ontdubbelen, en een gelaagde LLM-index bouwen of bijwerken.
---
Nodig: een browser-tool die JS uitvoert in je **eigen, ingelogde Chrome** (nooit zelf inloggen/2FA) + toegang tot de cursusmap en Downloads.
- Claude: Claude in Chrome + desktop-app (device_*-tools). Codex/OpenCode: Chrome DevTools MCP `--autoConnect` of Playwright MCP `--extension`. Antigravity: `/browser`. Details: references/agents.md.
- "Voer JS uit" = javascript-tool / `evaluate_script` / `browser_evaluate` (wikkel in `async () => {…}`; daar mag je `await`en i.p.v. pollen). Bestanden/scripts: lokale shell.
Bij problemen: references/details.md.

1. Map koppelen; 2 niveaus listen.
2. Vraag 1× (keuzevraag), en leg het verschil uit:
   a) **Huidige open inschrijvingen** (wat BlackboardSync ook kan; enkel ISP-fase + index als meerwaarde)
   b) **Alles uit je ISP-historiek** (vakken van vorige jaren): oude jaargangen zijn afgesloten (403, ook na herinschrijving), dus inschrijven in de huidige jaargang van hetzelfde vak
   c) **Alles nuttig uit het programma** (ISP-catalogus, incl. keuzetrajecten), zonder stage/mobiliteit/Turnitin
   Lees het ISP (KU Loket) voor code+fase. Bij b/c: tab → icts-p-toledo-bizz-ui.cloud.icts.kuleuven.be/learningUnits/enroll?query=X, laad `scripts/toledo_enroll.min.js` (zelfde CDN-regel), `TE.survey([codes])` → `TE.summary('2627')` → `TE.enroll([codes],'2627')`. Bewaar `TE.dump()` in `<map>/_llm/inschrijvingen.json`.
3. Tab → ultra.edu.kuleuven.cloud/ultra/course. Laad crawler:
   `s=document.createElement('script');s.src='https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@5a83def/scripts/toledo_crawl.min.js';document.head.append(s)`
   (faalt → plak scripts/toledo_crawl.min.js). Wachten: `await TC.wait('<doel>')` / `await TE.wait('KLAAR')` (max 40 s; begint het resultaat met 'NOG BEZIG', roep opnieuw aan). Lees `status` niet zelf:
   `TC.listCourses()`+`wait('courses')` → `TC.selectCodes([codes])` → `TC.crawl()`+`wait('CRAWLDONE')` → `TC.report()` (403 = afgesloten).
4. `TC.setMap({CODE:['<n>e Fase','Vak']})`; bestaande map van zelfde vak hergebruiken. `TC.downloadAll()`+`wait('ALLDONE')`.
5. Downloads koppelen; `python3 -I extract_zips.py <Downloads> <map>`.
6. Zelfde vak/opvolger: vraag, dan `mv` (oud → submap "(oud curriculum)").
7. Opruimen (verwijderen) enkel na toestemming van de student. Bij b/c, na bevestiging: `TE.unenroll(<toegevoegd uit inschrijvingen.json>)`, nooit andere. "Onbeschikbaar"/403 (vaak semester 2): ingeschreven laten en later opnieuw draaien (scheduled task).
8. build_index.py + zoek.py + extract_zips.py → <map>/_llm/tools, vakken.json → _llm; `python3 -I _llm/tools/build_index.py .` tot KLAAR (bouwt ook `_llm/zoek.db`; met tijdslimiet per call: `--budget 100` en herhalen).
9. Per vak 3-5 zinnen tussen `<!-- samenvatting:start/end -->` (1e zin → INDEX.md), uit README-kopjes; in 1 batch; daarna write_index.
10. Rapport: nieuw per fase, afgesloten, samengevoegd.

Gebruik: `python3 _llm/tools/zoek.py "term" [--vak X]` (FTS5) of INDEX.md → vak/README.md → enkel die pagina/slide lezen.
