// Pagina redacției: comentariile care așteaptă aprobare, apoi cele publicate.
export const PAGINA_MODERARE = `<!doctype html>
<html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Moderare — VÂLCEA CLAR</title>
<style>
body{font:16px/1.5 system-ui,sans-serif;max-width:720px;margin:0 auto;padding:20px 16px;background:#f5f2ec;color:#171613}
input,textarea,button{font:inherit;padding:10px 12px;border:1px solid #171613;border-radius:0;background:#fffdf9;box-sizing:border-box}
textarea{width:100%;margin-top:10px}button{min-height:44px;cursor:pointer;margin:8px 6px 0 0}
article{border-top:1px solid #d7d1c7;padding:16px 0}article p{white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0}
small{color:#6d6962}.raportat{color:#8c2230;font-weight:700}
</style></head><body><h1>Comentarii</h1>
<form id="intrare"><input id="cheie" type="password" aria-label="Cheia redacției" placeholder="Cheia redacției" autocomplete="current-password" required> <button>Intră</button></form>
<p id="stare" role="status"></p><main id="lista"></main>
<script>
const $ = (id) => document.getElementById(id);
let cheie = '';
async function cere(ruta, date) {
  const r = await fetch('/moderare/' + ruta, { method: 'POST', headers: { 'x-cheie': cheie }, body: JSON.stringify(date || {}) });
  const j = await r.json();
  if (!r.ok) throw new Error(j.eroare);
  return j;
}
function element(tip, text, clasa) { const e = document.createElement(tip); e.textContent = text; if (clasa) e.className = clasa; return e; }
function buton(text, date) {
  const b = element('button', text); b.type = 'button';
  b.addEventListener('click', async () => { try { await cere('decizie', date()); await incarca(); } catch (e) { $('stare').textContent = e.message; } });
  return b;
}
async function incarca() {
  const randuri = await cere('lista');
  $('intrare').hidden = true;
  const asteapta = randuri.filter((r) => r.stare === 'asteapta').length;
  $('stare').textContent = asteapta + ' în așteptare, ' + (randuri.length - asteapta) + ' publicate';
  $('lista').replaceChildren(...randuri.map((r) => {
    const a = document.createElement('article');
    a.append(element('strong', r.local + ' · ' + '★'.repeat(r.stele) + ' · ' + r.nume), element('p', r.text));
    a.append(element('small', (r.stare === 'asteapta' ? 'Așteaptă' : 'Publicat') + ' · ' + r.creat.slice(0, 10)));
    if (r.raportari) a.append(element('p', 'Raportat de ' + r.raportari + ' ori', 'raportat'));
    a.append(document.createElement('br'));
    if (r.stare === 'asteapta' || r.raportari) a.append(buton(r.stare === 'asteapta' ? 'Aprobă' : 'E în regulă', () => ({ id: r.id, decizie: 'aprobat' })));
    a.append(buton(r.stare === 'asteapta' ? 'Respinge textul' : 'Retrage textul', () => ({ id: r.id, decizie: 'respins' })));
    a.append(buton('Șterge cu tot cu stele', () => ({ id: r.id, decizie: 'sterge' })));
    if (r.stare === 'aprobat') {
      const t = document.createElement('textarea'); t.rows = 2; t.value = r.raspuns; t.placeholder = 'Răspunsul localului';
      a.append(t, buton('Salvează răspunsul', () => ({ id: r.id, decizie: 'raspuns', raspuns: t.value })));
    }
    return a;
  }));
}
$('intrare').addEventListener('submit', async (e) => {
  e.preventDefault(); cheie = $('cheie').value;
  try { await incarca(); } catch (err) { $('stare').textContent = err.message; }
});
</script></body></html>`;
