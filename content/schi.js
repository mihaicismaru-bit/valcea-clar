// Ghidul de schi: citește schi.json și arată doar ce e încă valabil. Ce a expirat nu apare.
(() => {
  const pagina = document.querySelector('[data-schi]');
  if (!pagina) return;
  const acasa = 'acasa' in pagina.dataset; // caseta de pe prima pagină
  const statiuni = acasa ? [] : JSON.parse(pagina.querySelector('.schi-config').textContent);
  const ORA = 36e5;
  const acum = Date.now();
  // „2026-12-27T10:31”, ora României: se compară ca text cu datele fără fus de la ANM și CNAIR
  const local = (d) => new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Bucharest', dateStyle: 'short', timeStyle: 'short' }).format(d).replace(' ', 'T');
  const acumLocal = local(new Date());
  const azi = acumLocal.slice(0, 10);
  const zileDeLa = (zi) => Math.round((Date.parse(azi) - Date.parse(zi)) / 864e5);
  const zi = (data, optiuni = { day: 'numeric', month: 'long' }) => new Date(`${data}T12:00:00Z`).toLocaleDateString('ro-RO', { ...optiuni, timeZone: 'UTC' });
  const moment = (la) => {
    const text = local(new Date(la));
    const zile = zileDeLa(text.slice(0, 10));
    return `${zile === 0 ? 'azi' : zile === 1 ? 'ieri' : zi(text.slice(0, 10))} la ${text.slice(11)}`;
  };
  const interval = (z) => `${z.min}…${z.max} °C`.replaceAll('-', '−');
  const cifra = (n) => String(n).replace('.', ',').replace('-', '−');
  const cate = (n, unu, multe) => (n === 1 ? `o ${unu}` : `${n}${n % 100 > 19 || (n && n % 100 === 0) ? ' de' : ''} ${multe}`);

  // zile cu alt program la Transalpina, anunțate de operator pe Facebook; fișierul lui le ignoră
  const PROGRAM_SPECIAL = {
    zile: { '2026-12-31': '09:00 – 14:00', '2027-01-01': '10:00 – 16:30' },
    sursa: 'https://www.facebook.com/fagia.vl/',
  };
  const programAzi = PROGRAM_SPECIAL.zile[azi];

  function el(tip, continut, clasa) {
    const e = document.createElement(tip);
    if (clasa) e.className = clasa;
    e.append(...[continut ?? ''].flat());
    return e;
  }
  const mic = (text) => el('p', text, 'ghid-mic');
  function link(url, text) {
    const a = el('a', text);
    a.href = /^https?:\/\//.test(url) ? url : '#';
    a.rel = 'nofollow noopener';
    return a;
  }
  function tabel(cap, randuri) {
    const t = el('table');
    if (cap) t.append(el('thead', el('tr', cap.map((c) => { const th = el('th', c); th.scope = 'col'; return th; }))));
    t.append(el('tbody', randuri.map((r) => el('tr', r.map((c, i) => { const x = el(i ? 'td' : 'th', c); if (!i) x.scope = 'row'; return x; })))));
    return el('div', t, 'schi-tabel');
  }

  // camerele: nimic nu se încarcă până nu apasă cititorul
  pagina.addEventListener('click', (e) => {
    const buton = e.target.closest('[data-camera]');
    if (!buton) return;
    const loc = pagina.querySelector('.schi-cadru');
    const deschis = buton.getAttribute('aria-expanded') === 'true';
    for (const b of pagina.querySelectorAll('[data-camera]')) b.setAttribute('aria-expanded', 'false');
    loc.replaceChildren();
    if (deschis) return;
    const cadru = el('iframe');
    cadru.src = buton.dataset.camera;
    cadru.title = buton.dataset.titlu;
    cadru.allow = 'autoplay; fullscreen; picture-in-picture';
    cadru.allowFullscreen = true;
    loc.append(cadru);
    buton.setAttribute('aria-expanded', 'true');
  });
  document.addEventListener('visibilitychange', () => {
    if (!acasa && !document.hidden && Date.now() - acum > ORA) window.location.reload();
  });

  const CER = [[/snow/, 'ninsoare'], [/sleet/, 'lapoviță'], [/rain/, 'ploaie'], [/clearsky/, 'senin'], [/fair/, 'mai mult senin'],
    [/partlycloudy/, 'parțial noros'], [/cloudy/, 'noros'], [/fog/, 'ceață']];
  const cer = (z) => {
    if (z.mm >= 0.2 && z.cad.length === 1 && z.cad[0] === 'ninsoare') return `ninge, cam ${z.mm < 1 ? 'sub 1' : Math.round(z.mm)} cm`.replace('cam sub', 'sub');
    if (z.mm >= 0.2 && z.cad.length) return `${z.cad.join(' și ')}, ${cifra(z.mm)} mm`;
    return (CER.find(([r]) => r.test(z.cer)) || [0, ''])[1];
  };

  fetch(pagina.dataset.schi, { cache: 'no-cache' }).then((r) => {
    if (!r.ok) throw new Error(r.status);
    return r.json();
  }).then((date) => {
    // o parte e bună doar dacă a fost citită în ultimele `ore`
    const parte = (nume, ore) => (date[nume] && acum - Date.parse(date[nume].la) <= ore * ORA ? date[nume].date : null);
    const citita = (nume) => moment(date[nume].la);
    const loc = (nume) => pagina.querySelector(`[data-parte="${nume}"]`);

    const telefoane = date.telefoane || {};
    for (const a of pagina.querySelectorAll('[data-telefon]')) {
      a.hidden = !(acum - Date.parse(telefoane[a.dataset.telefon]) <= 45 * 24 * ORA);
    }

    // camerele care nu transmiteau la ultima citire rămân ascunse, ca să nu arătăm o imagine veche
    const camere = [...pagina.querySelectorAll('[data-verificata]')];
    for (const c of camere) c.hidden = !(parte(c.dataset.verificata, 26) || {})[c.dataset.camera || c.href];
    const grup = pagina.querySelector('.schi-camere-linkuri');
    if (grup) grup.hidden = !grup.querySelector('a:not([hidden])');
    if (camere.length) {
      const oprite = camere.filter((c) => c.hidden).length;
      pagina.querySelector('.schi-camere-stare').textContent = oprite === camere.length ? 'Nicio cameră verificată nu transmite acum. Încearcă pe site-ul de mai jos.'
        : oprite === 1 ? 'Lipsește o cameră care nu transmitea la ultima verificare.' : oprite ? `Lipsesc ${oprite} camere care nu transmiteau la ultima verificare.` : '';
    }

    const operator = parte('transalpina', 36);
    // lista pârtiilor are data ei, pusă de operator
    const vechime = operator ? zileDeLa(operator.actualizat) : Infinity;
    const stare = vechime <= 14 ? operator : null;
    const pretTransalpina = parte('transalpina', 7 * 24);
    const pretRanca = parte('ranca_tarife', 7 * 24);
    const echipament = { transalpina: parte('transalpina_echipament', 7 * 24), ranca: parte('ranca_echipament', 7 * 24) };
    const SET = 'Schiuri, clăpari și bețe';
    const deschise = (lista) => lista.filter((p) => p.deschisa).length;
    const lei = (n) => (n ? `${n} lei` : '');

    // --- avertizări ---
    const alerte = pagina.querySelector('.schi-alerte');
    for (const a of parte('avertizari', 24) || []) {
      if (a.pana && a.pana.replace(' ', 'T') < acumLocal) continue;
      const judete = a.judete.map((j) => ({ VL: 'Vâlcea', GJ: 'Gorj' }[j])).join(' și ');
      const cutie = el('div', [
        el('strong', a.culoare ? `Cod ${a.culoare}${a.munte ? ' la munte' : ''}${judete ? `${a.munte ? ',' : ''} în ${judete}` : ''}` : 'Avertizare meteo în vigoare'),
        el('p', [[a.text, a.interval].filter(Boolean).join('. '), a.text || a.interval ? '. ' : '', link('https://www.meteoromania.ro/', 'Citește la ANM')]),
      ], 'schi-alerta');
      cutie.dataset.culoare = a.culoare;
      alerte.append(cutie);
    }

    // --- drumuri ---
    function drumuri(id) {
      const lista = parte('drumuri', 26);
      const cale = loc('drumuri');
      if (!lista) {
        cale.append(el('p', ['Nu avem date recente. ', link('https://dispecerat.andnet.ro/', 'Vezi la CNAIR'), '.']));
        return;
      }
      const pentru = { transalpina: ['DN7', 'DN7A', 'DN67C'], ranca: ['DN67', 'DN67C'] }[id];
      const bune = lista.filter((d) => (!pentru || pentru.includes(d.drum)) && !(d.pana && d.pana.replace(' ', 'T') < acumLocal));
      const frumos = (t) => t.replace(/\s*\((VL|GJ|SB|AB)\)/g, '').toLowerCase().replace(/(^|[\s-])\p{L}/gu, (l) => l.toUpperCase())
        .replace('Ranca', 'Rânca').replace('Obarsia', 'Obârșia').replace(/ De /g, ' de ').replace(' - ', ' și ').replace('Oltet', 'Olteț');
      const randuri = bune.map((d) => {
        const inchis = d.stare === 'închis';
        // cauza de la CNAIR e lungă când e anunțul întreg; îl lăsăm la ei
        const cauza = d.cauza.length <= 120 ? d.cauza.replace('teren activa', 'teren activă') : '';
        return el('li', [
          el('strong', `${d.drum} ${d.stare}`), ` ${d.intre.includes(' - ') ? 'între' : 'la'} ${frumos(d.intre)}, km ${d.de_la}–${d.pana_la}. ${cauza}`.trimEnd(),
          inchis && d.pana ? ` Termen anunțat: ${zi(d.pana.slice(0, 10), { day: 'numeric', month: 'long', year: 'numeric' })}.` : '',
        ], inchis ? 'schi-inchis' : '');
      });
      if (randuri.length) cale.append(el('ul', randuri, 'schi-drumuri'));
      const anuntate = new Set(bune.map((d) => d.drum));
      const libere = [['DN7A', 'spre Transalpina'], ['DN67C', 'spre Rânca']]
        .filter(([d]) => (!pentru || pentru.includes(d)) && !anuntate.has(d)).map(([d, unde]) => `${d} ${unde}`);
      if (libere.length) cale.append(el('p', `CNAIR nu anunță probleme pe ${libere.join(' și ')}.`));
      cale.append(mic(['Citit ', citita('drumuri'), ' la ', link('https://dispecerat.andnet.ro/', 'dispeceratul CNAIR'), '. Starea se poate schimba repede când ninge. Informații la telefon: 021 9360.']));
    }

    // --- zăpadă ---
    function zapada() {
      const cale = loc('zapada');
      const statie = (parte('statii', 26) || {}).PARANG;
      cale.append(el('p', 'Operatorii nu publică grosimea stratului de pe pârtii, așa că nu o scriem nici noi. Cel mai sigur te uiți pe camere.'));
      if (statie && statie.zapada && acum - Date.parse(statie.la) <= 26 * ORA) {
        const text = /discontinuu/i.test(statie.zapada) ? 'zăpadă doar pe alocuri' : `${statie.zapada.replace(/\s*cm$/, '')} cm de zăpadă`;
        cale.append(el('p', [`Cea mai apropiată măsurătoare e la stația meteo Parâng, la 1.548 m: `, el('strong', text), ` (${moment(statie.la)}).`]));
      }
      const a = parte('avalanse', 7 * 24);
      if (a && Date.parse(a.pana) > acum) {
        const riscuri = a.riscuri.map((r) => `${r.risc} ${r.unde}`);
        cale.append(el('p', ['Risc de avalanșă în masivul Parâng, în afara pârtiilor: ', el('strong', riscuri.join(', ')),
          `. Valabil până ${zi(local(new Date(a.pana)).slice(0, 10))}, `, link('https://www.meteoromania.ro/Upload-Produse/nivologie/nivologie.pdf', 'buletinul ANM'), '.']));
      }
    }

    const prognozaAzi = (id) => (parte(`prognoza_${id}_sus`, 24) || []).find((z) => z.zi === azi);

    function comparatie() {
      const [t, r] = statiuni;
      const total = { transalpina: pretTransalpina && { skipass: pretTransalpina.abonamente[0].adult, parcare: pretTransalpina.parcare || 0 },
        ranca: pretRanca && { skipass: pretRanca.abonamente[0].adult, parcare: 0 } };
      const set = (id) => echipament[id] && echipament[id].preturi.find((p) => p.nume === SET)?.adult;
      const zua = (id) => (total[id] && set(id) ? `${total[id].skipass + set(id) + total[id].parcare} lei` : '');
      const vremea = (s) => {
        const z = prognozaAzi(s.id);
        return z ? `${interval(z)}, ${cer(z)}, vânt ${z.vant} km/h` : '';
      };
      const randuri = [
        ['Pârtii deschise', stare ? [`${deschise(stare.partii)} din ${stare.partii.length}`, el('small', `lista din ${zi(stare.actualizat)}`)] : '',
          ['Operatorul nu publică', el('small', 'vezi pe cameră sau sună')]],
        ['Azi sus', vremea(t), vremea(r)],
        ['Instalațiile merg', programAzi ? [programAzi, el('small', `doar azi, ${zi(azi)}`)] : operator ? operator.program.instalatii : '', pretRanca ? '09:00 – 18:00' : ''],
        ['Skipass, 1 zi, adult', total.transalpina ? lei(total.transalpina.skipass) : '', total.ranca ? lei(total.ranca.skipass) : ''],
        ['Schiuri, clăpari, bețe', lei(set('transalpina')), lei(set('ranca'))],
        ['Parcare', pretTransalpina ? lei(pretTransalpina.parcare) : '', 'fără preț publicat'],
        ['O zi, un adult', zua('transalpina'), zua('ranca')],
      ];
      const corp = pagina.querySelector('.schi-comparatie tbody');
      for (const [nume, ...valori] of randuri) {
        if (valori.every((v) => !v)) continue;
        const cap = el('th', nume);
        cap.scope = 'row';
        corp.append(el('tr', [cap, ...valori.map((v) => el('td', v || 'fără date'))], nume === 'O zi, un adult' ? 'schi-total' : ''));
      }
      const nota = pagina.querySelector('.schi-nota-cost');
      nota.textContent = `O zi înseamnă skipass, echipament închiriat fără cască și parcare, unde are preț publicat.${pretRanca?.modificat ? ` Prețurile de la Rânca sunt neschimbate pe site-ul lor din ${zi(pretRanca.modificat, { day: 'numeric', month: 'long', year: 'numeric' })}, deci întreabă înainte.` : ''}`;
      nota.hidden = !zua('transalpina') && !zua('ranca');
    }

    function partie(s) {
      const cale = loc('partie');
      if (s.id !== 'transalpina') {
        cale.append(el('p', 'Operatorul de la Rânca nu publică ce pârtii sunt deschise. Uită-te pe camere sau sună la Ski Rânca înainte să pleci.'));
        if (pretRanca) cale.append(el('p', 'Program obișnuit: 09:00–18:00, în funcție de vreme. O zi pe săptămână instalațiile sunt oprite pentru revizie, iar operatorul nu spune care.'));
        return;
      }
      const speciale = Object.entries(PROGRAM_SPECIAL.zile).filter(([z]) => z >= azi);
      if (speciale.length) {
        const ultima = new Date(`${speciale.at(-1)[0]}T12:00:00Z`);
        ultima.setUTCDate(ultima.getUTCDate() + 1);
        cale.append(el('p', [el('strong', 'Program de sărbători: '),
          speciale.map(([z, ore]) => `${z === azi ? 'azi, ' : ''}${zi(z)}, ${ore}`).join('; '),
          `. Din ${zi(ultima.toISOString().slice(0, 10))}, program normal, 09:00 – 16:30. `, link(PROGRAM_SPECIAL.sursa, 'Anunțul operatorului'), '.'], 'schi-atentie'));
      }
      if (!stare) {
        cale.append(el('p', ['Lista pârtiilor nu a mai fost actualizată de curând. ', link('https://transalpinaski.ro/', 'Vezi la operator'), '.']));
        return;
      }
      cale.append(el('p', [el('strong', `${cate(deschise(stare.partii), 'pârtie deschisă', 'pârtii deschise')} din ${stare.partii.length}`),
        ` și ${cate(deschise(stare.instalatii), 'instalație pornită', 'instalații pornite')} din ${stare.instalatii.length}.`]));
      if (vechime > 3) {
        cale.append(el('p', `Operatorul a actualizat lista ultima dată pe ${zi(stare.actualizat)}, acum ${cate(vechime, 'zi', 'zile')}. Între timp se poate să se fi schimbat, verifică pe camere.`, 'schi-atentie'));
      }
      const semn = (p) => el('span', p.deschisa ? 'Deschisă' : 'Închisă', p.deschisa ? 'schi-da' : 'schi-nu');
      cale.append(tabel(['Pârtie', 'Lungime', 'Dificultate', 'Stare'], stare.partii.map((p) => [p.nume, `${p.lungime.toLocaleString('ro-RO')} m`, p.dificultate, semn(p)])));
      cale.append(tabel(['Instalație', 'Stare'], stare.instalatii.map((p) => [p.nume, semn({ deschisa: p.deschisa })])));
      cale.append(el('p', `${speciale.length ? 'În zilele obișnuite, instalațiile' : 'Instalațiile'} merg între ${stare.program.instalatii}, casa de bilete între ${stare.program.casa}. Când bate vântul tare, telescaunul și telegondola de sus se pot opri.`));
      cale.append(mic(['Date publicate de ', link('https://transalpinaski.ro/', 'operator'), ` pe ${zi(stare.actualizat)}, citite ${citita('transalpina')}.`]));
    }

    function vreme(s) {
      const cale = loc('vreme');
      const statie = (parte('statii', 6) || {})[s.statie];
      if (statie && statie.temperatura !== null && acum - Date.parse(statie.la) <= 6 * ORA) {
        cale.append(el('p', [`Măsurat ${moment(statie.la)} la stația ${s.statie === 'RANCA' ? 'Rânca' : 'Voineasa, în vale'}: `, el('strong', `${cifra(statie.temperatura)} °C`),
          statie.vant === null ? '.' : `, vânt ${statie.vant} km/h.`]));
      }
      const sus = (parte(`prognoza_${s.id}_sus`, 24) || []).filter((z) => z.zi >= azi);
      const jos = Object.fromEntries((parte(`prognoza_${s.id}_jos`, 24) || []).map((z) => [z.zi, z]));
      if (!sus.length) {
        cale.append(el('p', 'Prognoza nu s-a încărcat azi.'));
        return;
      }
      const grade = (z) => (z ? el('span', interval(z), 'schi-grade') : '');
      cale.append(tabel(['Ziua', `Sus, ${s.sus.altitudine.toLocaleString('ro-RO')} m`, `Jos, ${s.jos.altitudine.toLocaleString('ro-RO')} m`, 'Vremea', 'Vânt'],
        sus.map((z) => [z.zi === azi ? 'azi' : zi(z.zi, { weekday: 'short', day: 'numeric' }), grade(z), grade(jos[z.zi]), cer(z), `${z.vant} km/h`])));
      cale.append(mic(`Prognoză MET Norway, citită ${citita(`prognoza_${s.id}_sus`)}. Zăpada nouă e estimată din cantitatea de precipitații, 1 mm cam 1 cm.`));
    }

    function skipass(s) {
      const cale = loc('skipass');
      const p = s.id === 'transalpina' ? pretTransalpina : pretRanca;
      if (!p) {
        cale.append(el('p', ['Nu avem prețuri verificate recent. ', link(s.id === 'transalpina' ? 'https://transalpinaski.ro/#tarife' : 'https://skiranca.ro/tarife/', 'Vezi la operator'), '.']));
        return;
      }
      if (s.id === 'transalpina') {
        cale.append(tabel(['', 'Adult', 'Elev, student', 'Copil 3–12 ani'], p.abonamente.map((a) => [a.nume, lei(a.adult), lei(a.elev) || '–', lei(a.copil) || '–'])));
        cale.append(el('p', [p.puncte.map((x) => `${x.nume}: ${x.adult} lei`).join('. '), '. ',
          p.plimbare.adult ? `Telegondola fără schiuri, urcare și coborâre: ${p.plimbare.adult} lei adult${p.plimbare.copil ? `, ${p.plimbare.copil} lei copil` : ''}. ` : '',
          p.parcare ? `Parcare: ${p.parcare} lei pe zi.` : '']));
        cale.append(mic(['Prețuri de la ', link('https://transalpinaski.ro/#tarife', 'operator'), `, ${p.sezon.toLowerCase()}, citite ${citita('transalpina')}. Reducerile se dau pe baza unui act.`]));
      } else {
        cale.append(tabel(['', 'Preț'], [...p.abonamente, ...p.puncte].map((a) => [a.nume, lei(a.adult)])));
        cale.append(el('p', 'Zilele sunt consecutive. Telescaunul ia 2 puncte, teleschiul 1 punct. Pentru cartelă se lasă o garanție de 10 lei.'));
        cale.append(mic(['Prețuri de la ', link('https://skiranca.ro/tarife/', 'operator'), `, citite ${citita('ranca_tarife')}.${p.modificat ? ` Pagina lor nu a mai fost modificată din ${zi(p.modificat, { day: 'numeric', month: 'long', year: 'numeric' })}, deci întreabă înainte.` : ''}`]));
      }
    }

    function inchirieri(s) {
      const cale = loc('echipament');
      const p = echipament[s.id];
      if (p) {
        const [cine, url] = s.id === 'transalpina' ? ['Robert Rent', 'https://inchirieri-ski-transalpina.ro/preturi'] : ['Ski Rânca', 'https://skiranca.ro/inchiriere-echipamente/'];
        cale.append(tabel(['Pe zi', cine], p.preturi.map((x) => [x.nume, lei(x.adult)])));
        cale.append(mic(['Prețuri de la ', link(url, cine), `, citite ${citita(s.id === 'transalpina' ? 'transalpina_echipament' : 'ranca_echipament')}. La alte centre pot fi altele.`]));
      }
    }

    function mancare(s) {
      if (s.id !== 'transalpina') return;
      const cale = loc('mancare');
      const existente = new Set([...cale.querySelectorAll('h3')].map((x) => x.textContent));
      for (const r of (parte('transalpina', 45 * 24) || { restaurante: [] }).restaurante) {
        if (existente.has(r.nume)) continue;
        const butoane = [];
        if (r.telefon) {
          const suna = el('a', `Sună ${r.telefon.slice(0, 4)} ${r.telefon.slice(4, 7)} ${r.telefon.slice(7)}`, 'ghid-suna');
          suna.href = `tel:+4${r.telefon}`;
          butoane.push(suna);
        }
        if (r.site) butoane.push(link(r.site, 'Site'));
        if (r.harta) butoane.push(link(r.harta, 'Hartă'));
        cale.append(el('article', [el('h3', r.nume), el('p', r.unde || ''), el('div', butoane, 'ghid-actiuni')], 'schi-firma'));
      }
      cale.after(mic(['Restaurantele sunt cele de pe lista ', link('https://transalpinaski.ro/#cazare', 'domeniului schiabil'), '. Sună înainte, mai ales de sărbători.']));
    }

    if (acasa) {
      const randuri = [];
      const rand = (nume, valoare, nota) => randuri.push(el('div', [el('dt', nume), el('dd', [valoare, nota ? el('small', nota) : ''])]));
      const z = prognozaAzi('transalpina');
      if (z) rand('Sus, la 1.974 m', interval(z), `${cer(z)}, vânt ${z.vant} km/h`);
      if (programAzi) rand('Instalațiile merg azi', programAzi, 'program de sărbători');
      if (stare) rand('Pârtii deschise', `${deschise(stare.partii)} din ${stare.partii.length}`, `lista operatorului din ${zi(stare.actualizat)}`);
      const lista = parte('drumuri', 26);
      if (lista) {
        const valabile = lista.filter((d) => !(d.pana && d.pana.replace(' ', 'T') < acumLocal));
        const stari = valabile.filter((d) => d.drum === 'DN7A').map((d) => d.stare);
        const spreRanca = valabile.some((d) => d.drum === 'DN67C' && d.stare === 'închis') ? 'DN67C spre Rânca e închis' : '';
        rand('Drumul, DN7A', stari.includes('închis') ? 'Închis pe un sector' : stari.length ? 'Îngreunat' : 'Fără probleme anunțate', spreRanca || 'potrivit CNAIR');
      }
      if (pretTransalpina) rand('Skipass, o zi', `${pretTransalpina.abonamente[0].adult} lei`, `adult${pretTransalpina.parcare ? `, plus parcare ${pretTransalpina.parcare} lei` : ''}`);
      pagina.querySelector('dl').append(...randuri);
      // o singură oră pentru toată caseta: a celei mai vechi citiri arătate
      const vechi = [z && 'prognoza_transalpina_sus', (stare || pretTransalpina) && 'transalpina', lista && 'drumuri'].filter(Boolean).map((n) => date[n].la).sort()[0];
      pagina.querySelector('.schi-citire').textContent = randuri.length ? `Citit ${moment(vechi)}. Surse: operatorul, MET Norway, CNAIR.` : 'Nu avem date recente. Vezi camerele live.';
      return;
    }

    const s = statiuni.find((x) => x.id === pagina.dataset.statiune);
    if (s) {
      partie(s); vreme(s); skipass(s); inchirieri(s); mancare(s);
    } else comparatie();
    drumuri(s?.id);
    zapada();
    const citire = pagina.querySelector('.schi-citire');
    citire.textContent = date.actualizat ? `Surse citite ${moment(date.actualizat)}.` : '';
    if (![11, 12, 1, 2, 3, 4].includes(Number(azi.slice(5, 7)))) citire.textContent = 'Sezonul de schi s-a încheiat. Reluăm actualizarea în noiembrie.';
  }).catch(() => {
    pagina.querySelector('.schi-citire').textContent = acasa ? 'Datele de azi nu s-au încărcat. Vezi camerele live.' : 'Datele de azi nu s-au încărcat. Reîncarcă pagina peste câteva minute.';
  });
})();
