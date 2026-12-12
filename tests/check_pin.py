"""Controle dat (1) de .min.js overeenkomen met de bron (terser) en (2) de commit waarop SKILL.md de CDN-lader
vastpint exact dezelfde .min.js bevat. Anders krijgen agents via jsDelivr verouderde code."""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

import re, subprocess, sys, os
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
os.chdir(root)
ok = True
for name in ('toledo_crawl', 'toledo_enroll'):
    built = subprocess.run(['npx', '--yes', 'terser@5', f'scripts/{name}.js', '-c', '-m', '--comments', 'false'],
                           capture_output=True, text=True, check=True).stdout.strip()
    committed = open(f'scripts/{name}.min.js', encoding='utf-8').read().strip()
    same = built == committed
    print(('OK   ' if same else 'FOUT ') + f'{name}.min.js is up-to-date met de bron' + ('' if same else ' → draai: npx terser scripts/%s.js -c -m --comments false -o scripts/%s.min.js' % (name, name)))
    ok &= same
pin = re.search(r'toledo-cursus-sync@([0-9a-f]{7,40})/', open('SKILL.md', encoding='utf-8').read())
if not pin:
    print('FOUT geen vastgepinde commit in SKILL.md'); sys.exit(1)
h = pin.group(1)
for name in ('toledo_crawl', 'toledo_enroll'):
    r = subprocess.run(['git', 'show', f'{h}:scripts/{name}.min.js'], capture_output=True, text=True)
    same = r.returncode == 0 and r.stdout.strip() == open(f'scripts/{name}.min.js', encoding='utf-8').read().strip()
    print(('OK   ' if same else 'FOUT ') + f'gepinde commit {h} bevat dezelfde {name}.min.js' + ('' if same else ' → zet de nieuwe commit-hash in SKILL.md'))
    ok &= same
print('\nALLES OK' if ok else '\nER ZIJN FOUTEN'); sys.exit(0 if ok else 1)
