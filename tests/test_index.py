"""Test build_index.py + zoek.py op een kleine synthetische cursusmap (pptx, docx, md, notebook, budget/hervatten)."""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

import json, os, subprocess, sys, tempfile, shutil

S = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts')
ok = True
def check(c, m):
    global ok
    print(('OK   ' if c else 'FOUT ') + m); ok &= bool(c)

def run(*a):
    r = subprocess.run([sys.executable, '-I', *a], capture_output=True, text=True, encoding='utf-8', errors='replace')
    return r.returncode, r.stdout + r.stderr

root = tempfile.mkdtemp()
try:
    from pptx import Presentation
    import docx
    vak = os.path.join(root, '1e Fase', 'Testvak', 'H1'); os.makedirs(vak)
    p = Presentation()
    for t, b in (('Docker basis', 'Een container draait een image met docker compose'), ('Netwerken', 'VLSM en subnetting')):
        s = p.slides.add_slide(p.slide_layouts[1]); s.shapes.title.text = t; s.placeholders[1].text = b
    p.save(os.path.join(vak, 'les.pptx'))
    d = docx.Document(); d.add_heading('Opdracht GDPR', 1); d.add_paragraph('De verwerkingsverantwoordelijke bepaalt de doeleinden.'); d.save(os.path.join(vak, 'opdracht.docx'))
    open(os.path.join(vak, 'pagina.md'), 'w', encoding='utf-8').write('# Wat moet ik doen\n\nLever de opdracht in via Toledo vóór vrijdag.')
    json.dump({'cells': [{'cell_type': 'markdown', 'source': ['# Transfer learning\n', 'met PyTorch']}]}, open(os.path.join(vak, 'nb.ipynb'), 'w'))
    os.makedirs(os.path.join(root, '1e Fase', 'Testvak', 'bin')); open(os.path.join(root, '1e Fase', 'Testvak', 'bin', 'x.dll'), 'wb').write(b'x')
    llm = os.path.join(root, '_llm', 'tools'); os.makedirs(llm)
    for f in ('build_index.py', 'zoek.py'): shutil.copy(os.path.join(S, f), llm)

    rc, out = run(os.path.join(llm, 'build_index.py'), root)
    check(rc == 0 and 'KLAAR 4 bestanden' in out, 'index gebouwd (bin/ en .dll overgeslagen)')
    check(os.path.exists(os.path.join(root, 'INDEX.md')) and os.path.exists(os.path.join(root, '1e Fase', 'Testvak', 'README.md')), 'INDEX.md + README per vak')
    readme = open(os.path.join(root, '1e Fase', 'Testvak', 'README.md'), encoding='utf-8').read()
    check('Docker basis' in readme and 'kopjes: Netwerken' in readme, 'README toont titel + kopjes')
    check(os.path.exists(os.path.join(root, '_llm', 'zoek.db')), 'FTS5-zoekindex aangemaakt')

    for q, verwacht in (('docker compose', 'les.pptx#Slide 1'), ('subnet*', 'Slide 2'), ('verwerkingsverantwoordelijke', 'opdracht.docx'),
                        ('"transfer learning"', 'nb.ipynb'), ('vrijdag', 'pagina.md'), ('Toledo-cursus OR vrijdag', 'pagina.md')):
        rc, out = run(os.path.join(llm, 'zoek.py'), q)
        check(rc == 0 and verwacht in out, f'zoek {q!r} → {verwacht}')

    # samenvatting blijft bewaard + incrementeel
    rp = os.path.join(root, '1e Fase', 'Testvak', 'README.md')
    s = open(rp, encoding='utf-8').read().replace('_Nog geen samenvatting. Een agent kan die schrijven op basis van de structuur hieronder._', 'Testvak over containers. Meer tekst.')
    open(rp, 'w', encoding='utf-8').write(s)
    rc, out = run(os.path.join(llm, 'build_index.py'), root)
    check('FTS5: 0 secties' in out, 'tweede run incrementeel (niets opnieuw)')
    check('Testvak over containers.' in open(os.path.join(root, 'INDEX.md'), encoding='utf-8').read(), 'samenvatting bewaard en in INDEX.md')
    rc, out = run(os.path.join(llm, 'zoek.py'), 'containers', '--vak', 'Testvak')
    check('README.md#Samenvatting vak' in out, 'samenvatting doorzoekbaar')

    # verwijderd bestand verdwijnt uit index
    os.remove(os.path.join(vak, 'pagina.md'))
    run(os.path.join(llm, 'build_index.py'), root)
    rc, out = run(os.path.join(llm, 'zoek.py'), 'vrijdag')
    check('Geen treffers' in out, 'verwijderd bestand uit zoekindex')
finally:
    shutil.rmtree(root, ignore_errors=True)

print('\nALLES OK' if ok else '\nER ZIJN FOUTEN'); sys.exit(0 if ok else 1)
