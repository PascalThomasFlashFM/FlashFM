// Ouvre la page "Block Editor Queue" de Novamira dans Chromium sans tête et la garde ouverte.
const fs = require('fs');
const { chromium } = require('playwright');
(async () => {
  const d = JSON.parse(fs.readFileSync('aal.json')).data;
  const r = await fetch(d.exchange_url, { method: d.exchange_method || 'POST', headers: { [d.token_header]: d.access_token, [d.nonce_header]: d.access_nonce } });
  const j = await r.json();
  fs.unlinkSync('aal.json');
  const login = j.login_url || (j.data && j.data.login_url);
  if (!login) { console.log('EXCHANGE_FAILED', r.status, Object.keys(j)); process.exit(1); }
  const b = await chromium.launch();
  const p = await b.newPage();
  p.on('console', m => { const t = m.text(); if (/error|finaliz|batch/i.test(t)) console.log('console:', t.slice(0, 200)); });
  await p.goto(login, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await p.waitForTimeout(5000);
  console.log('OPENED', (await p.title()).slice(0, 80), p.url().replace(/\?.*/, ''));
  const end = Date.now() + 55 * 60 * 1000;
  while (Date.now() < end) { await p.waitForTimeout(60000); }
  await b.close();
})().catch(e => { console.log('ERR', e.message); process.exit(1); });
