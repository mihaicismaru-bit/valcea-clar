// Ghidurile „Unde ieșim” (restaurante, săli de fitness): filtrele din listă, notele și comentariile cititorilor.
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
    const PAGINA = 20;
    const formular = ghid.querySelector('.ghid-filtre');
    const cutie = ghid.querySelector('.ghid-lista');
    const carduri = [...cutie.children];
    const ordine = ghid.querySelector('.ghid-ordine');
    const inca = ghid.querySelector('.ghid-inca');
    const mesaj = ghid.querySelector('.ghid-mesaj');
    const aproape = ghid.querySelector('.ghid-aproape');
    const comuta = ghid.querySelector('.ghid-comuta');
    const deschis = ghid.querySelector('.ghid-deschis'); // doar la săli, unde știm programul
    const { unu = 'local', multe = 'localuri' } = ghid.dataset;
    const locHarta = ghid.querySelector('.ghid-harta');
    const texte = new Map(carduri.map((c) => [c, fara(c.textContent)]));
    const ales = { loc: '', tip: '' };
    const cunoscute = new Set([...formular.querySelectorAll('[data-filtru=loc]')].map((b) => b.dataset.valoare));
    let limita = history.state?.limita ?? PAGINA;
    let gasite = carduri;
    let note = {};
    let harta;

    const numar = (n) => (n === 1 ? `1 ${unu}` : `${n} ${n === 0 || (n % 100 >= 1 && n % 100 <= 19) ? '' : 'de '}${multe}`);

    // filtrele stau în adresă, ca lista să poată fi trimisă și regăsită cu butonul Înapoi
    function tineMinte() {
      const adresa = new URL(window.location.href);
      for (const [cheie, valoare] of Object.entries({ ...ales, q: formular.q.value.trim() })) {
        if (valoare) adresa.searchParams.set(cheie, valoare); else adresa.searchParams.delete(cheie);
      }
      history.replaceState({ limita }, '', adresa);
    }
    function arata() {
      const cuvinte = fara(formular.q.value).split(/\s+/).filter(Boolean);
      gasite = [...cutie.children].filter((card) => {
        const { localitate, tipuri } = card.dataset;
        return (!ales.loc || localitate === ales.loc || (ales.loc === '*' && !cunoscute.has(localitate)))
          && (!ales.tip || tipuri.split(' ').includes(ales.tip))
          && (deschis?.getAttribute('aria-pressed') !== 'true' || 'deschis' in card.dataset)
          && cuvinte.every((c) => texte.get(card).includes(c));
      });
      const vizibile = new Set(gasite.slice(0, limita));
      for (const card of carduri) card.hidden = !vizibile.has(card);
      for (const b of formular.querySelectorAll('[data-filtru]')) {
        b.setAttribute('aria-pressed', String(ales[b.dataset.filtru] === b.dataset.valoare));
      }
      const peHarta = !locHarta.hidden;
      const rest = gasite.length - vizibile.size;
      ghid.querySelector('.ghid-numar').textContent = numar(gasite.length);
      ghid.querySelector('.ghid-gol').hidden = gasite.length > 0;
      cutie.hidden = peHarta;
      inca.hidden = peHarta || rest <= 0;
      inca.textContent = `Arată încă ${Math.min(rest, PAGINA)} din ${rest}`;
      if (peHarta) harta?.(gasite);
    }
    function schimba() {
      limita = PAGINA;
      arata();
      tineMinte();
    }
    function ordoneaza() {
      const dupa = ordine.querySelector('select').value;
      const nota = (c) => note[c.dataset.id] ?? { medie: 0, numar: 0 };
      const scurt = (c) => c.dataset.nume.replace(/^restaurant(ul)? /i, '');
      const randuri = [...carduri];
      const pret = (c) => Number(c.dataset.pret) || Infinity;
      if (dupa === 'pret') randuri.sort((a, b) => (pret(a) === pret(b) ? 0 : pret(a) - pret(b)));
      if (dupa === 'nume') randuri.sort((a, b) => scurt(a).localeCompare(scurt(b), 'ro'));
      if (dupa === 'numar') randuri.sort((a, b) => nota(b).numar - nota(a).numar);
      if (dupa === 'nota') {
        const m = (c) => (nota(c).numar >= PRAG ? nota(c).medie : 0);
        randuri.sort((a, b) => m(b) - m(a) || nota(b).numar - nota(a).numar);
      }
      cutie.append(...randuri);
      schimba();
    }
    function spune(text) {
      mesaj.textContent = text;
      mesaj.hidden = !text;
    }

    // Poziția rămâne în telefon: distanțele se calculează aici și nu pleacă nicăieri.
    function kilometri(card, eu) {
      if (!card.dataset.lat) return Infinity;
      const rad = Math.PI / 180;
      const lat = Number(card.dataset.lat);
      const x = (Number(card.dataset.lon) - eu.longitude) * rad * Math.cos(((lat + eu.latitude) / 2) * rad);
      return 6371 * Math.hypot(x, (lat - eu.latitude) * rad);
    }
    const distanta = (km) => (km < 0.95 ? `la ${Math.max(50, Math.round(km * 100) * 10)} m`
      : `la ${km < 10 ? zecimal(km) : Math.round(km)} km`);
    function faraDistante() {
      aproape.setAttribute('aria-pressed', 'false');
      for (const d of cutie.querySelectorAll('.ghid-distanta')) d.remove();
    }
    aproape.addEventListener('click', () => {
      if (aproape.getAttribute('aria-pressed') === 'true') {
        faraDistante();
        ordoneaza();
        return;
      }
      if (!navigator.geolocation) {
        spune('Browserul tău nu poate afla poziția. Alege localitatea din listă.');
        return;
      }
      spune('Aflu unde ești.');
      navigator.geolocation.getCurrentPosition(({ coords }) => {
        spune('');
        faraDistante();
        aproape.setAttribute('aria-pressed', 'true');
        const km = new Map(carduri.map((c) => [c, kilometri(c, coords)]));
        cutie.append(...[...carduri].sort((a, b) => (km.get(a) < km.get(b) ? -1 : 1)));
        for (const [card, k] of km) {
          if (k < Infinity) card.querySelector('.ghid-tip').append(element('span', `, ${distanta(k)}`, 'ghid-distanta'));
        }
        schimba();
      }, () => spune('Nu am primit poziția. Permite accesul la locație sau alege localitatea din listă.'),
      { timeout: 10000, maximumAge: 300000 });
    });

    // Biblioteca și harta OpenStreetMap se încarcă doar când apasă cititorul.
    async function pregatesteHarta() {
      const stil = element('link');
      stil.rel = 'stylesheet';
      stil.href = `${ghid.dataset.leaflet}leaflet.css`;
      const script = element('script');
      script.src = `${ghid.dataset.leaflet}leaflet.js`;
      await Promise.all([stil, script].map((e) => new Promise((gata, eroare) => {
        e.addEventListener('load', gata);
        e.addEventListener('error', eroare);
        document.head.append(e);
      })));
      const { L } = window;
      const plan = L.map(locHarta, { scrollWheelZoom: false });
      L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19, attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
      }).addTo(plan);
      const puncte = L.layerGroup().addTo(plan);
      return (localuri) => {
        puncte.clearLayers();
        const cuPozitie = localuri.filter((c) => c.dataset.lat);
        for (const c of cuPozitie) {
          const fisa = element('div', '', 'ghid-bula');
          const legatura = element('a', c.dataset.nume);
          legatura.href = c.querySelector('h2 a').href;
          fisa.append(legatura, element('p', c.querySelector('.ghid-tip').textContent), element('p', c.querySelector('.ghid-adresa').textContent));
          const suna = c.querySelector('.ghid-suna');
          if (suna) fisa.append(suna.cloneNode(true));
          L.circleMarker([c.dataset.lat, c.dataset.lon], { radius: 10, color: '#fff', weight: 2, fillColor: '#8b2130', fillOpacity: 1 })
            .bindPopup(fisa).addTo(puncte);
        }
        plan.invalidateSize();
        // cu „Aproape de mine” pornit, harta arată întâi cele mai apropiate localuri
        const incadrate = aproape.getAttribute('aria-pressed') === 'true' ? cuPozitie.slice(0, 8) : cuPozitie;
        if (incadrate.length) plan.fitBounds(incadrate.map((c) => [c.dataset.lat, c.dataset.lon]), { padding: [30, 30], maxZoom: 16 });
      };
    }
    comuta.addEventListener('click', async () => {
      locHarta.hidden = !locHarta.hidden;
      try {
        if (!locHarta.hidden) harta ??= await pregatesteHarta();
        spune('');
      } catch {
        locHarta.hidden = true;
        spune('Harta nu s-a încărcat. Încearcă din nou peste câteva momente.');
      }
      comuta.setAttribute('aria-pressed', String(!locHarta.hidden));
      arata();
    });

    formular.hidden = false;
    if (ordine.querySelector('[value=pret]')) ordine.hidden = false;
    ghid.querySelector('.ghid-unelte').hidden = false;
    formular.addEventListener('submit', (e) => {
      e.preventDefault();
      formular.q.blur(); // închide tastatura telefonului
    });
    formular.addEventListener('input', schimba);
    formular.addEventListener('click', (e) => {
      const buton = e.target.closest('[data-filtru]');
      if (!buton) return;
      ales[buton.dataset.filtru] = buton.dataset.valoare;
      schimba();
    });
    deschis?.addEventListener('click', () => {
      deschis.setAttribute('aria-pressed', String(deschis.getAttribute('aria-pressed') !== 'true'));
      schimba();
    });
    ghid.querySelector('.ghid-sterge').addEventListener('click', () => {
      deschis?.setAttribute('aria-pressed', 'false');
      Object.assign(ales, { loc: '', tip: '' });
      formular.q.value = '';
      schimba();
    });
    inca.addEventListener('click', () => {
      const urmatorul = gasite[limita];
      limita += PAGINA;
      arata();
      tineMinte();
      urmatorul?.querySelector('h2 a').focus({ preventScroll: true });
    });
    ordine.addEventListener('change', () => {
      faraDistante();
      ordoneaza();
    });

    const cerut = new URLSearchParams(window.location.search);
    formular.q.value = cerut.get('q') ?? '';
    for (const cheie of ['loc', 'tip']) {
      const buton = [...formular.querySelectorAll(`[data-filtru=${cheie}]`)].find((b) => b.dataset.valoare === cerut.get(cheie));
      if (!buton) continue;
      ales[cheie] = buton.dataset.valoare;
      buton.parentElement.scrollLeft = buton.offsetLeft - buton.parentElement.offsetLeft - 14;
    }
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
