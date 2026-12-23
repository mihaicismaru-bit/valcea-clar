import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';
import { d1Local } from './d1_local.js';
import worker from './worker.js';

const A = 'a'.repeat(32);
const B = 'b'.repeat(32);
let env;
let om;

beforeEach(() => {
  env = { DB: d1Local(), TURNSTILE_SECRET: 's', TURNSTILE_SITEKEY: 'k', CHEIE_ADMIN: 'parola' };
  om = true;
  globalThis.fetch = async (url) => Response.json(String(url).includes('siteverify') ? { success: om } : ['hanul', 'castel']);
});

async function cere(metoda, cale, corp, antet = {}) {
  const r = await worker.fetch(new Request('https://api.test' + cale, {
    method: metoda,
    body: corp && JSON.stringify(corp),
    headers: { origin: 'https://valceaclar.ro', 'cf-connecting-ip': '1.2.3.4', ...antet },
  }), env);
  return { status: r.status, antet: r.headers, date: await r.json() };
}
const recenzie = (extra) => ({ stele: 4, dispozitiv: A, turnstile: 't', ...extra });
const redactie = (ruta, corp) => cere('POST', '/moderare/' + ruta, corp ?? {}, { 'x-cheie': 'parola' });

test('stelele se numără imediat, comentariul abia după aprobare', async () => {
  const r = await cere('POST', '/local/hanul', recenzie({ nume: 'Ana', text: 'Papanași buni' }));
  assert.deepEqual(r.date, { ok: true, in_asteptare: true });
  let d = (await cere('GET', '/local/hanul')).date;
  assert.equal(d.medie, 4);
  assert.deepEqual(d.comentarii, []);
  const [rand] = (await redactie('lista')).date;
  await redactie('decizie', { id: rand.id, decizie: 'aprobat' });
  d = (await cere('GET', '/local/hanul')).date;
  assert.equal(d.comentarii[0].text, 'Papanași buni');
  assert.equal('ip' in d.comentarii[0] || 'dispozitiv' in d.comentarii[0], false);
});

test('un dispozitiv are o singură notă pe local, pe care o poate schimba', async () => {
  await cere('POST', '/local/hanul', recenzie({ stele: 1 }));
  await cere('POST', '/local/hanul', recenzie({ stele: 5 }));
  await cere('POST', '/local/hanul', recenzie({ stele: 4, dispozitiv: B }));
  assert.deepEqual((await cere('GET', '/note')).date, { hanul: { medie: 4.5, numar: 2 } });
  assert.deepEqual((await cere('GET', '/local/hanul')).date.distributie, [0, 0, 0, 1, 1]);
});

test('textul schimbat după aprobare trece din nou prin moderare', async () => {
  await cere('POST', '/local/hanul', recenzie({ nume: 'Ana', text: 'Bun' }));
  const [rand] = (await redactie('lista')).date;
  await redactie('decizie', { id: rand.id, decizie: 'aprobat' });
  await cere('POST', '/local/hanul', recenzie({ stele: 5, nume: 'Ana', text: 'Bun' }));
  assert.equal((await cere('GET', '/local/hanul')).date.comentarii.length, 1);
  await cere('POST', '/local/hanul', recenzie({ nume: 'Ana', text: 'Reclamă' }));
  assert.equal((await cere('GET', '/local/hanul')).date.comentarii.length, 0);
});

test('refuză roboții, notele greșite și localurile din afara ghidului', async () => {
  assert.equal((await cere('POST', '/local/hanul', recenzie({ stele: 6 }))).status, 400);
  assert.equal((await cere('POST', '/local/hanul', recenzie({ dispozitiv: 'x' }))).status, 400);
  assert.equal((await cere('POST', '/local/hanul', recenzie({ text: 'fără nume' }))).status, 400);
  assert.equal((await cere('POST', '/local/necunoscut', recenzie())).status, 404);
  om = false;
  assert.equal((await cere('POST', '/local/hanul', recenzie())).status, 403);
  assert.deepEqual((await cere('GET', '/note')).date, {});
});

test('aceeași rețea poate da cel mult 5 note pe zi unui local', async () => {
  for (let i = 0; i < 5; i += 1) {
    assert.equal((await cere('POST', '/local/hanul', recenzie({ dispozitiv: String(i).repeat(32) }))).status, 200);
  }
  assert.equal((await cere('POST', '/local/hanul', recenzie())).status, 429);
  assert.equal((await cere('POST', '/local/castel', recenzie())).status, 200);
  assert.equal((await cere('POST', '/local/hanul', recenzie({ dispozitiv: '0'.repeat(32), stele: 2 }))).status, 200);
});

test('autorul își poate șterge recenzia, altcineva nu', async () => {
  await cere('POST', '/local/hanul', recenzie());
  assert.equal((await cere('DELETE', '/local/hanul', { dispozitiv: B })).date.sterse, 0);
  assert.equal((await cere('DELETE', '/local/hanul', { dispozitiv: A })).date.sterse, 1);
});

test('moderarea cere cheia, inclusiv când nu e setată', async () => {
  assert.equal((await cere('POST', '/moderare/lista', {})).status, 401);
  env.CHEIE_ADMIN = undefined;
  assert.equal((await cere('POST', '/moderare/lista', {}, { 'x-cheie': '' })).status, 401);
});

test('raportarea ajunge la redacție fără să ascundă comentariul', async () => {
  await cere('POST', '/local/hanul', recenzie({ nume: 'Ana', text: 'Bun' }));
  const [rand] = (await redactie('lista')).date;
  await redactie('decizie', { id: rand.id, decizie: 'aprobat' });
  await cere('POST', `/raporteaza/${rand.id}`);
  assert.equal((await redactie('lista')).date[0].raportari, 1);
  assert.equal((await cere('GET', '/local/hanul')).date.comentarii.length, 1);
});

test('numai site-ul poate citi din browser', async () => {
  assert.equal((await cere('GET', '/note')).antet.get('access-control-allow-origin'), 'https://valceaclar.ro');
  assert.equal((await cere('GET', '/note', undefined, { origin: 'https://altul.ro' })).antet.get('access-control-allow-origin'), null);
});
