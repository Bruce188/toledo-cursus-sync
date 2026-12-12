#!/usr/bin/env python3
"""
Pakt TOLEDO__*.zip uit de Downloads-map uit in de cursusmap, zonder dubbels.

  python3 extract_zips.py <DOWNLOADS> <ROOT> [zip ...]

- Elk zip-pad is al "<Fase>/<Vak>/<Toledo-map>/<bestand>".
- Bestaat in die vakmap (op eender welke diepte) al een bestand met dezelfde naam
  en grootte, dan wordt het overgeslagen.
- Bestaat het doelpad al met een andere grootte, dan krijgt het nieuwe bestand
  het achtervoegsel " (Toledo)". Er wordt nooit iets overschreven.
- Voortgang staat in <DOWNLOADS>/.toledo_extract_done.json, zodat je het
  script veilig opnieuw kunt starten.
"""
import zipfile, os, sys, json

# Uitvoer altijd UTF-8 (Windows gebruikt anders cp1252 bij omleiding naar bestand/agent)
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

dl, root = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
done_f = os.path.join(dl, '.toledo_extract_done.json')
done = json.load(open(done_f)) if os.path.exists(done_f) else {}
cache = {}


def index(course):
    if course not in cache:
        d = {}
        for dp, _, fs in os.walk(os.path.join(root, course)):
            for f in fs:
                try:
                    d.setdefault(f.lower(), set()).add(os.path.getsize(os.path.join(dp, f)))
                except OSError:
                    pass
        cache[course] = d
    return cache[course]


zips = sys.argv[3:] or sorted(f for f in os.listdir(dl) if f.startswith('TOLEDO__') and f.endswith('.zip'))
for z in zips:
    if z in done:
        continue
    zf = zipfile.ZipFile(os.path.join(dl, z))
    new = skip = ren = 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        parts = info.filename.split('/')
        if '..' in parts or len(parts) < 3:
            continue
        idx = index('/'.join(parts[:2]))
        bn = parts[-1].lower()
        if info.file_size in idx.get(bn, ()):
            skip += 1
            continue
        tgt = os.path.join(root, *parts)
        if os.path.exists(tgt):
            r, e = os.path.splitext(tgt)
            tgt = r + ' (Toledo)' + e
            ren += 1
        os.makedirs(os.path.dirname(tgt), exist_ok=True)
        with zf.open(info) as src, open(tgt, 'wb') as dst:
            while True:
                b = src.read(1 << 20)
                if not b:
                    break
                dst.write(b)
        idx.setdefault(bn, set()).add(info.file_size)
        new += 1
    done[z] = {'nieuw': new, 'overgeslagen': skip, 'hernoemd': ren}
    json.dump(done, open(done_f, 'w'))
    print(z, done[z], flush=True)
print('KLAAR')
