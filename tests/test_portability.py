"""Test: werken toledo_crawl.min.js en toledo_enroll.min.js onder een CDP-driver (zoals Chrome DevTools MCP /
Playwright MCP gebruiken) in plaats van Claude in Chrome? Toledo wordt nagebootst met route-interceptie."""
import sys as _sys
for _s in (_sys.stdout, _sys.stderr):
    try: _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception: pass

import json, zipfile, io, sys, re
from playwright.sync_api import sync_playwright

import os
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts') + '/'
B = 'https://ultra.edu.kuleuven.cloud'
CID = 'ULTRA-B-UCLL-ABC12a-2627'          # andere instelling dan Odisee
API = B + '/learn/api/public/v1'

def j(route, obj): route.fulfill(status=200, content_type='application/json', body=json.dumps(obj))

def ultra(route):
    u = route.request.url
    if u.startswith(B + '/ultra/'): return route.fulfill(status=200, content_type='text/html', body='<html><head></head><body>ultra</body></html>')
    if '/users/me/' in u or u.endswith('/users/me'): return j(route, {'id': '_1_1'})
    if '/users/_1_1/courses' in u: return j(route, {'results': [{'course': {'id': '_10_1', 'courseId': CID, 'name': 'Test [ABC12a]'}}]})
    if re.search(r'/courses/_10_1/contents\?', u): return j(route, {'results': [
        {'id': 'c1', 'title': 'Hoofdstuk 1', 'contentHandler': {'id': 'resource/x-bb-folder'}, 'hasChildren': True},
        {'id': 'c3', 'title': 'Info', 'contentHandler': {'id': 'resource/x-bb-document'}, 'hasChildren': False,
         'body': '<h2>Wat moet ik doen?</h2><p>Lever de opdracht in voor vrijdag.</p><ul><li>Stap een</li><li>Stap twee</li></ul>'
                 '<p><a href="/bbcswebdav/xid-123_1" data-bbfile="{&quot;fileName&quot;:&quot;schema.png&quot;,&quot;resourceUrl&quot;:&quot;/bbcswebdav/xid-123_1&quot;}">schema</a></p>'}]})
    if '/contents/c1/children' in u: return j(route, {'results': [
        {'id': 'c2', 'title': 'Slides', 'contentHandler': {'id': 'resource/x-bb-file'}, 'hasChildren': False}]})
    if '/contents/c2/attachments/a1/download' in u: return route.fulfill(status=200, body=b'%PDF-1.4 test')
    if '/contents/c2/attachments' in u: return j(route, {'results': [{'id': 'a1', 'fileName': 'slides.pdf'}]})
    if '/bbcswebdav/' in u: return route.fulfill(status=200, body=b'\x89PNG fake')
    route.fulfill(status=404, body='nf')

ENROLL = 'https://icts-p-toledo-bizz-ui.cloud.icts.kuleuven.be'
state = {'enrolled': False}
def enroll_page(route):
    r = route.request
    if r.method == 'POST':
        body = r.post_data or ''
        state['enrolled'] = 'method=enroll' in body
        return route.fulfill(status=200, body='ok')
    act = 'Uitschrijven' if state['enrolled'] else 'Inschrijven'
    eid = 'e-1' if state['enrolled'] else ''
    html = f'''<html><body><table><tbody><tr><td>c</td><td>{CID}</td><td>2627</td><td>Test [ABC12a]</td><td>{act}</td><td>
      <form method="post"><input name="_csrf" value="t"><input name="lu_id" value="{CID}"><input name="method" value="enroll"></form>
      <form method="post"><input name="_csrf" value="t"><input name="lu_id" value="{CID}"><input name="method" value="delete"><input name="enrollmentId" value="{eid}"></form>
    </td></tr></tbody></table></body></html>'''
    route.fulfill(status=200, content_type='text/html', body=html)

def cdn(route):
    name = route.request.url.rsplit('/', 1)[1]
    route.fulfill(status=200, content_type='application/javascript', body=open(S + name).read())

