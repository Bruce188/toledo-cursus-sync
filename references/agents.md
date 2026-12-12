# Per agent instellen

De skill heeft twee dingen nodig: JavaScript uitvoeren in een Chrome-tabblad waar je **al ingelogd** bent bij Toledo (2FA blijft dus bij jou), en een shell voor de Python-scripts. Installatiemap van de skill: `npx skills add Bruce188/toledo-cursus-sync` (kiest zelf de juiste map per agent).

## Claude (claude.ai / desktop, Claude in Chrome)
Werkt zonder extra configuratie. Bestanden op je pc via de gekoppelde map (device-tools); geplande taken via scheduled tasks.

## Codex CLI / OpenCode / andere agents met MCP
Kies één browser-MCP en voeg die toe aan de MCP-config van je agent:

**Chrome DevTools MCP, aan je gewone Chrome** (Chrome 144+):
1. Open in Chrome `chrome://inspect/#remote-debugging` en zet remote debugging aan.
2. MCP: `npx chrome-devtools-mcp@latest --autoConnect`
3. Bij de eerste verbinding vraagt Chrome toestemming: klik op Toestaan.
   **Edge, Brave of een ander profiel**: zet het aan via `edge://inspect/#remote-debugging` en voeg `--userDataDir "<profielmap>"` toe, bv. `C:\Users\<jij>\AppData\Local\Microsoft\Edge\User Data`.
4. JS uitvoeren met `evaluate_script`, met de code als functie: `async () => { …; return TC.progress(); }`

**Playwright MCP + extensie**:
1. Installeer de extensie "Playwright Extension" (MCP Bridge) in Chrome.
2. MCP: `npx @playwright/mcp@latest --extension`, en kies het Toledo-tabblad.
3. JS uitvoeren met `browser_evaluate` (`() => …`).

Een MCP-call heeft een time-out (bij `evaluate_script` ongeveer 60 s, en er is geen `timeout`-parameter). Gebruik daarom `async () => await TC.wait('CRAWLDONE')`: die wacht hoogstens 40 s. Begint het antwoord met 'NOG BEZIG', roep hem dan opnieuw aan. Je kunt dus ook in één keer wachten: `async () => { TC.crawl(); while(!TC.status.startsWith('CRAWLDONE')) await new Promise(r=>setTimeout(r,1000)); return TC.report(); }`

## Antigravity (agy)
De browser-subagent (`/browser …`) stuurt Chrome aan via Chrome DevTools MCP en kan JS in de pagina uitvoeren. Werkt hij in een apart Chrome-profiel, log daar dan één keer in bij Toledo (met 2FA). Geef hem één taak per stap, bijvoorbeeld: "/browser Open <url>, voer deze JS uit en geef het resultaat terug: …".

## Windows-terminal
Zie je rare tekens zoals `ÔåÆ` of `ÔÜÖ` voor elke stap (bijvoorbeeld in OpenCode)? Dan staan de pictogrammen → en ⚙ in UTF-8 terwijl het venster een oude codepagina gebruikt. Het is cosmetisch. Oplossen kan met `chcp 65001` of met Windows Terminal en PowerShell 7.

## Python lokaal (alle agents)
- `pip install python-pptx python-docx openpyxl`, plus `pdftotext` (poppler; Windows: `winget install oschwartz10612.Poppler` of scoop). LibreOffice is optioneel (voor .ppt/.doc).
- Lokaal is er geen tijdslimiet per opdracht: `python3 _llm/tools/build_index.py <map>` mag zonder `--budget` in één keer lopen.
- Een OneDrive-map moet op "Altijd behouden op dit apparaat" staan, anders zijn de bestanden niet leesbaar.

## Getest (12/12/2026)
- **OpenCode 1.19.6 + Chrome DevTools MCP (`--autoConnect --userDataDir <Edge-profiel>`) + Microsoft Edge**, model qwen4-coder-agent: de skill wordt geladen en de crawl over 2 echte Toledo-vakken geeft hetzelfde resultaat als Claude in Chrome (126 + 1 bestanden, 0 fouten).
De scripts zijn getest onder CDP-besturing (Playwright/Chrome, dezelfde techniek als Chrome DevTools MCP en Playwright MCP), tegen een nagebootste Toledo met een UCLL-cursus. Alles werkte: laden via de script-tag, crawlen (bijlagen, ingebedde bestanden, tekstpagina's), de zip-download, en in- en uitschrijven met controle. Zelf getest met Codex/OpenCode/agy is het nog niet. Zie `tests/test_portability.py`.
