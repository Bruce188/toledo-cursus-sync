#!/usr/bin/env python3
"""
Bouwt een gelaagde index van een cursusmap voor LLM-agents.

Niveau 0  <ROOT>/INDEX.md                 overzicht: fase -> vak -> 1 regel omschrijving
Niveau 1  <ROOT>/<Fase>/<Vak>/README.md   per vak: structuur, per bestand titel + kopjes
Niveau 2  <ROOT>/_llm/tekst/<pad>.md      volledige tekst per document met ## Pagina/Slide-markers
Machine   <ROOT>/_llm/index.json          alle bestanden met metadata (incrementeel cachen)

Gebruik:
  python3 build_index.py <ROOT> [--budget SECONDEN] [--only "<Fase>/<Vak>"]
Het script werkt incrementeel: ongewijzigde bestanden (zelfde grootte+mtime) worden overgeslagen.
Bij --budget stopt het netjes na X seconden; gewoon opnieuw starten tot "KLAAR".
Samenvattingen die een agent tussen <!-- samenvatting:start --> en <!-- samenvatting:end -->
in een README.md zet, blijven behouden bij herbouwen.
"""
import os, sys, json, time, re, zipfile, subprocess, argparse, datetime, sqlite3, shutil, tempfile

# Uitvoer altijd UTF-8 (Windows gebruikt anders cp1252 bij omleiding naar bestand/agent)
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

SKIP_DIRS = {'bin', 'obj', '.vs', '.git', 'node_modules', '__pycache__', '.idea', '.vscode',
             '_llm', '.ipynb_checkpoints', 'venv', '.venv', 'target', 'dist', 'build', '.gradle'}
SKIP_DIRS |= {'packages', 'vendor', 'site-packages', '.m2', 'jre', 'jdk', 'lib', 'libs',
              'debug', 'release', 'x64', 'x86', 'Debug', 'Release', 'migrations'}
SKIP_DIR_RE = re.compile(r'^(Runtime_|apache-|jdk|jre|node-v|python-?\d)', re.I)
SKIP_EXT = {'.onetoc2', '.url', '.lnk', '.tmp', '.bkp', '.ini', '.ds_store', '.user', '.suo', '.cache',
            '.jar', '.class', '.dll', '.exe', '.so', '.dylib', '.pyc', '.pdb', '.o', '.a', '.lib', '.war',
            '.nupkg', '.msi', '.lock', '.iso', '.vmdk', '.vdi', '.ova', '.bin', '.dat', '.db', '.mdf', '.ldf',
            '.idx', '.pack', '.map', '.min.js', '.woff', '.woff2', '.ttf', '.eot'}
MAX_FILES_PER_DIR = 400   # mappen met meer bestanden: enkel tellen, niet per bestand indexeren
CODE_EXT = {'.cs', '.py', '.java', '.js', '.ts', '.jsx', '.tsx', '.php', '.html', '.htm', '.css', '.scss',
            '.sql', '.sh', '.ps1', '.bat', '.json', '.xml', '.xaml', '.yml', '.yaml', '.md', '.txt',
            '.csproj', '.sln', '.c', '.cpp', '.h', '.r', '.kt', '.dart', '.vue', '.csv', '.properties',
            '.dockerfile', '.tf', '.ini', '.conf', '.cfg', '.toml', '.gitignore', '.env.example'}
DOC_EXT = {'.pdf', '.pptx', '.docx', '.xlsx', '.ipynb', '.zip', '.ppt', '.doc', '.xls'}
MEDIA_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.svg', '.bmp', '.webp', '.mp4', '.mov', '.avi', '.mkv',
             '.mp3', '.wav', '.m4a', '.webm'}
README = 'README.md'
SUM_START, SUM_END = '<!-- samenvatting:start -->', '<!-- samenvatting:end -->'


def save_json(obj, path):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=0)
    os.replace(tmp, path)   # atomair: een onderbroken run laat nooit een kapotte index achter


