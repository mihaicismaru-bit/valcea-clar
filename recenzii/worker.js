// Notele și comentariile din „Unde ieșim”: Cloudflare Worker + D1, pe planul gratuit.
// Stelele se numără imediat; textul apare numai după ce îl aprobă redacția.
import { PAGINA_MODERARE } from './moderare.js';

const ORIGINI = ['https://valceaclar.ro', 'https://www.valceaclar.ro'];
const LISTA_LOCALURI = 'https://valceaclar.ro/assets/localuri.json';
const VERIFICARE_TURNSTILE = 'https://challenges.cloudflare.com/turnstile/v0/siteverify';
const LIMITA_IP_LOCAL = 5; // telefoanele din aceeași rețea mobilă au adesea același IP
const LIMITA_IP_TOTAL = 20;
const ZI = 24 * 3600 * 1000;

class Refuz extends Error {
  constructor(status, mesaj) { super(mesaj); this.status = status; }
}

const curata = (text, maxim) => String(text ?? '')
  .replace(/[\u0000-\u0009\u000b-\u001f\u007f\u200b-\u200f\u202a-\u202e]/g, '')
  .replace(/\n{3,}/g, '\n\n').trim().slice(0, maxim);

async function hmac(cheie, text) {
  const cod = new TextEncoder();
  const k = await crypto.subtle.importKey('raw', cod.encode(cheie), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  const semnatura = await crypto.subtle.sign('HMAC', k, cod.encode(text));
  return [...new Uint8Array(semnatura)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function localExista(id) {
  const raspuns = await fetch(LISTA_LOCALURI, { cf: { cacheTtl: 600, cacheEverything: true } });
  if (!raspuns.ok) throw new Refuz(503, 'Lista localurilor nu răspunde. Încearcă din nou peste câteva minute.');
  return (await raspuns.json()).includes(id);
}

async function verificaOm(env, token, ip) {
  const raspuns = await fetch(VERIFICARE_TURNSTILE, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ secret: env.TURNSTILE_SECRET, response: token, remoteip: ip }),
  });
  return raspuns.ok && (await raspuns.json()).success === true;
}

async function note(env) {
  const { results } = await env.DB.prepare(
    'SELECT local, ROUND(AVG(stele), 1) AS medie, COUNT(*) AS numar FROM recenzii GROUP BY local').all();
  return Object.fromEntries(results.map((r) => [r.local, { medie: r.medie, numar: r.numar }]));
}

async function detalii(env, local) {
  const [stele, comentarii] = await Promise.all([
    env.DB.prepare('SELECT stele, COUNT(*) AS n FROM recenzii WHERE local = ? GROUP BY stele').bind(local).all(),
    env.DB.prepare(`SELECT id, nume, stele, text, raspuns, substr(creat, 1, 10) AS data FROM recenzii
      WHERE local = ? AND stare = 'aprobat' ORDER BY creat DESC LIMIT 100`).bind(local).all(),
  ]);
  const distributie = [0, 0, 0, 0, 0];
  for (const rand of stele.results) distributie[rand.stele - 1] = rand.n;
  const numar = distributie.reduce((a, b) => a + b, 0);
  const suma = distributie.reduce((a, n, i) => a + n * (i + 1), 0);
  return {
    numar,
    medie: numar ? Math.round((suma / numar) * 10) / 10 : null,
    distributie,
    comentarii: comentarii.results,
    cheie_turnstile: env.TURNSTILE_SITEKEY,
  };
}

function dispozitivValid(cod) {
  if (!/^[a-f0-9]{32}$/.test(String(cod ?? ''))) throw new Refuz(400, 'Reîncarcă pagina și încearcă din nou.');
  return cod;
}

async function trimite(env, local, date, ip) {
  const stele = Number(date.stele);
  if (!Number.isInteger(stele) || stele < 1 || stele > 5) throw new Refuz(400, 'Alege între 1 și 5 stele.');
  const dispozitiv = dispozitivValid(date.dispozitiv);
  const text = curata(date.text, 1500);
  const nume = curata(date.nume, 40).replace(/\n/g, ' ');
  if (text && !nume) throw new Refuz(400, 'Scrie un nume sau o poreclă lângă comentariu.');
  if (!(await verificaOm(env, date.turnstile, ip))) {
    throw new Refuz(403, 'Verificarea anti-robot nu a trecut. Încearcă din nou.');
  }
  if (!(await localExista(local))) throw new Refuz(404, 'Localul nu este în ghid.');

  const acum = new Date();
  const amprenta = await hmac(env.TURNSTILE_SECRET, `ip:${ip}`);
  await env.DB.prepare('UPDATE recenzii SET ip = NULL WHERE ip IS NOT NULL AND creat < ?')
    .bind(new Date(acum - 30 * ZI).toISOString()).run();
  const uz = await env.DB.prepare(`SELECT COUNT(*) AS total, COALESCE(SUM(local = ?), 0) AS aici FROM recenzii
    WHERE ip = ? AND creat > ? AND NOT (local = ? AND dispozitiv = ?)`)
    .bind(local, amprenta, new Date(acum - ZI).toISOString(), local, dispozitiv).first();
  if (uz.aici >= LIMITA_IP_LOCAL || uz.total >= LIMITA_IP_TOTAL) {
    throw new Refuz(429, 'S-au trimis deja multe note de pe această rețea. Încearcă mâine.');
  }

  // A doua trimitere de pe același dispozitiv o înlocuiește pe prima. Textul schimbat trece iar prin aprobare.
  await env.DB.prepare(`INSERT INTO recenzii (local, dispozitiv, stele, nume, text, stare, ip, creat)
    VALUES (?1, ?2, ?3, ?4, ?5, CASE WHEN ?5 = '' THEN 'fara_text' ELSE 'asteapta' END, ?6, ?7)
    ON CONFLICT (local, dispozitiv) DO UPDATE SET
      stare = CASE WHEN excluded.text = '' THEN 'fara_text'
                   WHEN excluded.text = recenzii.text AND excluded.nume = recenzii.nume THEN recenzii.stare
                   ELSE 'asteapta' END,
      raspuns = CASE WHEN excluded.text = recenzii.text THEN recenzii.raspuns ELSE '' END,
      stele = excluded.stele, nume = excluded.nume, text = excluded.text, ip = excluded.ip, creat = excluded.creat`)
    .bind(local, dispozitiv, stele, nume, text, amprenta, acum.toISOString()).run();
  return { ok: true, in_asteptare: Boolean(text) };
}

