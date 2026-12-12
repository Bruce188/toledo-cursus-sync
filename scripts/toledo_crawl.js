// Toledo (Blackboard Ultra) crawler + downloader — plakken/uitvoeren in een tabblad op
// https://ultra.edu.kuleuven.cloud/ultra/...  (de student moet ingelogd zijn).
//
// BELANGRIJK (geleerd in de praktijk):
// - document.baseURI wijst naar een CloudFront-CDN: gebruik ALTIJD absolute URL's (B + pad),
//   anders krijg je S3 "NoSuchKey" 404's.
// - De JS-tool van Claude in Chrome wacht niet op promises: start async werk, bewaar
//   de status in window.TC.status en lees die in een volgende call uit (pollen).
// - 403 op /contents = vak afgesloten of geen toegang. Niets aan te doen.
//
// Stappen (elk als aparte JS-call):
//   1) deze hele file uitvoeren                       -> definieert window.TC
//   2) TC.listCourses()        ; poll TC.status        -> TC.courses
//   3) TC.select(excludeRegex) ; TC.crawl() ; poll     -> TC.files, TC.dl
//   4) TC.setMap({CODE:['1e Fase','Vaknaam'],...})     -> mapping vakcode -> doelmap
//   5) TC.downloadAll() ; poll TC.status tot 'ALLDONE' -> 1 zip per vak in Downloads
//      (Chrome vraagt mogelijk 1x "meerdere bestanden downloaden toestaan")
(() => {
  const B = 'https://ultra.edu.kuleuven.cloud';
  const TC = window.TC = { status: 'idle', courses: [], sel: [], files: [], dl: [], errs: [], log: [], done: {}, map: {} };
  const gj = async (p) => { const r = await fetch(p.startsWith('http') ? p : B + p, { headers: { Accept: 'application/json' } }); if (!r.ok) throw new Error(r.status + ' ' + p); return r.json(); };
  TC.short = (code) => code.replace(/^ULTRA-[A-Z]-[A-Z]+-/, '').replace(/-\d{4}$/, '');

  TC.listCourses = () => { TC.status = 'courses...'; (async () => { try {
    const me = await gj('/learn/api/public/v1/users/me');
    let url = `/learn/api/public/v1/users/${me.id}/courses?limit=200&expand=course`, all = [];
    while (url) { const j = await gj(url); all = all.concat(j.results || []); url = j.paging?.nextPage || null; }
    TC.courses = all.map(c => ({ id: c.course.id, code: c.course.courseId, short: TC.short(c.course.courseId), name: c.course.name }));
    TC.status = 'courses ' + TC.courses.length;
  } catch (e) { TC.status = 'err ' + e; } })(); return 'gestart'; };

  TC.summary = () => TC.courses.map(c => `${c.short}|${c.code.slice(-4)}|${c.name.slice(0, 50)}`).join('\n');

  TC.select = (exclude) => { const re = exclude ? new RegExp(exclude) : null; TC.sel = TC.courses.filter(c => !re || !re.test(c.code + ' ' + c.name)); return TC.sel.length; };

  // Alleen vakken uit het ISP (codes zoals 'OBI66A'); optioneel enkel het laatste academiejaar.
  TC.selectCodes = (codes, latestOnly = true) => {
    const want = new Set(codes.map(c => c.toUpperCase()));
    let sel = TC.courses.filter(c => want.has(c.short.toUpperCase()));
    if (latestOnly) { const yr = c => c.code.slice(-4); const best = {}; sel.forEach(c => { const k = c.short.toUpperCase(); if (!best[k] || yr(c) > yr(best[k])) best[k] = c; }); sel = Object.values(best); }
    TC.sel = sel; const found = new Set(sel.map(c => c.short.toUpperCase()));
    return sel.length + ' geselecteerd; geen Toledo-cursus voor: ' + [...want].filter(c => !found.has(c)).join(',');
  };

  TC.crawl = () => { TC.status = 'crawl...'; TC.files = []; TC.errs = []; (async () => {
    for (const c of TC.sel) {
      TC.status = 'crawl ' + c.short;
      const walk = async (path, url) => {
        let u = url;
        while (u) {
          let j; try { j = await gj(u); } catch (e) { TC.errs.push(c.code + ' ' + e.message); return; }
          for (const it of (j.results || [])) {
            const h = it.contentHandler?.id || '', p = [...path, it.title];
            if (it.body) {
              for (const x of it.body.matchAll(/href="([^"]*bbcswebdav[^"]*)"/g)) TC.files.push({ c: c.code, path: p, kind: 'link', url: x[1].replace(/&amp;/g, '&') });
              for (const x of it.body.matchAll(/data-bbfile="([^"]*)"/g)) { try { TC.files.push({ c: c.code, path: p, kind: 'bbfile', meta: JSON.parse(x[1].replace(/&quot;/g, '"')) }); } catch (e) { } }
            }
            if (h === 'resource/x-bb-document' && it.body && it.body.replace(/<[^>]+>/g, '').trim().length > 40)
              TC.files.push({ c: c.code, path: p, kind: 'page', html: it.body });
            if (h === 'resource/x-bb-file') {
              try { const a = await gj(`/learn/api/public/v1/courses/${c.id}/contents/${it.id}/attachments`);
                for (const at of (a.results || [])) TC.files.push({ c: c.code, path: p, kind: 'att', name: at.fileName, url: `/learn/api/public/v1/courses/${c.id}/contents/${it.id}/attachments/${at.id}/download` });
              } catch (e) { TC.errs.push(c.code + ' att ' + e.message); }
            }
            if (it.hasChildren) await walk(p, `/learn/api/public/v1/courses/${c.id}/contents/${it.id}/children?limit=200`);
          }
          u = j.paging?.nextPage || null;
        }
      };
      await walk([], `/learn/api/public/v1/courses/${c.id}/contents?limit=200`);
    }
    // ontdubbelen -> downloadlijst
    const xid = u => (String(u).match(/xid-(\d+)/) || [])[1], seen = new Set(), out = [];
    for (const f of TC.files) {
      if (f.kind === 'att') { if (seen.has(f.url)) continue; seen.add(f.url); out.push({ c: f.c, dir: f.path.slice(0, -1), name: f.name, url: f.url }); }
      else if (f.kind === 'bbfile' && f.meta.resourceUrl) { const k = f.c + '|' + (xid(f.meta.resourceUrl) || f.meta.resourceUrl); if (seen.has(k)) continue; seen.add(k); out.push({ c: f.c, dir: f.path, name: f.meta.fileName || f.meta.linkName, url: f.meta.resourceUrl }); }
    }
    for (const f of TC.files.filter(f => f.kind === 'link')) { const k = f.c + '|' + (xid(f.url) || f.url); if (seen.has(k)) continue; seen.add(k); out.push({ c: f.c, dir: f.path, name: null, url: f.url }); }
    const seenTxt = new Set();
    for (const f of TC.files.filter(f => f.kind === 'page')) {
      const segs = f.path.filter(x => x !== 'ultraDocumentBody'), text = TC.html2md(f.html), k = f.c + '|' + text;
      if (seenTxt.has(k)) continue; seenTxt.add(k);
      out.push({ c: f.c, dir: segs, name: (segs[segs.length - 1] || 'pagina') + '.md', text: '# ' + (segs[segs.length - 1] || '') + '\n\n' + text, page: true });
    }
    out.forEach(d => d.dir = d.dir.filter(x => x !== 'ultraDocumentBody'));
    TC.dl = out; TC.status = 'CRAWLDONE ' + out.length;
  })(); return 'gestart'; };

  TC.html2md = (html) => {
    const doc = new DOMParser().parseFromString(html, 'text/html'), out = [];
    const walk = (n) => {
      if (n.nodeType === 3) { out.push(n.textContent.replace(/\s+/g, ' ')); return; }
      if (n.nodeType !== 1) return;
      const t = n.tagName, m = t.match(/^H([1-6])$/);
      if (m) out.push('\n\n' + '#'.repeat(+m[1] + 1) + ' ');
      else if (t === 'LI') out.push('\n- ');
      else if (/^(P|DIV|BR|TR|UL|OL|TABLE)$/.test(t)) out.push('\n');
      if (t === 'A' && n.getAttribute('href') && !/bbcswebdav/.test(n.getAttribute('href'))) { out.push('[' + n.textContent.trim() + '](' + n.getAttribute('href') + ')'); return; }
      if (t === 'IMG') return;
      n.childNodes.forEach(walk);
    };
    walk(doc.body);
    return out.join('').replace(/[ \t]+\n/g, '\n').replace(/\n{3,}/g, '\n\n').trim();
  };

  TC.report = () => {
    const per = {}, pg = {}; TC.dl.forEach(d => { const s = TC.short(d.c); if (d.page) pg[s] = (pg[s] || 0) + 1; else per[s] = (per[s] || 0) + 1; });
    const closed = [...new Set(TC.errs.filter(e => / 403 /.test(e) && /contents\?/.test(e)).map(e => TC.short(e.split(' ')[0])))];
    const empty = TC.sel.filter(s => !per[s.short] && !pg[s.short] && !closed.includes(s.short)).map(s => s.short);
    return 'BESTANDEN: ' + JSON.stringify(per) + '\nPAGINA\'S: ' + JSON.stringify(pg) + '\nAFGESLOTEN(403): ' + closed.join(' ') + '\nGEEN BESTANDEN: ' + empty.join(' ');
  };

  TC.setMap = (m) => { TC.map = m; const missing = [...new Set(TC.dl.map(d => TC.short(d.c)))].filter(s => !m[s]); return missing.length ? 'ONTBREEKT: ' + missing.join(',') : 'ok'; };

  // --- ZIP (store, geen compressie) ---
  const T = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return t; })();
  const crc32 = u8 => { let c = 0xFFFFFFFF; for (let i = 0; i < u8.length; i++) c = T[(c ^ u8[i]) & 255] ^ (c >>> 8); return (c ^ 0xFFFFFFFF) >>> 0; };
  const san = s => String(s || 'naamloos').replace(/[<>:"\/\\|?*\x00-\x1f]/g, '_').replace(/\s+/g, ' ').trim().replace(/[. ]+$/, '').slice(0, 80) || '_';
  const makeZip = (entries) => {
    const enc = new TextEncoder(), parts = [], cen = []; let off = 0;
    for (const e of entries) {
      const nb = enc.encode(e.name), crc = crc32(e.data), sz = e.data.length;
      const h = new DataView(new ArrayBuffer(30)); h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint16(12, 0x21, true); h.setUint32(14, crc, true); h.setUint32(18, sz, true); h.setUint32(22, sz, true); h.setUint16(26, nb.length, true);
      parts.push(h.buffer, nb, e.data);
      const c = new DataView(new ArrayBuffer(46)); c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint16(14, 0x21, true); c.setUint32(16, crc, true); c.setUint32(20, sz, true); c.setUint32(24, sz, true); c.setUint16(28, nb.length, true); c.setUint32(42, off, true);
      cen.push(c.buffer, nb); off += 30 + nb.length + sz;
    }
    let cs = 0; cen.forEach(x => cs += x.byteLength);
    const end = new DataView(new ArrayBuffer(22)); end.setUint32(0, 0x06054b50, true); end.setUint16(8, entries.length, true); end.setUint16(10, entries.length, true); end.setUint32(12, cs, true); end.setUint32(16, off, true);
    return new Blob([...parts, ...cen, end.buffer], { type: 'application/zip' });
  };
  const fnFrom = r => { try { const cd = new URL(r.url).searchParams.get('response-content-disposition') || ''; const m = cd.match(/filename\*=(?:UTF-8'')?([^;]+)/i) || cd.match(/filename="?([^";]+)/i); return m ? decodeURIComponent(m[1].replace(/"/g, '')) : null; } catch (e) { return null; } };

  TC.doCourse = async (code) => {
    const s = TC.short(code), [fase, folder] = TC.map[s], items = TC.dl.filter(d => d.c === code && (d.url || d.text) && (!TC.pagesOnly || d.page));
    const entries = [], used = new Set(); let bytes = 0;
    for (const it of items) {
      try {
        let data, nm;
        if (it.text) { data = new TextEncoder().encode(it.text); nm = san(it.name.replace(/\.md$/, '')) + '.md'; }
        else {
          const r = await fetch(new URL(it.url, B).href);
          if (!r.ok) { TC.log.push(s + ' ' + r.status + ' ' + (it.name || '')); continue; }
          data = new Uint8Array(await r.arrayBuffer()); nm = san(it.name || fnFrom(r) || ('bestand_' + entries.length));
        }
        const mk = (n) => [fase, folder, ...it.dir.map(san), n].join('/');
        let p = mk(nm), i = 2; while (used.has(p.toLowerCase())) p = mk(nm.replace(/(\.[^.]*)?$/, ` (${i++})$1`));
        used.add(p.toLowerCase()); entries.push({ name: p, data }); bytes += data.length;
      } catch (e) { TC.log.push(s + ' ERR ' + e.message); }
    }
    const a = document.createElement('a'); a.href = URL.createObjectURL(makeZip(entries)); a.download = 'TOLEDO__' + s + '.zip';
    document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 60000);
    TC.done[s] = { n: entries.length, mb: Math.round(bytes / 1e6) };
  };

  // TC.downloadAll({pagesOnly:true}) = enkel Toledo-tekstpagina's als .md (snel bijwerken)
  TC.downloadAll = (opt = {}) => { TC.pagesOnly = !!opt.pagesOnly; (async () => {
    const codes = [...new Set(TC.dl.map(d => d.c))];
    for (const c of codes) { const s = TC.short(c); if (TC.done[s] || !TC.map[s]) continue; TC.status = 'download ' + s; try { await TC.doCourse(c); } catch (e) { TC.log.push(s + ' FAIL ' + e); } await new Promise(r => setTimeout(r, 1500)); }
    TC.status = 'ALLDONE';
  })(); return 'gestart'; };

  TC.progress = () => `${TC.status} | ${Object.keys(TC.done).length} zips | fouten ${TC.log.length}`;
  // Robuust voor elke agent: TC.wait('KLAAR') wacht max 40 s (onder MCP-time-outs) en geeft de status terug;
  // herhaal de call zolang het resultaat met 'NOG BEZIG' begint.
  TC.wait = async (doel, maxMs = 40000) => {
    const t0 = Date.now(), want = [].concat(doel);
    while (Date.now() - t0 < maxMs) { const st = String(TC.status); if (want.some(w => st.startsWith(w)) || /^err/.test(st)) return st; await new Promise(r => setTimeout(r, 500)); }
    return 'NOG BEZIG: ' + TC.status + ' (roep wait opnieuw aan)';
  };
  return 'TC klaar';
})();
