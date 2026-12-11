---
name: toledo-cursus-sync
description: Toledo-cursusmateriaal (KU Leuven/Odisee) downloaden per fase/vak volgens ISP, ontdubbelen, en een gelaagde LLM-index bouwen of bijwerken.
---
Nodig: Claude in Chrome (Toledo ingelogd) + desktop-app met cursusmap. Bij problemen: references/details.md.

1. Map koppelen; 2 niveaus listen.
2. ISP (KU Loket) lezen: code+fase per vak. Vraag 1×: alle ISP-vakken of enkel opgenomen.
3. Tab → ultra.edu.kuleuven.cloud/ultra/course. Laad crawler:
   `s=document.createElement('script');s.src='https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@main/scripts/toledo_crawl.min.js';document.head.append(s)`
   (faalt → plak scripts/toledo_crawl.min.js). Elke call apart, poll `TC.progress()`:
   `TC.listCourses()` → `TC.selectCodes([codes])` → `TC.crawl()` → `TC.report()` (403 = afgesloten).
4. `TC.setMap({CODE:['<n>e Fase','Vak']})`; bestaande map van zelfde vak hergebruiken. `TC.downloadAll()` tot ALLDONE.
5. Downloads koppelen; `python3 -I extract_zips.py <Downloads> <map>`.
6. Zelfde vak/opvolger: vraag, dan `mv` (oud → submap "(oud curriculum)").
7. Opruimen enkel na delete-toestemming.
8. build_index.py + vakken.json → <map>/_llm/tools; herhaal `timeout -s KILL 160 python3 -I _llm/tools/build_index.py . --budget 100` tot KLAAR.
9. Per vak 3-5 zinnen tussen `<!-- samenvatting:start/end -->` (1e zin → INDEX.md), uit README-kopjes; in 1 batch; daarna write_index.
10. Rapport: nieuw per fase, afgesloten, samengevoegd.

Gebruik: INDEX.md → vak/README.md → grep _llm/tekst → enkel die pagina.