ok = True
def check(cond, msg):
    global ok
    print(('OK   ' if cond else 'FOUT ') + msg); ok &= bool(cond)

with sync_playwright() as p:
    br = p.chromium.launch(headless=True)
    ctx = br.new_context(accept_downloads=True)
    ctx.route('https://cdn.jsdelivr.net/**', cdn)
    ctx.route(B + '/**', ultra)
    ctx.route(ENROLL + '/**', enroll_page)
    page = ctx.new_page()

    # --- crawler, geladen met dezelfde 1-regel-lader als in SKILL.md, via evaluate (zoals evaluate_script/browser_evaluate)
    page.goto(B + '/ultra/course')
    page.evaluate("""() => new Promise(r => { const s=document.createElement('script');
        s.src='https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@main/scripts/toledo_crawl.min.js';
        s.onload=()=>r(); document.head.append(s); })""")
    check(page.evaluate('() => typeof TC') == 'object', 'crawler laadt via script-tag onder CDP')
    page.evaluate('() => TC.listCourses()'); page.wait_for_function("() => TC.status.startsWith('courses')")
    check(page.evaluate('() => TC.courses[0].short') == 'ABC12a', 'cursuscode van andere instelling (UCLL) herkend')
    check('1 geselecteerd' in page.evaluate("() => TC.selectCodes(['ABC12A'])"), 'selectCodes')
    page.evaluate('() => TC.crawl()')
    check(page.evaluate("async () => await TC.wait('CRAWLDONE')").startswith('CRAWLDONE'), 'TC.wait wacht zelf tot CRAWLDONE')
    rep = page.evaluate('() => TC.report()'); print('     ', rep.replace('\n', ' | '))
    check('"ABC12a":2' in rep and "PAGINA'S: {\"ABC12a\":1}" in rep, 'crawl vindt bijlage + ingebed bestand + tekstpagina')
    page.evaluate("() => TC.setMap({ABC12a:['1e Fase','Testvak']})")
    with page.expect_download() as dl:
        page.evaluate('() => TC.downloadAll()')
    path = dl.value.path(); name = dl.value.suggested_filename
    z = zipfile.ZipFile(path); names = sorted(z.namelist())
    print('      zip', name, names)
    check(name == 'TOLEDO__ABC12a.zip', 'zip-download onder CDP')
    check('1e Fase/Testvak/Hoofdstuk 1/slides.pdf' in names, 'bijlage op juiste pad')
    check(z.testzip() is None, 'zip is geldig (CRC ok)')
    md = [n for n in names if n.endswith('.md')]
    check(md and 'Lever de opdracht in' in z.read(md[0]).decode() and '- Stap een' in z.read(md[0]).decode(), 'tekstpagina als .md met lijst')

    # --- inschrijven/uitschrijven
    page.goto(ENROLL + '/learningUnits/enroll?query=ABC12A')
    page.evaluate("""() => new Promise(r => { const s=document.createElement('script');
        s.src='https://cdn.jsdelivr.net/gh/Bruce188/toledo-cursus-sync@main/scripts/toledo_enroll.min.js';
        s.onload=()=>r(); document.head.append(s); })""")
    page.evaluate("() => TE.enroll(['ABC12A'],'2627')")
    check(page.evaluate("async () => await TE.wait('KLAAR')") == 'KLAAR', 'TE.wait')
    check(page.evaluate('() => TE.added') == [CID], 'inschrijven + controle')
    page.evaluate("() => TE.unenroll(TE.added)"); page.evaluate("async () => await TE.wait('KLAAR')")
    check(page.evaluate('() => TE.removed') == [CID], 'uitschrijven + controle')
    page.evaluate("() => { TE.status = 'bezig'; }")
    check(page.evaluate("async () => await TE.wait('KLAAR', 1500)").startswith('NOG BEZIG'), 'wait stopt op tijd (onder MCP-time-out)')
    br.close()

print('\nALLES OK' if ok else '\nER ZIJN FOUTEN'); sys.exit(0 if ok else 1)