def clean(s, n=None):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s[:n] if n else s


def human(b):
    for u in ('B', 'KB', 'MB', 'GB'):
        if b < 1024:
            return f'{b:.0f} {u}'
        b /= 1024
    return f'{b:.1f} TB'


# ---------- extractie: geeft (meta, tekst_md) ----------
def ex_pdf(p):
    try:
        out = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', p, '-'], capture_output=True,
                             timeout=120).stdout.decode('utf-8', 'replace')
    except Exception as e:
        return {'fout': str(e)}, ''
    pages = out.split('\f')
    if pages and not pages[-1].strip():
        pages = pages[:-1]
    md, heads = [], []
    for i, pg in enumerate(pages, 1):
        lines = [l.rstrip() for l in pg.splitlines() if l.strip()]
        if lines:
            heads.append(clean(lines[0], 80))
        md.append(f'## Pagina {i}\n' + '\n'.join(lines))
    title = heads[0] if heads else ''
    return {'paginas': len(pages), 'titel': title, 'kopjes': uniq(heads[1:])[:8]}, '\n\n'.join(md)


def uniq(xs):
    seen, out = set(), []
    for x in xs:
        k = x.lower()
        if x and k not in seen and len(x) > 2:
            seen.add(k); out.append(x)
    return out


def ex_pptx(p):
    from pptx import Presentation
    prs = Presentation(p)
    md, titles = [], []
    for i, sl in enumerate(prs.slides, 1):
        t = ''
        try:
            if sl.shapes.title is not None:
                t = clean(sl.shapes.title.text, 100)
        except Exception:
            pass
        body = []
        for sh in sl.shapes:
            if sh.has_text_frame:
                for para in sh.text_frame.paragraphs:
                    tx = clean(''.join(r.text for r in para.runs))
                    if tx and tx != t:
                        body.append(('  ' * para.level) + '- ' + tx)
            if getattr(sh, 'has_table', False) and sh.has_table:
                for row in sh.table.rows:
                    body.append('| ' + ' | '.join(clean(c.text, 60) for c in row.cells) + ' |')
        notes = ''
        try:
            if sl.has_notes_slide:
                notes = clean(sl.notes_slide.notes_text_frame.text)
        except Exception:
            pass
        if not t and body:
            t = clean(body[0].lstrip('- '), 80)
        titles.append(t)
        md.append(f'## Slide {i}: {t}\n' + '\n'.join(body) + (f'\n> Notities: {notes}' if notes else ''))
    return {'slides': len(prs.slides), 'titel': titles[0] if titles else '', 'kopjes': uniq(titles[1:])[:10]}, '\n\n'.join(md)


def ex_docx(p):
    import docx
    d = docx.Document(p)
    md, heads, title = [], [], ''
    for para in d.paragraphs:
        tx = clean(para.text)
        if not tx:
            continue
        st = (para.style.name or '').lower() if para.style is not None else ''
        m = re.match(r'(heading|kop)\s*(\d)', st)
        if st.startswith('title') or st.startswith('titel'):
            title = title or tx; md.append('# ' + tx)
        elif m:
            heads.append(tx); md.append('#' * (int(m.group(2)) + 1) + ' ' + tx)
        else:
            md.append(tx)
    for t in d.tables:
        for row in t.rows:
            md.append('| ' + ' | '.join(clean(c.text, 60) for c in row.cells) + ' |')
    if not title:
        title = heads[0] if heads else (clean(md[0], 80) if md else '')
    return {'titel': title, 'kopjes': uniq(heads)[:10], 'woorden': sum(len(x.split()) for x in md)}, '\n'.join(md)


