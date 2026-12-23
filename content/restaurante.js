// Ghidul de restaurante: filtrele din listă, notele și comentariile cititorilor.
(() => {
  const ghid = document.querySelector('[data-ghid]');
  if (!ghid) return;
  const { api } = ghid.dataset;
  const fara = (text) => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const cateNote = (n) => (n === 1 ? '1 notă' : n % 100 >= 1 && n % 100 <= 19 ? `${n} note` : `${n} de note`);
  const zecimal = (n) => n.toFixed(1).replace('.', ',');
  const PRAG = 3; // sub trei note, media spune mai mult despre un om decât despre local

  function element(tip, text, clasa) {
    const e = document.createElement(tip);
    if (text) e.textContent = text;
    if (clasa) e.className = clasa;
    return e;
  }
  async function cere(cale, metoda = 'GET', date) {
    const raspuns = await fetch(api + cale, {
      method: metoda,
      ...(date && { body: JSON.stringify(date), headers: { 'content-type': 'application/json' } }),
    });
    const continut = await raspuns.json();
    if (!raspuns.ok) throw new Error(continut.eroare);
    return continut;
  }

  function lista() {
    const formular = ghid.querySelector('.ghid-filtre');
    const cutie = ghid.querySelector('.ghid-lista');
    const carduri = [...cutie.children];
    const ordine = ghid.querySelector('.ghid-ordine');
    const ales = { localitate: '', tip: '' };
    const cunoscute = new Set([...formular.querySelectorAll('[data-filtru=localitate]')].map((b) => b.dataset.valoare));
    let note = {};

    function arata() {
      const cautat = fara(formular.nume.value.trim());
      let vizibile = 0;
      for (const card of carduri) {
        const { localitate, tipuri, nume } = card.dataset;
        const potrivit = (!ales.localitate || localitate === ales.localitate
            || (ales.localitate === '*' && !cunoscute.has(localitate)))
          && (!ales.tip || tipuri.split(' ').includes(ales.tip))
          && (!cautat || fara(nume).includes(cautat));
        card.hidden = !potrivit;
        vizibile += potrivit;
      }
      ghid.querySelector('.ghid-numar').textContent = vizibile === 1 ? '1 local'
        : `${vizibile} ${vizibile % 100 >= 1 && vizibile % 100 <= 19 ? '' : vizibile ? 'de ' : ''}localuri`;
      ghid.querySelector('.ghid-gol').hidden = vizibile > 0;
    }
    function ordoneaza() {
      const dupa = ordine.querySelector('select').value;
      const nota = (c) => note[c.dataset.id] ?? { medie: 0, numar: 0 };
      const scurt = (c) => c.dataset.nume.replace(/^restaurant(ul)? /i, '');
      const randuri = [...carduri];
      if (dupa === 'nume') randuri.sort((a, b) => scurt(a).localeCompare(scurt(b), 'ro'));
      if (dupa === 'numar') randuri.sort((a, b) => nota(b).numar - nota(a).numar);
      if (dupa === 'nota') {
        const m = (c) => (nota(c).numar >= PRAG ? nota(c).medie : 0);
        randuri.sort((a, b) => m(b) - m(a) || nota(b).numar - nota(a).numar);
      }
      cutie.append(...randuri);
    }

    formular.hidden = false;
    formular.addEventListener('submit', (e) => e.preventDefault());
    formular.addEventListener('input', arata);
    formular.addEventListener('click', (e) => {
      const buton = e.target.closest('[data-filtru]');
      if (!buton) return;
      ales[buton.dataset.filtru] = buton.dataset.valoare;
      for (const b of formular.querySelectorAll(`[data-filtru=${buton.dataset.filtru}]`)) {
        b.setAttribute('aria-pressed', String(b === buton));
      }
      arata();
    });
    ordine.addEventListener('change', ordoneaza);
    arata();
    if (!api) return;
    cere('/note').then((primite) => {
      note = primite;
      ordine.hidden = false;
      for (const card of carduri) {
        const n = note[card.dataset.id];
        const rand = card.querySelector('.ghid-nota');
        rand.hidden = false;
        if (n?.numar >= PRAG) {
          rand.append(element('b', `★ ${zecimal(n.medie)}`), ` (${cateNote(n.numar)})`);
        } else {
          rand.textContent = n ? `${cateNote(n.numar)}, media apare de la ${PRAG}` : 'Fără note încă';
        }
      }
    }).catch(() => {}); // fără note, lista rămâne întreagă
  }

  function dispozitiv() {
    let cod = localStorage.getItem('ghid-dispozitiv');
    if (!cod) {
      cod = [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('');
      localStorage.setItem('ghid-dispozitiv', cod);
    }
    return cod;
  }

  function local() {
    const cale = `/local/${ghid.dataset.id}`;
    const formular = ghid.querySelector('.ghid-formular');
    const stare = formular.querySelector('.ghid-raspuns');
    const trimite = formular.querySelector('[type=submit]');
    let cheie;
    let verificare;

    function arata(date) {
      cheie = date.cheie_turnstile;
      const rezumat = ghid.querySelector('.ghid-rezumat');
      rezumat.replaceChildren();
      if (date.numar < PRAG) {
        rezumat.append(element('p', date.numar
          ? `${cateNote(date.numar)} până acum. Media apare de la ${PRAG} note.`
          : 'Nicio notă încă. Prima poate fi a ta.'));
      } else {
        const medie = element('p', '', 'ghid-medie');
        medie.append(element('b', zecimal(date.medie)), ` din 5, ${cateNote(date.numar)}`);
        const bare = element('ul', '', 'ghid-bare');
        for (let s = 5; s >= 1; s -= 1) {
          const n = date.distributie[s - 1];
          const rand = element('li');
          const bara = element('span', '', 'ghid-bara');
          bara.style.setProperty('--plin', `${(n / date.numar) * 100}%`);
          rand.append(element('span', `${s} ★`), bara, element('span', String(n)));
          bare.append(rand);
        }
        rezumat.append(medie, bare);
      }
      ghid.querySelector('.ghid-comentarii').replaceChildren(...date.comentarii.map((c) => {
        const bloc = element('article');
        const antet = element('p', '', 'ghid-autor');
        const stele = element('span', '★'.repeat(c.stele) + '☆'.repeat(5 - c.stele));
        stele.setAttribute('role', 'img');
        stele.setAttribute('aria-label', `${c.stele} din 5 stele`);
        antet.append(stele, ' ', element('b', c.nume), ` · ${c.data.split('-').reverse().join('.')}`);
        bloc.append(antet, element('p', c.text));
        if (c.raspuns) bloc.append(element('p', `Răspunsul localului: ${c.raspuns}`, 'ghid-replica'));
        const raport = element('button', 'Raportează', 'ghid-raport');
        raport.type = 'button';
        raport.addEventListener('click', async () => {
          raport.disabled = true;
          try {
            await cere(`/raporteaza/${c.id}`, 'POST');
            raport.textContent = 'Raportat, redacția îl verifică';
          } catch {
            raport.disabled = false;
          }
        });
        bloc.append(raport);
        return bloc;
      }));
    }

    // Verificarea anti-robot se încarcă abia când cineva chiar vrea să lase o notă.
    function pregatesteVerificarea() {
      if (verificare !== undefined) return;
      verificare = null;
      const script = document.createElement('script');
      script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit';
      script.onload = () => {
        verificare = window.turnstile.render(formular.querySelector('.ghid-om'), { sitekey: cheie, language: 'ro' });
      };
      script.onerror = () => {
        verificare = undefined;
        stare.textContent = 'Verificarea anti-robot nu s-a încărcat. Dezactivează blocarea reclamelor pentru această pagină.';
      };
      document.head.append(script);
    }
    formular.addEventListener('focusin', pregatesteVerificarea);
    formular.addEventListener('change', pregatesteVerificarea);

    formular.addEventListener('submit', async (e) => {
      e.preventDefault();
      const camp = formular.elements;
      if (camp.text.value.trim() && !camp.nume.value.trim()) {
        stare.textContent = 'Scrie un nume sau o poreclă lângă comentariu.';
        camp.nume.focus();
        return;
      }
      const jeton = verificare && window.turnstile.getResponse(verificare);
      if (!jeton) {
        stare.textContent = 'Așteaptă o clipă verificarea anti-robot, apoi trimite din nou.';
        return;
      }
      trimite.disabled = true;
      stare.textContent = 'Se trimite…';
      try {
        const rezultat = await cere(cale, 'POST', {
          stele: Number(camp.stele.value), text: camp.text.value, nume: camp.nume.value,
          dispozitiv: dispozitiv(), turnstile: jeton,
        });
        stare.textContent = rezultat.in_asteptare
          ? 'Mulțumim! Nota a fost înregistrată. Comentariul apare după ce îl citește redacția.'
          : 'Mulțumim! Nota a fost înregistrată.';
        const sterge = element('button', 'Șterge nota mea', 'ghid-raport');
        sterge.type = 'button';
        sterge.addEventListener('click', async () => {
          try {
            await cere(cale, 'DELETE', { dispozitiv: dispozitiv() });
            stare.textContent = 'Nota ta a fost ștearsă.';
            arata(await cere(cale));
          } catch (eroare) {
            stare.textContent = eroare.message;
          }
        });
        stare.append(' ', sterge);
        arata(await cere(cale));
      } catch (eroare) {
        stare.textContent = eroare.message;
      } finally {
        trimite.disabled = false;
        window.turnstile.reset(verificare);
      }
    });

    cere(cale).then((date) => {
      arata(date);
      ghid.hidden = false;
    }).catch(() => {}); // dacă serviciul nu răspunde, rămâne fișa localului
  }

  if (ghid.dataset.ghid === 'lista') lista(); else local();
})();
