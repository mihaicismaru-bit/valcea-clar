// Ghidul sălilor: „Deschis acum”, calculat din programul publicat de sală, ora României.
(() => {
  const ZILE = ['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'];
  const adauga = (data, zile) => new Date(Date.parse(data) + zile * 864e5).toISOString().slice(0, 10);

  // Sărbătorile legale și ajunurile: în zilele astea programul obișnuit nu mai e sigur.
  function speciala(data) {
    if (['01-01', '01-02', '01-06', '01-07', '01-24', '05-01', '06-01', '08-15', '11-30', '12-01', '12-24', '12-25', '12-26', '12-31'].includes(data.slice(5))) return true;
    const an = Number(data.slice(0, 4));
    const d = (19 * (an % 19) + 15) % 30;
    const e = (2 * (an % 4) + 4 * (an % 7) - d + 34) % 7;
    const paste = Date.UTC(an, 2, 22 + d + e + 13); // 13 zile între calendarul iulian și cel gregorian
    return [-2, -1, 0, 1, 49, 50].includes(Math.round((Date.parse(data) - paste) / 864e5));
  }

  // Orele unei zile: „07:00-22:00”, „off” sau null, când sala nu le-a publicat.
  function oreleZilei(program, sarbatori, data) {
    if (sarbatori[data]) return sarbatori[data];
    if (speciala(data)) return null;
    const azi = (new Date(data).getUTCDay() + 6) % 7;
    for (const regula of program.split('; ')) {
      const [, zile, ore] = regula.match(/^(?:([A-Z][\w,-]*) )?(.+)$/);
      const inclusa = !zile || zile.split(',').some((bucata) => {
        const [de, la = de] = bucata.split('-').map((z) => ZILE.indexOf(z));
        return azi >= de && azi <= la;
      });
      if (inclusa) return ore;
    }
    return null;
  }

  function stare(program, sarbatori, data, ora) {
    const azi = oreleZilei(program, sarbatori, data);
    if (!azi) return { text: speciala(data) ? 'Azi e zi de sărbătoare, sala nu și-a publicat programul' : '' };
    if (azi !== 'off') {
      const [deschide, inchide] = azi.split('-');
      if (ora < deschide) return { text: `Închis acum, deschide la ${deschide}` };
      if (ora < inchide) return { deschis: true, text: `Deschis acum, până la ${inchide}` };
    }
    const maine = oreleZilei(program, sarbatori, adauga(data, 1));
    return { text: `${azi === 'off' ? 'Închis azi' : 'Închis acum'}${maine && maine !== 'off' ? `, deschide mâine la ${maine.split('-')[0]}` : ''}` };
  }

  function arata() {
    const [data, ora] = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Europe/Bucharest', dateStyle: 'short', timeStyle: 'short' }).format(new Date()).split(' ');
    for (const sala of document.querySelectorAll('[data-program]')) {
      const { deschis, text } = stare(sala.dataset.program, JSON.parse(sala.dataset.sarbatori), data, ora);
      const rand = sala.querySelector('.sala-stare');
      rand.textContent = text;
      rand.hidden = !text;
      sala.toggleAttribute('data-deschis', Boolean(deschis));
    }
    // pagina poate fi mai veche decât azi: ce a trecut nu mai apare
    for (const e of document.querySelectorAll('[data-pana]')) e.hidden = e.dataset.pana < data;
    for (const e of document.querySelectorAll('[data-ziua]')) e.hidden = e.dataset.ziua < data;
  }
  arata();
  setInterval(arata, 60000);
})();