def ex_xlsx(p):
    import openpyxl
    wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
    md, sheets = [], []
    for ws in wb.worksheets:
        sheets.append(ws.title)
        md.append(f'## Blad: {ws.title}')
        for i, row in enumerate(ws.iter_rows(values_only=True)):
            if i >= 40:
                md.append('…'); break
            if any(v is not None for v in row):
                md.append('| ' + ' | '.join(clean(v, 30) for v in row[:15]) + ' |')
    return {'titel': ', '.join(sheets)[:80], 'kopjes': sheets[:10]}, '\n'.join(md)


def ex_ipynb(p):
    nb = json.load(open(p, encoding='utf-8', errors='replace'))
    md, heads = [], []
    for i, c in enumerate(nb.get('cells', []), 1):
        src = ''.join(c.get('source', []))
        if c.get('cell_type') == 'markdown':
            for l in src.splitlines():
                if l.startswith('#'):
                    heads.append(clean(l.lstrip('#'), 80))
            md.append(f'## Cel {i} (markdown)\n{src}')
        else:
            md.append(f'## Cel {i} (code)\n```\n{src}\n```')
    return {'cellen': len(nb.get('cells', [])), 'titel': heads[0] if heads else '', 'kopjes': uniq(heads[1:])[:10]}, '\n\n'.join(md)


def ex_zip(p):
    z = zipfile.ZipFile(p)
    names = [n for n in z.namelist() if not n.endswith('/') and not re.search(r'(^|/)(bin|obj|\.vs|\.git|__MACOSX)/', n)]
    return {'bestanden_in_zip': len(names), 'titel': '', 'kopjes': names[:8]}, '\n'.join('- ' + n for n in names[:500])


def ex_legacy(p):
    # .ppt/.doc/.xls via libreoffice -> pdf -> tekst (traag, enkel als beschikbaar)
    tmp = os.path.join(os.path.expanduser('~'), '.idx_tmp'); os.makedirs(tmp, exist_ok=True)
    try:
        subprocess.run([shutil.which('libreoffice') or shutil.which('soffice') or 'soffice', '--headless', '--convert-to', 'pdf', '--outdir', tmp, p],
                       capture_output=True, timeout=150)
        pdf = os.path.join(tmp, os.path.splitext(os.path.basename(p))[0] + '.pdf')
        if os.path.exists(pdf):
            r = ex_pdf(pdf); os.remove(pdf); return r
    except Exception as e:
        return {'fout': str(e)}, ''
    return {'fout': 'conversie mislukt'}, ''


