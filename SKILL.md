---
name: toledo-cursus-sync
description: Toledo-cursusmateriaal (KU Leuven/Odisee) downloaden per fase/vak volgens ISP, ontdubbelen, en een gelaagde LLM-index bouwen of bijwerken.
---
Nodig: Claude in Chrome (Toledo ingelogd) + desktop-app met cursusmap. Bij problemen: references/details.md.

1. Map koppelen; 2 niveaus listen.
2. Vraag 1× (AskUserQuestion), en leg het verschil uit:
   a) **Huidige open inschrijvingen** (wat BlackboardSync ook kan; enkel ISP-fase + index als meerwaarde)
   b) **Alles uit je ISP-historiek** (vakken van vorige jaren): oude Toledo-jaargangen zijn afgesloten (403), dus manueel inschrijven in de huidige jaargang
   c) **Alles nuttig uit het programma** (ISP-catalogus, incl. keuzetrajecten), zonder stage/mobiliteit/Turnitin
   Lees het ISP (KU Loket) voor code+fase. Bij b/c: noteer eerst de bestaande inschrijvingen (`TC.listCourses()`), laat de student zich inschrijven via Toledo-portal → Zoek → cursus (beleid "Voor studenten: Open"), en ga dan verder.
3. Tab → ultra.edu.kuleuven.cloud/ultra/course. Laad crawler:
   `s=document.createElement('script');s.src='https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@main/scripts/toledo_crawl.min.js';document.head.append(s)`
   (faalt → plak scripts/toledo_crawl.min.js). Elke call apart, poll `TC.progress()`:
   `TC.listCourses()` → `TC.selectCodes([codes])` → `TC.crawl()` → `TC.report()` (403 = afgesloten).
4. `TC.setMap({CODE:['<n>e Fase','Vak']})`; bestaande map van zelfde vak hergebruiken. `TC.downloadAll()` tot ALLDONE.
5. Downloads koppelen; `python3 -I extract_zips.py <Downloads> <map>`.
6. Zelfde vak/opvolger: vraag, dan `mv` (oud → submap "(oud curriculum)").
7. Opruimen enkel na delete-toestemming. Bij b/c: manuele inschrijvingen (Reden: "Manuele inschrijving") weer uitschrijven via tegel → ⋯ → Instellingen → "Schrijf uit", **na bevestiging**. Automatische kunnen niet. Semester-2-vakken zijn "Onbeschikbaar" tot de docent ze opent: stel voor om die ingeschreven te laten en in februari opnieuw te draaien (scheduled task).
8. build_index.py + zoek.py + extract_zips.py → <map>/_llm/tools, vakken.json → _llm; herhaal `timeout -s KILL 160 python3 -I _llm/tools/build_index.py . --budget 100` tot KLAAR.
9. Per vak 3-5 zinnen tussen `<!-- samenvatting:start/end -->` (1e zin → INDEX.md), uit README-kopjes; in 1 batch; daarna write_index.
10. Rapport: nieuw per fase, afgesloten, samengevoegd.

Gebruik: `python3 _llm/tools/zoek.py "term" [--vak X]` (FTS5) of INDEX.md → vak/README.md → enkel die pagina/slide lezen.
