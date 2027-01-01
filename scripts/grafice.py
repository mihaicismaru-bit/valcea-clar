"""Graficele din articole: „Din 100 de lei” (din ce e făcută o sumă) și barele comparative.

Câmpul `grafic` al articolului are una dintre trei forme:

- împărțirea unui întreg, desenată ca 100 de monede colorate pe părți:
  {"titlu", "total": 28911390, "parti": [["Primăria", 25800000], …], "unitate": "lei", "nota", "dupa": 4}
- comparație între sume separate, desenată ca bare de la zero:
  {"titlu", "randuri": [["Etichetă", 353.8, "353,8"], …], "nota", "dupa": 3}
- aceeași sumă la mai multe momente, împărțită pe aceleași părți (ex. un preț și cine îl plătește):
  {"titlu", "unitate": "lei", "parti": ["Plătește populația", "Subvenție"], "etape": [["Ianuarie 2026", 603.15,
   [553.15, 50]], …], "nota", "dupa": 2}

Un articol cu mai multe grafice le ține pe celelalte în lista `grafice`, cu aceeași formă. Reelul folosește doar `grafic`.
Părțile trebuie să dea exact totalul, altfel build-ul se oprește. `culori` (opțional) alege culoarea fiecărei părți
după poziția din CULORI, ca același plătitor să aibă aceeași culoare în tot serialul: 0 = bugetul local. Graficul arată cifrele și nu le comentează.
Fără JavaScript, la tipărire sau cu mișcarea redusă, graficul e afișat direct întreg.
"""
from __future__ import annotations

import html
import re
from fractions import Fraction

# Ordine fixă, verificată pentru daltonism pe fundalul site-ului (#f5f2ec): vecinele se disting între ele.
CULORI = ['#b8334a', '#2b7cd0', '#d98e04', '#8a5cc9', '#1f9d6f']
UNITATI = ['lei', 'mii de lei', 'milioane de lei', 'euro', 'mii de euro', 'milioane de euro', 'Gcal', 'MWh']


def _h(v) -> str:
    return html.escape(str(v), quote=True)


def culori(g: dict) -> list[str]:
    return [CULORI[i] for i in g.get('culori') or range(len(g['parti']))]


def masura(g: dict) -> tuple[str, str]:
    """(„Din fiecare 100 de …”, ce urmează după cifra fiecărei părți)."""
    unitate = g.get('unitate', 'lei')
    if 'euro' in unitate:
        return 'euro', ' euro'
    return ('unități de căldură', '%') if unitate in ('Gcal', 'MWh') else ('lei', ' lei')


def numar(v: float, zecimale: int | None = None) -> str:
    """25800000 → 25.800.000; 438.915 → 438,915 (câte zecimale are, cel mult trei)."""
    if zecimale is None:
        s = f'{v:,.3f}'.rstrip('0').rstrip('.')
        if '.' in s and len(s.split('.')[1]) == 1 and v >= 1000:
            s += '0'
    else:
        s = f'{v:,.{zecimale}f}'
    return s.translate(str.maketrans(',.', '.,'))


def suma_text(v: float, unitate: str = 'lei') -> str:
    """Cifra cu unitatea, după regula românească: 19 lei, dar 20 de lei și 7.500.000 de lei."""
    de = 'de ' if v == int(v) and (int(v) % 100 >= 20 or (int(v) % 100 == 0 and v)) else ''
    cifra = numar(v, 2) if unitate in ('lei', 'euro') and v != int(v) else numar(v)
    return f'{cifra} {de}{unitate}'


def probleme_parti(g: dict) -> list[str]:
    parti, erori = g.get('parti') or [], []
    if not 2 <= len(parti) <= len(CULORI):
        erori.append(f'are {len(parti)} părți; trebuie 2–{len(CULORI)}')
    if any(not str(n).strip() for n, _ in parti) or len({n for n, _ in parti}) != len(parti):
        erori.append('părți fără nume sau cu același nume')
    if any(v <= 0 for _, v in parti):
        erori.append('părți cu suma zero sau negativă')
    if len(set(g.get('culori') or range(len(parti)))) != len(parti):
        erori.append('fiecare parte are nevoie de culoarea ei')
    suma = sum(Fraction(str(v)) for _, v in parti)
    if suma != Fraction(str(g.get('total') or 0)):
        erori.append(f'părțile dau {numar(float(suma))}, totalul e {numar(float(g.get("total") or 0))}')
    if g.get('unitate', 'lei') not in UNITATI:
        erori.append(f'unitate necunoscută: {g.get("unitate")}')
    return erori