def ex_code(p):
    try:
        with open(p, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()
    except Exception as e:
        return {'fout': str(e)}, ''
    first = next((clean(l, 80) for l in lines if l.strip()), '')
    return {'regels': len(lines), 'titel': first}, ''


EXTRACT = {'.pdf': ex_pdf, '.pptx': ex_pptx, '.docx': ex_docx, '.xlsx': ex_xlsx, '.ipynb': ex_ipynb,
           '.zip': ex_zip, '.ppt': ex_legacy, '.doc': ex_legacy, '.xls': ex_legacy}


def kind(ext):
    if ext in DOC_EXT: return 'document'
    if ext in CODE_EXT: return 'code/tekst'
    if ext in MEDIA_EXT: return 'media'
    return 'overig'


# ---------- scan ----------
def is_fase(name):
    return bool(re.match(r'^\d+e Fase$', name, re.I)) or name.lower().startswith('fase')


def courses(root):
    out = []
    for f in sorted(os.listdir(root)):
        fp = os.path.join(root, f)
        if os.path.isdir(fp) and is_fase(f):
            for v in sorted(os.listdir(fp)):
                if os.path.isdir(os.path.join(fp, v)):
                    out.append((f, v))
    return out


IGNORE = set()   # relatieve paden uit _llm/negeer.txt


def looks_installed(dns, fns):
    # geïnstalleerde software (Eclipse/Talend/IDE's, SDK's): niet indexeren
    d = {x.lower() for x in dns}
    exe = any(f.lower().endswith(('.exe', '.ini')) for f in fns)
    return ('plugins' in d and ('configuration' in d or 'features' in d or exe)) or \
           ({'bin', 'lib'} <= d and ('include' in d or 'jre' in d or 'conf' in d))


def walk(base, root=None):
    for dp, dns, fns in os.walk(base):
        if root and os.path.relpath(dp, root).replace(os.sep, '/') in IGNORE:
            dns[:] = []; continue
        if dp != base and looks_installed(dns, fns):
            dns[:] = []; continue
        dns[:] = sorted(d for d in dns if d not in SKIP_DIRS and not SKIP_DIR_RE.match(d)
                        and not d.startswith('.') and not d.startswith('~$'))
        if len(fns) > MAX_FILES_PER_DIR:
            continue
        for fn in sorted(fns):
            ext = os.path.splitext(fn)[1].lower()
            if fn == README or fn.startswith('~$') or fn.startswith('.') or ext in SKIP_EXT or fn.endswith('.min.js'):
                continue
            yield os.path.join(dp, fn)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root'); ap.add_argument('--budget', type=float, default=0)
    ap.add_argument('--only', default=None)
    ap.add_argument('--trace', default=None, help='schrijf het huidige bestand naar dit pad (debug)')
    a = ap.parse_args()
    root = os.path.abspath(a.root); t0 = time.time()
    llm = os.path.join(root, '_llm'); os.makedirs(os.path.join(llm, 'tekst'), exist_ok=True)
    idx_p = os.path.join(llm, 'index.json')
    idx = json.load(open(idx_p, encoding='utf-8')) if os.path.exists(idx_p) else {'bestanden': {}}
    files = idx['bestanden']
    ign_p = os.path.join(llm, 'negeer.txt')
    if os.path.exists(ign_p):
        IGNORE.update(l.strip().strip('/') for l in open(ign_p, encoding='utf-8') if l.strip() and not l.startswith('#'))
    vakken_p = os.path.join(llm, 'vakken.json')
    vakken = json.load(open(vakken_p, encoding='utf-8')) if os.path.exists(vakken_p) else {}
    alive, stopped, last_save = set(), False, time.time()
    changed = set(idx.get('fts_todo', []))
    todo = [c for c in courses(root) if not a.only or f'{c[0]}/{c[1]}' == a.only]
    klaar = set(idx.get('ronde_klaar', [])) if not a.only else set()
    for fase, vak in todo:
        if f'{fase}/{vak}' in klaar:   # in deze ronde al volledig gescand: niet opnieuw over de trage schijf lopen
            alive.update(r for r, m in files.items() if m.get('fase') == fase and m.get('vak') == vak)
            continue
        for p in walk(os.path.join(root, fase, vak), root):
            rel = os.path.relpath(p, root).replace(os.sep, '/')
            alive.add(rel)
            try:
                st = os.stat(p)
            except OSError:
                continue
            old = files.get(rel)
            if old and old.get('grootte') == st.st_size and old.get('mtime') == int(st.st_mtime) and not old.get('fout'):
                continue
            if a.budget and time.time() - t0 > a.budget:
                stopped = True; break
            if time.time() - last_save > 30:
                save_json(idx, idx_p); last_save = time.time()
            if a.trace:
                with open(a.trace, 'w') as tf: tf.write(rel)
            ext = os.path.splitext(p)[1].lower()
            meta, txt = {}, ''
            try:
                if ext in EXTRACT:
                    meta, txt = EXTRACT[ext](p)
                elif ext in CODE_EXT:
                    meta, txt = ex_code(p)
            except Exception as e:
                msg = f'{type(e).__name__}: {e}'
                if 'Errno 22' in msg or 'Package not found' in msg:
                    msg = 'niet leesbaar: waarschijnlijk OneDrive "alleen online" (zet de map op "Altijd behouden op dit apparaat")'
                meta = {'fout': msg[:200]}
            tekst_rel = None
            if txt.strip():
                tekst_rel = '_llm/tekst/' + rel + '.md'
                tp = os.path.join(root, tekst_rel); os.makedirs(os.path.dirname(tp), exist_ok=True)
                with open(tp, 'w', encoding='utf-8') as f:
                    f.write(f'# {os.path.basename(p)}\nBron: ../../{"../" * rel.count("/")}{rel}\n\n{txt}\n')
            changed.add(rel)
            files[rel] = {'fase': fase, 'vak': vak, 'type': ext.lstrip('.'), 'soort': kind(ext),
                          'grootte': st.st_size, 'mtime': int(st.st_mtime), 'tekst': tekst_rel, **meta}
        if stopped:
            break
        # verdwenen/genegeerde bestanden van dit vak opruimen
        for rel in [r for r, m in files.items() if m.get('fase') == fase and m.get('vak') == vak and r not in alive]:
            changed.add(rel)
            tp = files[rel].get('tekst')
            if tp and os.path.exists(os.path.join(root, tp)):
                os.remove(os.path.join(root, tp))
            del files[rel]
        if not a.only:
            klaar.add(f'{fase}/{vak}'); idx['ronde_klaar'] = sorted(klaar)
            save_json(idx, idx_p); last_save = time.time()
        if a.budget and time.time() - t0 > a.budget and (fase, vak) != todo[-1]:
            stopped = True; break
    if not stopped and not a.only:
        idx.pop('ronde_klaar', None)
        for rel in [r for r in files if r not in alive]:   # verwijderde bestanden opruimen
            tp = files[rel].get('tekst')
            if tp and os.path.exists(os.path.join(root, tp)):
                os.remove(os.path.join(root, tp))
            del files[rel]
    idx['gegenereerd'] = datetime.datetime.now().isoformat(timespec='seconds')
    idx['fts_todo'] = sorted(changed)
    save_json(idx, idx_p)
    if stopped:
        n_done = len(alive); print(f'BUDGET OP na {n_done} gescande bestanden; start opnieuw om verder te gaan'); return
    for fase, vak in todo:
        write_readme(root, fase, vak, files, vakken.get(f'{fase}/{vak}', {}))
    if not a.only:
        write_index(root, files, vakken)
        n = build_fts(root, files, changed)
        idx.pop('fts_todo', None); save_json(idx, idx_p)
        print('FTS5:', n, 'secties bijgewerkt in _llm/zoek.db')
    print('KLAAR', len(files), 'bestanden geïndexeerd')


FTS_TEXT_EXT = {'md', 'txt'}   # korte tekstbestanden (o.a. Toledo-pagina's) rechtstreeks opnemen


def sections(txt):
    """Splits een tekst-extract op '## Pagina N' / '## Slide N' / '## Cel N'; anders per kop of in blokken."""
    parts = re.split(r'\n(?=##? )', txt)
    out = []
    for part in parts:
        head, _, body = part.partition('\n')
        head = head.lstrip('# ').strip()
        body = body.strip()
        if body:
            out.append((head[:120], body[:20000]))
    return out or [('', txt[:20000])]


def build_fts(root, files, changed):
    """SQLite FTS5-index (_llm/zoek.db): 1 rij per pagina/slide/sectie + samenvattingen per vak.
    Wordt lokaal opgebouwd en atomair teruggezet (SQLite op een gedeelde/OneDrive-map is onbetrouwbaar)."""
    dst = os.path.join(root, '_llm', 'zoek.db')
    local = os.path.join(tempfile.gettempdir(), 'toledo_zoek.db')
    full = not os.path.exists(dst)
    if full:
        if os.path.exists(local): os.remove(local)
    else:
        shutil.copyfile(dst, local)
    con = sqlite3.connect(local)
    con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs USING fts5(pad UNINDEXED, fase UNINDEXED, vak, sectie, tekst, "
                "tokenize='unicode61 remove_diacritics 2')")
    todo = set(files) if full else set(changed)
    n = 0
    for rel in todo:
        con.execute('DELETE FROM docs WHERE pad = ?', (rel,))
        m = files.get(rel)
        if not m:
            continue
        txt = ''
        try:
            if m.get('tekst'):
                txt = open(os.path.join(root, m['tekst']), encoding='utf-8', errors='replace').read()
                txt = txt.split('\n', 2)[2] if txt.count('\n') >= 2 else txt   # titel+bronregel weg
            elif m['type'] in FTS_TEXT_EXT and m['grootte'] < 300_000:
                txt = open(os.path.join(root, rel), encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        if not txt.strip():
            continue
        for head, body in sections(txt):
            con.execute('INSERT INTO docs VALUES (?,?,?,?,?)', (rel, m['fase'], m['vak'], head, body)); n += 1
    # samenvattingen per vak (altijd vernieuwen)
    con.execute("DELETE FROM docs WHERE sectie = 'Samenvatting vak'")
    for fase, vak in courses(root):
        sm = keep_summary(os.path.join(root, fase, vak, README))
        if sm and not sm.startswith('_Nog geen'):
            con.execute('INSERT INTO docs VALUES (?,?,?,?,?)', (f'{fase}/{vak}/{README}', fase, vak, 'Samenvatting vak', sm))
    con.commit()
    if full or n:
        con.execute("INSERT INTO docs(docs) VALUES('optimize')"); con.commit()
    con.close()
    shutil.copyfile(local, dst + '.tmp'); os.replace(dst + '.tmp', dst)
    return n


def keep_summary(path):
    if os.path.exists(path):
        s = open(path, encoding='utf-8').read()
        m = re.search(re.escape(SUM_START) + r'(.*?)' + re.escape(SUM_END), s, re.S)
        if m:
            return m.group(1).strip()
    return ''


def line_for(rel, m, vakdir):
    name = rel.split('/')[-1]
    link = rel[len(vakdir) + 1:].replace(' ', '%20')
    bits = [m['type']]
    for k, lab in (('paginas', 'p.'), ('slides', 'slides'), ('cellen', 'cellen'), ('regels', 'regels'),
                   ('bestanden_in_zip', 'bestanden')):
        if m.get(k):
            bits.append(f'{m[k]} {lab}')
    bits.append(human(m['grootte']))
    s = f'- [{name}]({link}) — {", ".join(bits)}'
    t = clean(m.get('titel'), 90)
    if t and t.lower() not in name.lower() and m['soort'] == 'document':
        s += f' — „{t}”'
    if m.get('kopjes') and m['type'] != 'zip':
        s += ' — kopjes: ' + ' · '.join(clean(k, 50) for k in m['kopjes'][:6])
    if m.get('tekst'):
        s += f' → [tekst](../../{m["tekst"].replace(" ", "%20")})'
    if m.get('fout'):
        s += ' — ⚠ niet leesbaar'
    return s


def write_readme(root, fase, vak, files, info):
    vakdir = f'{fase}/{vak}'
    mine = {r: m for r, m in files.items() if r.startswith(vakdir + '/')}
    path = os.path.join(root, fase, vak, README)
    summ = keep_summary(path) or '_Nog geen samenvatting. Een agent kan die schrijven op basis van de structuur hieronder._'
    tot = sum(m['grootte'] for m in mine.values())
    by = {}
    for r, m in mine.items():
        sub = r[len(vakdir) + 1:].rsplit('/', 1)[0] if '/' in r[len(vakdir) + 1:] else '(hoofdmap)'
        by.setdefault(sub, []).append((r, m))
    soorten = {}
    for m in mine.values():
        soorten[m['soort']] = soorten.get(m['soort'], 0) + 1
    L = [f'# {vak}', '',
         f'Fase: **{fase}**' + (f' · Code: **{info["code"]}**' if info.get('code') else '') +
         (f' · Bron: {info["bron"]}' if info.get('bron') else ''),
         f'{len(mine)} bestanden ({human(tot)}): ' + ', '.join(f'{v} {k}' for k, v in sorted(soorten.items())), '',
         '## Samenvatting', SUM_START, summ, SUM_END, '',
         '## Hoe gebruiken (voor agents)',
         '1. Lees eerst de samenvatting en de inhoudstafel hieronder.',
         '2. Kies het hoofdstuk/de map; per bestand zie je titel en kopjes.',
         '3. Open pas dan de `tekst`-link (volledige tekst, met `## Pagina N` / `## Slide N`-markers) '
         'of zoek erin met grep, en lees alleen de relevante pagina/slide.',
         '4. Code- en tekstbestanden kun je rechtstreeks openen.', '',
         '## Inhoudstafel']
    for sub in sorted(by):
        L.append('- ' + sub + f' ({len(by[sub])})')
    for sub in sorted(by):
        L += ['', f'### {sub}']
        items = sorted(by[sub])
        docs = [x for x in items if x[1]['soort'] == 'document']
        rest = [x for x in items if x[1]['soort'] != 'document']
        for r, m in docs:
            L.append(line_for(r, m, vakdir))
        if len(rest) > 25:   # veel code/media: samenvatten
            cnt = {}
            for r, m in rest:
                cnt[m['type']] = cnt.get(m['type'], 0) + 1
            L.append(f'- … plus {len(rest)} andere bestanden: ' + ', '.join(f'{v}× .{k}' for k, v in sorted(cnt.items(), key=lambda x: -x[1])))
            for r, m in rest[:10]:
                L.append('  ' + line_for(r, m, vakdir))
        else:
            for r, m in rest:
                L.append(line_for(r, m, vakdir))
    with open(path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')


def first_sentence(root, fase, vak):
    s = keep_summary(os.path.join(root, fase, vak, README))
    if not s or s.startswith('_Nog geen'):
        return ''
    return clean(re.split(r'(?<=[.!?])\s', s)[0], 160)


def write_index(root, files, vakken):
    L = ['# Cursusmateriaal — index voor LLM-agents', '',
         f'Bijgewerkt: {datetime.date.today().isoformat()} · {len(files)} bestanden', '',
         '## Navigatie in niveaus (lees niet meer dan nodig)',
         '- **Niveau 0 (dit bestand):** welke vakken bestaan er en waarover gaan ze.',
         '- **Niveau 1:** `<Fase>/<Vak>/README.md` — samenvatting, mappen/hoofdstukken, per bestand titel + kopjes.',
         '- **Niveau 2:** `_llm/tekst/<pad>.md` — volledige tekst per document met `## Pagina N`/`## Slide N`. '
         'Zoek met grep en lees alleen de relevante sectie.',
         '- **Snel zoeken (FTS5):** `python3 _llm/tools/zoek.py "term" [--vak X] [-n 10]` → pad + pagina/slide + fragment, gerangschikt (BM25). '
         'Ondersteunt "exacte frase", OR, NEAR(a b), prefix*.',
         '- **Machineleesbaar:** `_llm/index.json` (alle bestanden + metadata), `_llm/vakken.json` (codes, bron).', '']
    for fase in sorted({m['fase'] for m in files.values()} | {c[0] for c in courses(root)}):
        L += [f'## {fase}', '', '| Vak | Code | Bestanden | Waarover |', '|---|---|---|---|']
        for f2, vak in courses(root):
            if f2 != fase: continue
            n = sum(1 for r in files if r.startswith(f'{fase}/{vak}/'))
            code = vakken.get(f'{fase}/{vak}', {}).get('code', '')
            link = f'{fase}/{vak}/README.md'.replace(' ', '%20')
            L.append(f'| [{vak}]({link}) | {code} | {n} | {first_sentence(root, fase, vak)} |')
        L.append('')
    with open(os.path.join(root, 'INDEX.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L))


if __name__ == '__main__':
    main()
