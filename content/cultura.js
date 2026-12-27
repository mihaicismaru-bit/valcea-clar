// Ghidul cultural: azi și mâine, filtrele agendei, ziua aleasă la cinema. Orele sunt cele din România.
(() => {
  const ghid = document.querySelector('[data-cultura]');
  if (!ghid) return;
  const formular = ghid.querySelector('.ghid-filtre');
  const ales = {};
  const acum = () => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Bucharest', dateStyle: 'short', timeStyle: 'short' }).format(new Date()).replace(' ', 'T');
  const adauga = (data, zile) => new Date(Date.parse(data) + zile * 864e5).toISOString().slice(0, 10);
  const numar = (n) => {
    const { unu, multe } = ghid.dataset;
    return n === 1 ? `1 ${unu}` : `${n} ${n === 0 || (n % 100 >= 1 && n % 100 <= 19) ? '' : 'de '}${multe}`;
  };

  // prima și ultima zi a perioadei alese
  function perioada(cand, azi) {
    const ziua = new Date(azi).getUTCDay(); // 0 = duminică
    if (cand === 'azi') return [azi, azi];
    if (cand === 'maine') return [adauga(azi, 1), adauga(azi, 1)];
    if (cand === 'weekend') {
      if (ziua === 0) return [azi, azi];
      // weekendul începe vineri seara
      return [ziua === 6 ? azi : adauga(azi, 5 - ziua), adauga(azi, 7 - ziua)];
    }
    return cand ? [azi, adauga(azi, Number(cand))] : ['', '9'];
  }

  function eticheta(start, azi) {
    if (start.slice(0, 10) === azi) return start.slice(11, 13) >= '17' ? 'Diseară' : 'Azi';
    return start.slice(0, 10) === adauga(azi, 1) ? 'Mâine' : '';
  }

  function agenda(moment) {
    const azi = moment.slice(0, 10);
    const [de, la] = perioada(ales.cand, azi);
    let vizibile = 0;
    for (const card of ghid.querySelectorAll('.event-card')) {
      const { start, pana, fel } = card.dataset;
      const zi = start.slice(0, 10);
      card.hidden = pana < moment || (ales.fel && fel !== ales.fel) || zi > la || pana.slice(0, 10) < de;
      if (!card.hidden) vizibile += 1;
    }
    for (const luna of ghid.querySelectorAll('.event-month')) luna.hidden = !luna.querySelector('.event-card:not([hidden])');
    // un fel de evenimente fără nimic în față nu mai are buton
    for (const buton of formular?.querySelectorAll('[data-filtru=fel]') ?? []) {
      const { valoare } = buton.dataset;
      buton.hidden = Boolean(valoare) && valoare !== ales.fel
        && ![...ghid.querySelectorAll('.event-card')].some((card) => card.dataset.fel === valoare && card.dataset.pana >= moment);
    }
    const total = ghid.querySelector('.ghid-numar');
    if (total) total.textContent = numar(vizibile);
    const gol = ghid.querySelector('.ghid-gol');
    if (gol) gol.hidden = vizibile > 0;
  }

  function cinema(moment) {
    for (const card of ghid.querySelectorAll('.event-card')) card.hidden = card.dataset.pana < moment;
    for (const ora of ghid.querySelectorAll('.film-ore [data-pana]')) ora.hidden = ora.dataset.pana < moment;
    for (const rand of ghid.querySelectorAll('.film-ore')) rand.hidden = !rand.querySelector('[data-pana]:not([hidden])');
    const zile = [...ghid.querySelectorAll('.cinema-day')];
    const ramase = zile.filter((zi) => zi.querySelector('[data-pana]:not([hidden])'));
    if (!ramase.some((zi) => zi.dataset.zi === ales.zi)) ales.zi = ramase[0]?.dataset.zi;
    let vizibile = 0;
    for (const film of ghid.querySelectorAll('.film')) {
      film.hidden = !film.querySelector('.film-ore:not([hidden])') || (Boolean(ales.limba) && !film.dataset.limba.includes(ales.limba));
    }
    for (const zi of zile) {
      zi.hidden = zi.dataset.zi !== ales.zi;
      if (!zi.hidden) vizibile += zi.querySelectorAll('.film:not([hidden])').length;
    }
    for (const buton of formular?.querySelectorAll('[data-filtru=zi]') ?? []) {
      const { valoare } = buton.dataset;
      buton.hidden = !ramase.some((zi) => zi.dataset.zi === valoare);
      const nume = eticheta(`${valoare}T12:00`, moment.slice(0, 10));
      buton.dataset.text ??= buton.textContent;
      buton.textContent = nume || buton.dataset.text;
    }
    const gol = ghid.querySelector('.ghid-gol');
    if (gol) gol.hidden = vizibile > 0;
  }

  function arata() {
    const moment = acum();
    if (ghid.dataset.cultura === 'cinema') cinema(moment);
    else if (ghid.dataset.cultura === 'agenda') agenda(moment);
    else for (const card of ghid.querySelectorAll('[data-pana]')) card.hidden = card.dataset.pana < moment;
    for (const e of ghid.querySelectorAll('[data-dupa]')) e.hidden = e.dataset.dupa >= moment;
    for (const semn of ghid.querySelectorAll('.event-cand')) {
      semn.textContent = eticheta(semn.closest('[data-start]').dataset.start, moment.slice(0, 10));
      semn.hidden = !semn.textContent;
    }
    const legatura = ghid.querySelector('.cinema-azi');
    if (legatura) {
      const urmatoarea = legatura.dataset.seanse.split(' ').find((s) => s >= moment);
      legatura.hidden = !urmatoarea;
      if (urmatoarea) {
        const nume = eticheta(urmatoarea, moment.slice(0, 10));
        const span = legatura.querySelector('span');
        span.dataset.text ??= span.textContent;
        span.textContent = nume ? `${nume}, următorul film la ${urmatoarea.slice(11)}. ${span.dataset.text}` : span.dataset.text;
      }
    }
    for (const buton of formular?.querySelectorAll('[data-filtru]') ?? []) {
      buton.setAttribute('aria-pressed', String((ales[buton.dataset.filtru] ?? '') === buton.dataset.valoare));
    }
  }

  // alegerea stă în adresă, ca „teatru în weekend” să poată fi trimis mai departe
  function tineMinte() {
    const adresa = new URL(window.location.href);
    for (const buton of formular.querySelectorAll('[data-filtru]')) {
      const cheie = buton.dataset.filtru;
      if (ales[cheie]) adresa.searchParams.set(cheie, ales[cheie]); else adresa.searchParams.delete(cheie);
    }
    window.history.replaceState(null, '', adresa);
  }

  if (formular) {
    const cerut = new URL(window.location.href).searchParams;
    for (const buton of formular.querySelectorAll('[data-filtru]')) {
      const { filtru, valoare } = buton.dataset;
      if (valoare && cerut.get(filtru) === valoare) ales[filtru] = valoare;
      buton.addEventListener('click', () => { ales[filtru] = valoare; arata(); tineMinte(); });
    }
    formular.addEventListener('submit', (e) => e.preventDefault());
    formular.hidden = false;
  }
  ghid.querySelector('.ghid-sterge')?.addEventListener('click', () => {
    for (const cheie of Object.keys(ales)) delete ales[cheie];
    arata();
    tineMinte();
  });
  arata();
  setInterval(arata, 60000);
})();