def probleme_etape(g: dict) -> list[str]:
    erori = []
    for nume, total, valori in g['etape']:
        if len(valori) != len(g['parti']) or any(v < 0 for v in valori):
            erori.append(f'{nume}: câte o valoare pozitivă pentru fiecare parte')
        elif sum(Fraction(str(v)) for v in valori) != Fraction(str(total)):
            erori.append(f'{nume}: părțile nu dau totalul {numar(total, 2)}')
    if not 2 <= len(g['parti']) <= len(CULORI) or len(set(g.get('culori') or range(len(g['parti'])))) != len(g['parti']):
        erori.append('2–5 părți, fiecare cu culoarea ei')
    return erori


def din_o_suta(g: dict) -> list[float]:
    """Câți lei din 100 reprezintă fiecare parte."""
    return [float(Fraction(str(v)) / Fraction(str(g['total'])) * 100) for _, v in g['parti']]


def la_suta_text(v: float) -> str:
    """O zecimală; părțile foarte mici păstrează două, ca să nu apară „0,0”."""
    return 'sub 0,01' if v < .01 else numar(v, 1 if v >= 1 else 2)


def monede(g: dict) -> list[list[tuple[int, float, float]]]:
    """Cele 100 de monede; fiecare e o listă de (partea, de la, până la), cu capetele între 0 și 1."""
    rezultat, inceput = [[] for _ in range(100)], 0.0
    for i, procent in enumerate(din_o_suta(g)):
        sfarsit = 100.0 if i == len(g['parti']) - 1 else inceput + procent
        for m in range(int(inceput), 100):
            a, b = max(inceput, m), min(sfarsit, m + 1)
            if b - a <= 1e-9:
                if m >= sfarsit:
                    break
                continue
            rezultat[m].append((i, a - m, b - m))
        inceput = sfarsit
    return rezultat


def _fundal(moneda, paleta) -> str:
    if len(moneda) == 1:
        return paleta[moneda[0][0]]
    return 'linear-gradient(90deg,' + ','.join(
        f'{paleta[i]} {a * 100:.1f}% {b * 100:.1f}%' for i, a, b in moneda) + ')'


def _nota(g: dict) -> str:
    return f'<figcaption>{_h(g["nota"])}</figcaption>' if g.get('nota') else ''


def _html_parti(g: dict) -> str:
    erori = probleme_parti(g)
    if erori:
        raise ValueError(f'Graficul „{g.get("titlu")}”: {"; ".join(erori)}')
    unitate = g.get('unitate', 'lei')
    suta, dupa_cifra = masura(g)
    paleta = culori(g)
    cerc = ''.join(f'<i style="background:{_fundal(m, paleta)};--n:{k}"></i>' for k, m in enumerate(monede(g)))
    randuri = ''.join(
        f'<div role="row"><span role="rowheader"><b style="background:{paleta[i]}" aria-hidden="true"></b>{_h(nume)}</span>'
        f'<strong role="cell">{la_suta_text(p)}{dupa_cifra}</strong><small role="cell">{_h(suma_text(v, unitate))}</small></div>'
        for i, ((nume, v), p) in enumerate(zip(g['parti'], din_o_suta(g))))
    return (
        f'<figure class="art-grafic art-suta"><h2>{_h(g["titlu"])}</h2>'
        f'<p>Din fiecare 100 de {suta}. Totalul: {_h(suma_text(g["total"], unitate))}.</p>'
        f'<div class="suta"><div class="monede" aria-hidden="true">{cerc}</div>'
        f'<div role="table" aria-label="{_h(g["titlu"])}">{randuri}</div></div>{_nota(g)}</figure>')


def _html_bare(g: dict) -> str:
    maxim = max(valoare for _, valoare, _ in g['randuri'])
    randuri = ''.join(
        f'<div role="row"><span role="rowheader">{_h(eticheta)}</span>'
        f'<i aria-hidden="true"><b style="width:{max(valoare / maxim * 100, .4):.1f}%;--n:{k}"></b></i>'
        f'<span role="cell">{_h(text)}</span></div>' for k, (eticheta, valoare, text) in enumerate(g['randuri']))
    return (f'<figure class="art-grafic"><h2>{_h(g["titlu"])}</h2>'
            f'<div role="table" aria-label="{_h(g["titlu"])}">{randuri}</div>{_nota(g)}</figure>')


