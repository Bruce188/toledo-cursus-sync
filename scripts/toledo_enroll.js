// Toledo in-/uitschrijven via "Schrijf in als student"
// Pagina: https://icts-p-toledo-bizz-ui.cloud.icts.kuleuven.be/learningUnits/enroll?query=<CODE>
// Uitvoeren in een tabblad op dat domein. Elke call apart; poll TE.status (de JS-tool wacht niet op promises).
//   TE.survey(['OBI22A',...])          -> TE.rows[code] = [{id, per, name, act}]   (act: Inschrijven | Uitschrijven | Gesloten)
//   TE.enroll(['OBI22A',...], '2627')  -> schrijft in voor die jaargang waar 'Inschrijven' staat; TE.added = lijst lu_id's
//   TE.unenroll([lu_id,...])           -> schrijft uit (enkel lu_id's die de skill zelf toevoegde!)
//   TE.dump()                          -> JSON om in <map>/_llm/inschrijvingen.json te bewaren
(() => {
  const P = '/learningUnits/enroll?query=';
  const TE = window.TE = { status: 'idle', rows: {}, added: [], removed: [], log: [] };
  const page = async (q) => new DOMParser().parseFromString(await (await fetch(P + encodeURIComponent(q))).text(), 'text/html');
  const parse = (d) => [...d.querySelectorAll('tbody tr')].map(r => {
    const td = [...r.querySelectorAll('td')].map(x => x.textContent.trim().replace(/\s+/g, ' '));
    const forms = {}; r.querySelectorAll('form').forEach(f => { const m = f.querySelector('input[name=method]'); if (m) forms[m.value] = f; });
    return { id: td[1], per: td[2], name: td[3], act: td[4], forms };
  });
  const post = async (q, f) => {
    const fd = new URLSearchParams(); f.querySelectorAll('input').forEach(i => fd.append(i.name, i.value));
    return (await fetch(P + encodeURIComponent(q), { method: 'POST', body: fd, headers: { 'Content-Type': 'application/x-www-form-urlencoded' } })).status;
  };
  const run = (fn) => { TE.status = 'bezig'; fn().then(() => TE.status = 'KLAAR').catch(e => TE.status = 'err ' + e); return 'gestart'; };

  TE.survey = (codes) => run(async () => {
    await Promise.all(codes.map(async c => { TE.rows[c] = parse(await page(c)).map(({ forms, ...r }) => r); }));
  });
  TE.summary = (year = '2627') => Object.entries(TE.rows).map(([c, rs]) => {
    const r = rs.find(x => x.id && x.id.endsWith('-' + year)); return c + ':' + (r ? r.act : 'GEEN ' + year);
  }).join(' ');

  TE.enroll = (codes, year = '2627') => run(async () => {
    await Promise.all(codes.map(async c => {
      const rs = parse(await page(c)), r = rs.find(x => x.id && x.id.endsWith('-' + year));
      if (!r) return TE.log.push(c + ': geen ' + year);
      if (!/Inschrijven/i.test(r.act) || !r.forms.enroll) return TE.log.push(c + ': ' + r.act);
      const st = await post(c, r.forms.enroll);
      const ok = parse(await page(c)).find(x => x.id === r.id);
      if (ok && /Uitschrijven/i.test(ok.act)) TE.added.push(r.id); else TE.log.push(c + ': mislukt ' + st);
    }));
  });

  TE.unenroll = (luIds) => run(async () => {
    await Promise.all(luIds.map(async id => {
      const code = id.replace(/^ULTRA-[A-Z]-[A-Z]+-/, '').replace(/-\d{4}$/, '');
      const r = parse(await page(code)).find(x => x.id === id);
      if (!r || !r.forms.delete || !r.forms.delete.querySelector('input[name=enrollmentId]')?.value) return TE.log.push(id + ': niet ingeschreven');
      await post(code, r.forms.delete);
      const ok = parse(await page(code)).find(x => x.id === id);
      if (ok && /Inschrijven/i.test(ok.act)) TE.removed.push(id); else TE.log.push(id + ': uitschrijven mislukt');
    }));
  });

  TE.dump = () => JSON.stringify({ datum: new Date().toISOString().slice(0, 10), toegevoegd: TE.added, verwijderd: TE.removed, log: TE.log });
  // Robuust voor elke agent: TE.wait('KLAAR') wacht max 40 s (onder MCP-time-outs) en geeft de status terug;
  // herhaal de call zolang het resultaat met 'NOG BEZIG' begint.
  TE.wait = async (doel, maxMs = 40000) => {
    const t0 = Date.now(), want = [].concat(doel);
    while (Date.now() - t0 < maxMs) { const st = String(TE.status); if (want.some(w => st.startsWith(w)) || /^err/.test(st)) return st; await new Promise(r => setTimeout(r, 500)); }
    return 'NOG BEZIG: ' + TE.status + ' (roep wait opnieuw aan)';
  };
  return 'TE klaar';
})();
