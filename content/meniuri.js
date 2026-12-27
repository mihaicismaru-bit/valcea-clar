// Meniul zilei: postările de azi ale restaurantelor și ferestrele oficiale Facebook / Instagram.
(() => {
  // Nimic de la Meta nu se încarcă până nu apasă cititorul.
  document.addEventListener('click', (e) => {
    const buton = e.target.closest('[data-fereastra]');
    if (!buton) return;
    const loc = buton.closest('.ghid-ferestre, .meniu-card').querySelector('.ghid-fereastra');
    const deschis = buton.getAttribute('aria-expanded') === 'true';
    for (const alt of loc.parentElement.querySelectorAll('[data-fereastra]')) alt.setAttribute('aria-expanded', 'false');
    loc.replaceChildren();
    if (deschis) return;
    const cadru = document.createElement('iframe');
    cadru.src = buton.dataset.fereastra;
    cadru.title = buton.dataset.titlu;
    loc.append(cadru);
    buton.setAttribute('aria-expanded', 'true');
  });

  const pagina = document.querySelector('[data-meniuri]');
  if (!pagina) return;
  const ziua = (data) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Bucharest' }).format(data);
  const ora = (data) => new Intl.DateTimeFormat('ro-RO', { timeZone: 'Europe/Bucharest', hour: '2-digit', minute: '2-digit' }).format(data);
  const azi = ziua(new Date());

  // o filă rămasă deschisă de ieri nu arată meniul de ieri
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && ziua(new Date()) !== azi) window.location.reload();
  });

  function element(tip, text, clasa) {
    const e = document.createElement(tip);
    if (text) e.textContent = text;
    if (clasa) e.className = clasa;
    return e;
  }
  function card(p) {
    const e = element('article', '', 'meniu-card');
    const cand = new Date(p.la);
    e.append(element('p', p.sursa === 'site' ? 'Pe site, azi' : `Pe Instagram, azi la ${ora(cand)}`, 'ghid-tip'));
    const titlu = element('h3');
    const local = element('a', p.nume);
    local.href = `${pagina.dataset.localuri}${encodeURIComponent(p.local)}/`;
    titlu.append(local);
    e.append(titlu);
    if (p.pret) e.append(element('p', p.pret, 'meniu-pret'));
    if (p.text) e.append(element('p', p.sursa === 'site' ? p.text : `„${p.text}”`));
    const actiuni = element('div', '', 'ghid-actiuni');
    if (/^https:\/\/www\.instagram\.com\/(p|reel|tv)\/[\w-]+\/$/.test(p.url)) {
      const vezi = element('button', 'Vezi postarea aici');
      vezi.type = 'button';
      vezi.dataset.fereastra = `${p.url}embed/`;
      vezi.dataset.titlu = `Postarea ${p.nume} de pe Instagram`;
      vezi.setAttribute('aria-expanded', 'false');
      actiuni.append(vezi);
    }
    if (p.url.startsWith('https://')) {
      const sursa = element('a', p.sursa === 'site' ? 'Vezi meniul pe site' : 'Deschide în Instagram');
      sursa.href = p.url;
      sursa.rel = 'nofollow noopener';
      actiuni.append(sursa);
    }
    e.append(actiuni, element('div', '', 'ghid-fereastra'));
    return e;
  }

  // sărbătorile legale: cele cu dată fixă și cele legate de Paștele ortodox
  function sarbatoare(data) {
    if (['01-01', '01-02', '01-06', '01-07', '01-24', '05-01', '06-01', '08-15', '11-30', '12-01', '12-25', '12-26'].includes(data.slice(5))) return true;
    const an = Number(data.slice(0, 4));
    const d = (19 * (an % 19) + 15) % 30;
    const e = (2 * (an % 4) + 4 * (an % 7) - d + 34) % 7;
    const paste = Date.UTC(an, 2, 22 + d + e + 13); // 13 zile între calendarul iulian și cel gregorian
    return [-2, 0, 1, 49, 50].includes(Math.round((Date.parse(data) - paste) / 864e5));
  }
  pagina.querySelector('.meniu-sarbatoare').hidden = !sarbatoare(azi);

  const stare = pagina.querySelector('.meniu-stare');
  fetch(pagina.dataset.meniuri, { cache: 'no-cache' }).then((r) => {
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }).then(({ actualizat, postari, confirmari, publicari = {} }) => {
    // fișierul poate fi mai vechi decât azi: rămâne doar ce s-a publicat azi
    const deAzi = postari.filter((p) => ziua(new Date(p.la)) === azi);
    const meniuri = deAzi.filter((p) => p.meniu);
    const vazute = new Set();
    const altele = deAzi.filter((p) => !p.meniu && !vazute.has(p.local) && vazute.add(p.local));
    // „de obicei” înseamnă găsit cu meniu în ultimele 7 zile
    const prag = ziua(new Date(Date.now() - 7 * 864e5));
    let deObicei = 0;
    for (const rand of pagina.querySelectorAll('.meniu-obicei [data-local]')) {
      const data = confirmari[rand.dataset.local];
      if (!data || data < prag) continue;
      const publicat = publicari[rand.dataset.local];
      const text = rand.querySelector('.ghid-mic');
      if (publicat >= prag) {
        const zi = new Date(`${publicat}T12:00:00Z`).toLocaleDateString('ro-RO', { day: 'numeric', month: 'long', timeZone: 'UTC' });
        text.textContent = publicat === azi ? 'Și-a publicat meniul azi.' : `Și-a publicat ultima dată meniul pe ${zi}.`;
      } else if (text.dataset.platforma) {
        const sursa = element('a', text.dataset.platforma);
        sursa.href = 'https://www.papadream.ro/meniul-zilei';
        sursa.rel = 'nofollow noopener';
        text.replaceChildren('Are meniul zilei pe ', sursa, '. Nu știm dacă îl servește azi.');
      }
      rand.hidden = false;
      deObicei += 1;
    }
    pagina.querySelector('.meniu-obicei').hidden = !deObicei;
    const urmare = deObicei ? ' Mai jos sunt restaurantele care îl au de obicei.' : '';
    pagina.querySelector('.meniu-azi').append(...meniuri.map(card));
    pagina.querySelector('.meniu-noutati').append(...altele.map(card));
    pagina.querySelector('.meniu-noutati-bloc').hidden = !altele.length;
    const verificat = new Date(actualizat);
    if (ziua(verificat) !== azi) stare.textContent = `Nu am citit încă publicările de azi.${urmare}`;
    else if (meniuri.length) stare.textContent = `Ultima citire: azi la ${ora(verificat)}.`;
    else stare.textContent = `Până la ora ${ora(verificat)} niciun restaurant citit de noi nu și-a anunțat meniul de azi.${urmare}`;
  }).catch(() => {
    stare.textContent = 'Lista de azi nu s-a încărcat. Reîncarcă pagina peste câteva minute.';
  });
})();
