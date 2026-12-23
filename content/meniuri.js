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
  const ieri = ziua(new Date(Date.now() - 864e5));

  function element(tip, text, clasa) {
    const e = document.createElement(tip);
    if (text) e.textContent = text;
    if (clasa) e.className = clasa;
    return e;
  }
  function card(p) {
    const e = element('article', '', 'meniu-card');
    const cand = new Date(p.la);
    e.append(element('p', p.sursa === 'site' ? 'Pe site, azi' : `Pe Instagram, ${ziua(cand) === azi ? 'azi' : 'ieri'} la ${ora(cand)}`, 'ghid-tip'));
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

  const stare = pagina.querySelector('.meniu-stare');
  fetch(pagina.dataset.meniuri).then((r) => {
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }).then(({ actualizat, postari }) => {
    // fișierul poate fi mai vechi decât azi: rămân doar meniurile de azi și postările de azi și ieri
    const meniuri = postari.filter((p) => p.meniu && ziua(new Date(p.la)) === azi);
    const vazute = new Set();
    const altele = postari.filter((p) => {
      const zi = ziua(new Date(p.la));
      if (p.meniu || (zi !== azi && zi !== ieri) || vazute.has(p.local)) return false;
      return vazute.add(p.local);
    });
    pagina.querySelector('.meniu-azi').append(...meniuri.map(card));
    pagina.querySelector('.meniu-noutati').append(...altele.map(card));
    pagina.querySelector('.meniu-noutati-bloc').hidden = !altele.length;
    const verificat = new Date(actualizat);
    if (ziua(verificat) !== azi) stare.textContent = 'Nu am citit încă publicările de azi. Mai jos sunt restaurantele care au de obicei meniul zilei.';
    else if (meniuri.length) stare.textContent = `Citit azi la ${ora(verificat)}.`;
    else stare.textContent = `Până la ora ${ora(verificat)} niciun restaurant citit de noi nu și-a anunțat meniul de azi. Mai jos sunt cele care îl au de obicei.`;
  }).catch(() => {
    stare.textContent = 'Lista de azi nu s-a încărcat. Mai jos sunt restaurantele care au de obicei meniul zilei.';
  });
})();