async function verificaRedactia(env, cerere) {
  const primita = await hmac('moderare', cerere.headers.get('x-cheie') ?? '');
  const corecta = await hmac('moderare', env.CHEIE_ADMIN ?? '');
  if (!env.CHEIE_ADMIN || primita !== corecta) throw new Refuz(401, 'Cheie greșită.');
}

async function moderare(env, cerere, actiune) {
  await verificaRedactia(env, cerere);
  if (actiune === 'lista') {
    const { results } = await env.DB.prepare(`SELECT id, local, stele, nume, text, stare, raspuns, raportari, creat
      FROM recenzii WHERE stare = 'asteapta' OR (stare = 'aprobat') ORDER BY stare = 'asteapta' DESC,
      raportari DESC, creat DESC LIMIT 200`).all();
    return results;
  }
  const { id, decizie, raspuns } = await cerere.json();
  if (decizie === 'sterge') await env.DB.prepare('DELETE FROM recenzii WHERE id = ?').bind(id).run();
  else if (decizie === 'raspuns') {
    await env.DB.prepare('UPDATE recenzii SET raspuns = ? WHERE id = ?').bind(curata(raspuns, 1000), id).run();
  } else if (decizie === 'aprobat' || decizie === 'respins') {
    await env.DB.prepare('UPDATE recenzii SET stare = ?, raportari = 0 WHERE id = ?').bind(decizie, id).run();
  } else throw new Refuz(400, 'Decizie necunoscută.');
  return { ok: true };
}

async function ruteaza(cerere, env) {
  const url = new URL(cerere.url);
  const [zona, id] = url.pathname.split('/').filter(Boolean);
  const metoda = cerere.method;
  const ip = cerere.headers.get('cf-connecting-ip') ?? '';
  if (metoda === 'GET' && zona === 'note') return note(env);
  if (zona === 'local' && /^[a-z0-9-]{2,80}$/.test(id ?? '')) {
    if (metoda === 'GET') return detalii(env, id);
    if (metoda === 'POST') return trimite(env, id, await cerere.json(), ip);
    if (metoda === 'DELETE') {
      const { dispozitiv } = await cerere.json();
      const { meta } = await env.DB.prepare('DELETE FROM recenzii WHERE local = ? AND dispozitiv = ?')
        .bind(id, dispozitivValid(dispozitiv)).run();
      return { ok: true, sterse: meta.changes };
    }
  }
  if (metoda === 'POST' && zona === 'raporteaza' && /^\d+$/.test(id ?? '')) {
    await env.DB.prepare("UPDATE recenzii SET raportari = raportari + 1 WHERE id = ? AND stare = 'aprobat'")
      .bind(Number(id)).run();
    return { ok: true };
  }
  if (metoda === 'POST' && zona === 'moderare') return moderare(env, cerere, id);
  throw new Refuz(404, 'Nu există.');
}

export default {
  async fetch(cerere, env) {
    const origine = cerere.headers.get('origin') ?? '';
    const permise = env.ORIGINE_TEST ? [...ORIGINI, env.ORIGINE_TEST] : ORIGINI;
    const antet = {
      'content-type': 'application/json; charset=utf-8',
      'cache-control': 'no-store',
      vary: 'origin',
      'x-content-type-options': 'nosniff',
      ...(permise.includes(origine) && {
        'access-control-allow-origin': origine,
        'access-control-allow-methods': 'GET, POST, DELETE',
        'access-control-allow-headers': 'content-type',
      }),
    };
    if (cerere.method === 'OPTIONS') return new Response(null, { status: 204, headers: antet });
    if (cerere.method === 'GET' && new URL(cerere.url).pathname === '/moderare') {
      return new Response(PAGINA_MODERARE, {
        headers: {
          'content-type': 'text/html; charset=utf-8',
          'x-robots-tag': 'noindex',
          'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'",
        },
      });
    }
    try {
      return new Response(JSON.stringify(await ruteaza(cerere, env)), { headers: antet });
    } catch (eroare) {
      const status = eroare instanceof Refuz ? eroare.status : eroare instanceof SyntaxError ? 400 : 500;
      if (status === 500) console.error(eroare);
      const mesaj = eroare instanceof Refuz ? eroare.message : 'Ceva n-a mers. Încearcă din nou.';
      return new Response(JSON.stringify({ eroare: mesaj }), { status, headers: antet });
    }
  },
};
