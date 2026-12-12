#!/usr/bin/env python3
"""Zoek in de cursusmap via de FTS5-index (_llm/zoek.db), gebouwd door build_index.py.

  python3 _llm/tools/zoek.py "docker compose"            # beide woorden
  python3 _llm/tools/zoek.py '"transfer learning"' -n 5    # exacte frase
  python3 _llm/tools/zoek.py "subnet* OR vlsm" --vak "IT Infrastructure"
  python3 _llm/tools/zoek.py "NEAR(docker volume, 5)"

Uitvoer per treffer: pad#sectie (pagina/slide) en een fragment met [treffers].
Open daarna enkel die sectie: grep -n "## Slide 12" in de tekst-extract (_llm/tekst/<pad>.md).
"""
import argparse, os, sqlite3, sys, re

# Uitvoer altijd UTF-8 (Windows gebruikt anders cp1252 bij omleiding naar bestand/agent)
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

ap = argparse.ArgumentParser()
ap.add_argument('query')
ap.add_argument('--vak', help='filter: deel van de vaknaam')
ap.add_argument('--fase', help='filter: bv. "3e Fase"')
ap.add_argument('-n', type=int, default=10)
a = ap.parse_args()

root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
db = os.path.join(root, '_llm', 'zoek.db')
if not os.path.exists(db):
    sys.exit('Geen _llm/zoek.db: draai eerst build_index.py tot KLAAR.')

# gewone woorden zonder operatoren: laat ze werken (koppeltekens/punten breken FTS5-syntax)
# Losse woorden met leestekens (AI-schaal, node.js) quoten, ook naast OR/AND/NOT/NEAR/prefix*;
# frasen tussen "..." en operatoren blijven ongemoeid.
def _tok(t):
    if t in ('OR', 'AND', 'NOT') or t.startswith('"') or t.startswith('NEAR(') or re.fullmatch(r'\w+\*?', t):
        return t
    return '"' + t.replace('"', '') + '"'
q = ' '.join(_tok(t) for t in re.findall(r'"[^"]*"|NEAR\([^)]*\)|\S+', a.query))

sql = ("SELECT pad, sectie, vak, snippet(docs, 4, '[', ']', ' … ', 14) FROM docs WHERE docs MATCH ?")
args = [q]
if a.vak:
    sql += ' AND vak LIKE ?'; args.append(f'%{a.vak}%')
if a.fase:
    sql += ' AND fase = ?'; args.append(a.fase)
sql += ' ORDER BY bm25(docs, 0, 0, 2.0, 4.0, 1.0) LIMIT ?'; args.append(a.n)

con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
try:
    rows = con.execute(sql, args).fetchall()
except sqlite3.OperationalError as e:
    sys.exit(f'Ongeldige zoekopdracht ({e}). Gebruik bv. "woord1 woord2", \'"exacte frase"\', a OR b, prefix*.')
if not rows:
    print('Geen treffers.')
for pad, sectie, vak, snip in rows:
    print(f'{pad}#{sectie}' if sectie else pad)
    print('   ' + re.sub(r'\s+', ' ', snip)[:300])
