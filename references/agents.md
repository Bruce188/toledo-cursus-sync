# De skill in andere agents gebruiken

Alles wat in Toledo gebeurt, is gewone pagina-JavaScript (`toledo_crawl.min.js`, `toledo_enroll.min.js`) in een tabblad waarin de student **zelf** ingelogd is (KU Leuven-SSO met 2FA). De agent logt nooit in en typt nooit een wachtwoord of code. Hij koppelt zich aan de Chrome die al draait.

| Agent | Browser-koppeling | JS uitvoeren | Eenmalige setup |
|---|---|---|---|
| Claude (app/desktop) | Claude in Chrome (zijpaneel) | javascript-tool | extensie installeren |
| Codex CLI, OpenCode, Cursor, Gemini CLI … | Chrome DevTools MCP met `--autoConnect` (Chrome 144+) | `evaluate_script` | in Chrome `chrome://inspect#remote-debugging` aanzetten; MCP-config: `npx chrome-devtools-mcp@latest --autoConnect`; Chrome vraagt bij elke sessie om toestemming |
| idem (alternatief) | Playwright MCP met `--extension` | `browser_evaluate` | extensie "Playwright MCP Bridge" in het ingelogde Chrome-profiel; MCP-config: `npx @playwright/mcp@latest --extension` |
| Antigravity (agy) | `/browser`-subagent (gebruikt zelf Chrome DevTools MCP) | "evaluate JavaScript" | remote debugging toestaan; draait de subagent in een apart profiel, log daar dan één keer zelf in bij Toledo |

Laden in de pagina (overal hetzelfde):
```js
async () => { await new Promise(r => { const s = document.createElement('script');
  s.src = 'https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@main/scripts/toledo_crawl.min.js';
  s.onload = r; document.head.append(s); }); return typeof TC; }
```
Daarna bijvoorbeeld `async () => { TC.listCourses(); while(!TC.status.startsWith('courses')) await new Promise(r=>setTimeout(r,500)); return TC.summary(); }`.

Bestanden: de zips komen in de gewone Downloads-map van die Chrome. `extract_zips.py`, `build_index.py` en `zoek.py` draai je met de lokale shell van de agent (Python 3.9+, `pip install python-pptx python-docx openpyxl`, plus `pdftotext` uit poppler; op Windows bv. `winget install oschwartz10612.Poppler`).

Getest (`tests/test_portability.py`): beide scripts geladen en uitgevoerd via CDP/`evaluate` in Chrome, tegen een nagebootste Toledo (een UCLL-cursus): crawl, zip-download, tekstpagina's, inschrijven en uitschrijven werken allemaal.