def _html_etape(g: dict) -> str:
    erori = probleme_etape(g)
    if erori:
        raise ValueError(f'Graficul „{g.get("titlu")}”: {"; ".join(erori)}')
    paleta, unitate = culori(g), g.get('unitate', 'lei')
    maxim = max(total for _, total, _ in g['etape'])
    buline = [f'<b style="background:{c}" aria-hidden="true"></b>' for c in paleta]
    legenda = ''.join(f'<span>{b}{_h(nume)}</span>' for b, nume in zip(buline, g['parti']))
    randuri = ''.join(
        f'<div role="row"><span role="rowheader">{_h(nume)}</span><strong role="cell">{_h(suma_text(total, unitate))}</strong>'
        f'<i aria-hidden="true" style="--n:{k}">' + ''.join(
            f'<b style="width:{v / maxim * 100:.2f}%;background:{c}"></b>' for v, c in zip(valori, paleta) if v) + '</i>'
        '<small role="cell">' + ''.join(
            f'<span aria-label="{_h(n)}: {_h(suma_text(v, unitate))}">{b}{numar(v, 2)}</span>'
            for n, v, b in zip(g['parti'], valori, buline)) + '</small></div>'
        for k, (nume, total, valori) in enumerate(g['etape']))
    return (f'<figure class="art-grafic art-etape"><h2>{_h(g["titlu"])}</h2><p>{legenda}</p>'
            f'<div role="table" aria-label="{_h(g["titlu"])}">{randuri}</div>{_nota(g)}</figure>')


# Graficul pornește când ajunge pe ecran; clasa „asteapta” o pune doar scriptul, deci fără el totul se vede.
SCRIPT = (
    '<script>(function(){var g=document.querySelectorAll(".art-grafic");'
    'if(!("IntersectionObserver" in window)||matchMedia("(prefers-reduced-motion: reduce)").matches)return;'
    'var o=new IntersectionObserver(function(e){e.forEach(function(x){if(x.isIntersecting){'
    'x.target.classList.replace("asteapta","porneste");o.unobserve(x.target)}})},{threshold:.35});'
    'g.forEach(function(f){f.classList.add("asteapta");o.observe(f)})})()</script>')


def grafic_html(g: dict) -> str:
    if g.get('etape'):
        return _html_etape(g)
    return _html_parti(g) if g.get('parti') else _html_bare(g)


def corp_articol(article: dict) -> str:
    """Paragrafele, cu graficul din `grafic` și cele din lista `grafice`, fiecare după paragraful lui `dupa`."""
    bucati = [f'<p>{_h(p)}</p>' for p in article['paragraphs']]
    grafice = [g for g in [article.get('grafic'), *(article.get('grafice') or [])] if g]
    # De la ultimul spre primul, ca inserarea să nu mute locurile celorlalte; la același paragraf rămâne ordinea scrisă.
    for g in sorted(reversed(grafice), key=lambda g: -g.get('dupa', len(bucati))):
        bucati.insert(g.get('dupa', len(article['paragraphs'])), grafic_html(g))
    if grafice:
        bucati.append(SCRIPT)
    return ''.join(bucati)


# ---------------------------------------------------------------- propunerea redacției automate

def _valori(text: str) -> set[Fraction]:
    """Toate numerele din text, citite și românește (1.234,5), și englezește (1,234.5)."""
    gasite = set()
    for brut in re.findall(r'\d+(?:[.,\u00a0 ]\d+)*', text):
        for t in {brut, *re.split(r'[\u00a0 ]', brut)}:
            t = re.sub(r'[\u00a0 ]', '', t)
            separatoare = re.findall(r'[.,]', t)
            if not separatoare:
                gasite.add(Fraction(t))
                continue
            ultim = separatoare[-1]
            intreg, _, rest = t.rpartition(ultim)
            if separatoare.count(ultim) == 1:
                gasite.add(Fraction(re.sub(r'[.,]', '', intreg) + '.' + rest))
            if len(rest) == 3:
                gasite.add(Fraction(re.sub(r'[.,]', '', t)))
    return gasite


def din_propunere(imp: dict | None, paragrafe: list[str], text_sursa: str, sursa: str) -> tuple[dict | None, str]:
    """Graficul din câmpul `impartire` scris de redactorul automat, sau (None, motivul) dacă nu trece verificarea.

    Trece numai dacă fiecare sumă și totalul apar în documentul sursă și părțile dau exact totalul.
    """
    if not imp or not imp.get('exista'):
        return None, ''
    g = {'titlu': imp['titlu'].strip(), 'total': imp['total'], 'unitate': imp['unitate'],
         'parti': [[p['nume'].strip(), p['suma']] for p in imp['parti']], 'nota': f'Sursa: {sursa}.'}
    erori = probleme_parti(g)
    valori = _valori(text_sursa)
    erori += [f'{numar(v)} nu apare în sursă' for v in [g['total'], *(v for _, v in g['parti'])]
              if Fraction(str(v)) not in valori]
    if erori:
        return None, '; '.join(erori)
    sume = {Fraction(str(v)) for _, v in g['parti']}
    potriviri = [len(sume & _valori(p)) for p in paragrafe]
    g['dupa'] = potriviri.index(max(potriviri)) + 1 if potriviri and max(potriviri) else len(paragrafe)
    return g, ''
