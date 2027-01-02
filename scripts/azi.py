#!/usr/bin/env python3
"""Articolul zilnic „Vâlcea azi”: vremea, sărbătorile, zilele libere, unde ieșim și ce urmează.

Fără AI: textul se compune din date oficiale. Vremea și avertizările vin de la ANM, sărbătorile și zilele libere din
editorial/azi/zile.json, evenimentele din agenda site-ului. Dacă lipsește vremea sau calendarul zilei, nu se publică nimic.
Propunerea scrisă în editorial/propuneri/ primește și câmpul „azi”: din el se desenează cardul și Reel-ul (azi_video.py).

    python3 scripts/azi.py                       # arată propunerea de azi, nu scrie nimic
    python3 scripts/azi.py --scrie               # o scrie, dacă seria e pornită și ziua nu e deja publicată
    python3 scripts/azi.py --zi 2027-01-04       # altă zi, cât acoperă prognoza
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import schi  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ZILE = ROOT / 'editorial' / 'azi' / 'zile.json'
PROPUNERI = ROOT / 'editorial' / 'propuneri'
ZI = ['luni', 'marți', 'miercuri', 'joi', 'vineri', 'sâmbătă', 'duminică']
LUNA = ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie', 'octombrie', 'noiembrie', 'decembrie']
STATII = [('RAMNICU VALCEA', 'la Râmnicu Vâlcea'), ('DRAGASANI', 'la Drăgășani'), ('VOINEASA', 'la Voineasa')]
# cuvintele ANM fără diacritice, așa cum vin din prognoza pe orașe
DIACRITICE = {'ploaie moderata': 'ploaie moderată', 'ploaie slaba': 'ploaie slabă', 'lapovita': 'lapoviță', 'ceata': 'ceață',
              'insorit': 'însorit', 'innorat': 'înnorat', 'descarcari electrice': 'descărcări electrice'}
VREME = [('ninsoare', r'nins|viscol', 'ninsoare'), ('lapovita', r'lapovi', 'lapoviță'), ('ploaie', r'ploa|avers|furtun|desc[aă]rc', 'ploaie'),
         ('ceata', r'cea[tț][aă]', 'ceață'), ('var', r'variabil|temporar|par[tț]ial', 'nori și soare'),
         ('soare', r'senin|[iî]nsorit', 'soare'), ('nor', r'noros|[iî]nnorat|acoperit', 'nori')]
ORIZONT = 10   # câte zile înainte privește „De notat”


def data_ro(z: date, an: bool = False) -> str:
    return f'{z.day} {LUNA[z.month - 1]}' + (f' {z.year}' if an else '')


def grade(n: float) -> str:
    """„1 grad”, „11 grade”, „25 de grade”, „-2,7 grade”."""
    text, intreg = f'{n:g}'.replace('.', ','), float(n).is_integer()
    rest = abs(int(n)) % 100
    return f'{text} grad' if intreg and abs(n) == 1 else f'{text} de grade' if intreg and abs(n) >= 20 and not 1 <= rest <= 19 else f'{text} grade'


def si(lista: list[str]) -> str:
    return lista[0] if len(lista) == 1 else ', '.join(lista[:-1]) + ' și ' + lista[-1]


def mare(text: str) -> str:
    return text[:1].upper() + text[1:]


def vremea(descriere: str) -> tuple[str, str, str]:
    """(pictograma, eticheta scurtă, textul pentru articol) din descrierea ANM."""
    text = descriere.strip().lower().replace(' / ', ', ').replace('ţ', 'ț').replace('ş', 'ș')
    for brut, corect in DIACRITICE.items():
        text = text.replace(brut, corect)
    text = re.sub(r'^(noros|variabil) cu ', r'\1, cu ', text)
    for cod, tipar, scurt in VREME:
        if re.search(tipar, text):
            return cod, scurt, ('cer ' if re.match(r'noros|variabil|senin|acoperit|parțial|temporar', text) else '') + text
    raise ValueError(f'vreme necunoscută: {descriere}')


def prognoza(doc: dict, oras: str = 'Rm. Valcea') -> dict[str, dict]:
    for loc in schi.lista(doc['tara']['localitate']):
        if loc['@attributes']['nume'] == oras:
            rezultat = {}
            for p in schi.lista(loc['prognoza']):
                cod, scurt, text = vremea(p['fenomen_descriere'])
                rezultat[p['@attributes']['data']] = {'min': int(p['temp_min']), 'max': int(p['temp_max']), 'vreme': cod,
                                                      'text': scurt, 'descriere': text}
            return rezultat
    raise ValueError(f'{oras} lipsește din prognoza ANM')


class Calendar:
    def __init__(self, doc: dict):
        self.doc = doc

    def sarbatoare(self, z: date) -> str:
        return self.doc['libere'].get(z.isoformat(), '')

    def stat(self, z: date) -> bool:
        return z.isoformat() in self.doc['doar_stat']

    def liber(self, z: date) -> bool:
        return bool(self.sarbatoare(z)) or z.weekday() >= 5

    def fel(self, z: date) -> str:
        return 'sarbatoare' if self.sarbatoare(z) else 'weekend' if z.weekday() >= 5 else 'lucru'

    def urmatoarea(self, z: date) -> date | None:
        """Următoarea sărbătoare legală, fără cea de azi."""
        return next((date.fromisoformat(k) for k in sorted(self.doc['libere']) if k > z.isoformat()), None)

    def ortodox(self, z: date) -> dict:
        return self.doc['ortodox'][z.isoformat()]


def pentru_valcea(avertizari: list[dict], acum: datetime) -> list[dict]:
    """Avertizările pentru Vâlcea, încă valabile, cu codul județului sau, dacă lipsește, al zonei de munte.

    „azi” = a început deja sau începe azi; „grav” = merită titlul și desenul: orice avertizare generală, dar la cele imediate
    doar portocaliu și roșu, altfel ceața de dimineață ar apărea ca alarmă în fiecare zi."""
    rezultat = []
    for a in avertizari:
        if 'VL' not in a['judete'] or (a['pana'] and a['pana'] <= acum.strftime('%Y-%m-%dT%H:%M')):
            continue
        coduri = a.get('coduri') or {}
        munte = 'VL_munte' in coduri and 'VL' not in coduri
        culoare = coduri.get('VL') or coduri.get('VL_munte') or a['culoare']
        incepe = re.match(r'(\d{1,2})\s+(' + '|'.join(LUNA) + ')', a['interval'].lower())
        # un interval din altă lună decât azi: ianuarie văzut din decembrie e viitor, decembrie văzut din ianuarie e trecut
        departe = ((LUNA.index(incepe[2]) + 1 - acum.month + 6) % 12 - 6, int(incepe[1]) - acum.day) if incepe else (0, 0)
        azi = departe <= (0, 0)
        rezultat.append({**a, 'culoare': culoare, 'munte': munte, 'azi': azi, 'grav': azi and (a['fel'] == 'avertizare' or culoare in ('portocaliu', 'roșu'))})
    return rezultat


def cod(a: dict) -> str:
    return (f'cod {a["culoare"]}' if a['culoare'] else 'avertizare meteo') + (' la munte' if a['munte'] else '')


def e_ocazie(cal: Calendar, z: date, avertizari: list[dict]) -> bool:
    """Omul zilei apare doar la ocazii: prima zi dintr-o sărbătoare legală, ultima zi de lucru înaintea a cel puțin trei zile
    libere sau o avertizare meteo pentru tot județul, nu doar pentru munte. În rest, fila de calendar."""
    if any(a['grav'] and not a['munte'] for a in avertizari):
        return True
    if cal.sarbatoare(z) and not cal.sarbatoare(z - timedelta(days=1)):
        return True
    return not cal.liber(z) and all(cal.liber(z + timedelta(days=i)) for i in (1, 2, 3))


def tinta(cal: Calendar, z: date) -> tuple[date, str]:
    """Ziua la care se opresc filele în Reel: sărbătoarea din următoarele 6 zile, altfel sâmbăta; sâmbăta, ziua de mâine."""
    s = cal.urmatoarea(z)
    if s and (s - z).days <= 6:
        return s, 'sarbatoare'
    if z.weekday() == 5:
        return z + timedelta(days=1), 'maine'
    return z + timedelta(days=(5 - z.weekday()) % 7), 'weekend'


def desen(cal: Calendar, z: date, meteo: dict[str, dict], avertizari: list[dict]) -> dict:
    """Tot ce apare pe card și în Reel."""
    def fila(d: date) -> dict:
        m = meteo.get(d.isoformat()) or {}
        return {'zi': ZI[d.weekday()], 'nr': d.day, 'luna': LUNA[d.month - 1], 'an': d.year, 'liber': cal.liber(d),
                'eticheta': 'zi liberă' if cal.liber(d) else 'zi de lucru', 'sfinti': cal.ortodox(d)['sfinti'],
                **{k: m[k] for k in ('min', 'max', 'vreme', 'text') if k in m}}

    def peste(n: int, unu: str, multe: str) -> str:
        return unu if n == 1 else multe.format(n)

    t, fel = tinta(cal, z)
    n = (t - z).days
    urm = cal.urmatoarea(z)
    nume = cal.sarbatoare(t)
    azi = {'sarbatoare': 'Azi e sărbătoare liberă.', 'weekend': 'Azi e weekend.', 'lucru': 'Azi se lucrează.'}[cal.fel(z)]
    if fel == 'sarbatoare':
        titluri = [[azi, 'Când e următoarea sărbătoare?']]
        titluri += [['Următoarea sărbătoare', peste(n - i, 'e mâine', 'peste {} zile')] for i in range(1, n)]
        titluri.append([f'{mare(ZI[t.weekday()])}, {data_ro(t)}:', nume + (': iar liber!' if cal.liber(z) else ': liber!')])
    elif fel == 'weekend':
        titluri = [[azi, 'Cât mai e până sâmbătă?']]
        titluri += [['Până sâmbătă', peste(n - i, 'mai e o zi', 'mai sunt {} zile')] for i in range(1, n)]
        titluri.append([f'Sâmbătă, {data_ro(t)}:', 'weekend!'])
    else:
        titluri = [[azi, 'Cum e mâine?'], [f'Mâine, duminică, {data_ro(t)}:', (meteo.get(t.isoformat()) or {}).get('text') or 'tot liber']]
    bara = f'Următoarea sărbătoare liberă: {ZI[urm.weekday()]}, {data_ro(urm)}' if urm else 'Ce e bine de știut despre ziua de azi'
    if urm == z + timedelta(days=1):
        bara = f'Și mâine e liber: {cal.sarbatoare(urm)}' if cal.liber(z) else f'Mâine e liber: {cal.sarbatoare(urm)}'
    la_munte = [a for a in avertizari if a['grav'] and a['munte']]
    if la_munte:  # codul numai pentru munte se vede pe filă, în locul sărbătorii următoare
        bara = f'{mare(cod(la_munte[0]))}: {la_munte[0]["text"]}' if la_munte[0]['text'] and len(la_munte[0]['text']) < 45 else f'Azi, {cod(la_munte[0])}, în județul Vâlcea'
        titluri[0][0] = f'Azi: {cod(la_munte[0])}'
    rezultat = {'zi': z.isoformat(), 'fel': 'om' if e_ocazie(cal, z, avertizari) else 'fila', 'bara': bara, 'tinta': n + 1,
                'titluri': titluri, 'stampila': {'sarbatoare': 'liber!', 'weekend': 'weekend!'}.get(fel, 'zi liberă'),
                'zile': [fila(z + timedelta(days=i)) for i in range(-1, max(n, 2) + 1)]}
    if rezultat['fel'] == 'om':
        rezultat['om'] = om(cal, z, meteo, avertizari)
    return rezultat


def om(cal: Calendar, z: date, meteo: dict[str, dict], avertizari: list[dict]) -> list[dict]:
    def scena(d: date, cap: str) -> dict:
        m = meteo.get(d.isoformat()) or {}
        v, liber = m.get('vreme'), cal.liber(d)
        if v in ('ploaie', 'lapovita'):
            s, e, c = 'umbrela', 'LIBER, DAR PLOUĂ' if liber else 'IA UMBRELA', 'galben'
        elif v == 'ninsoare':
            s, e, c = 'zapada', 'LIBER ȘI NINGE' if liber else 'NINGE', 'alb'
        elif liber:
            s, e, c = 'cafea', 'LIBER', 'rosu'
        else:
            s, e, c = 'munca', 'LA MUNCĂ', 'alb'
        return {'cap': cap, 'eticheta': e, 'culoare': c, 'scena': s, **{k: m[k] for k in ('max', 'vreme', 'text') if k in m}}

    zile = [scena(z, 'AZI'), scena(z + timedelta(days=1), 'MÂINE'), scena(z + timedelta(days=2), ZI[(z + timedelta(days=2)).weekday()].upper())]
    culori = [a['culoare'] for a in avertizari if a['grav'] and not a['munte'] and a['culoare']]
    if culori:
        cea_mai_grava = max(culori, key=lambda c: ['galben', 'portocaliu', 'roșu'].index(c) if c in ('galben', 'portocaliu', 'roșu') else -1)
        zile[0].update(eticheta=f'COD {cea_mai_grava.upper()}', culoare=cea_mai_grava.replace('ș', 's'))
    for i in range(3, 7):  # finalul: prima zi liberă de după o zi de lucru
        d = z + timedelta(days=i)
        if cal.liber(d) and not cal.liber(d - timedelta(days=1)):
            m = meteo.get(d.isoformat()) or {}
            zile.append({'cap': ZI[d.weekday()].upper(), 'eticheta': 'LIBER!' if cal.sarbatoare(d) else 'WEEKEND!', 'culoare': 'rosu',
                         'scena': 'bucurie', **{k: m[k] for k in ('max', 'vreme', 'text') if k in m}})
            break
    return zile


def evenimente(agenda: dict, program: dict) -> list[dict]:
    """Agenda site-ului și programul cultural, fără dubluri, în ordine."""
    lista = []
    for e in agenda.get('events') or []:
        if e.get('status') == 'scheduled' and e.get('event_start') == e.get('event_end'):
            lista.append({'zi': e['event_start'], 'ora': e.get('start_time') or '', 'titlu': curat(e['title']), 'loc': curat(e.get('venue') or ''),
                          'localitate': e.get('locality') or '', 'fel': e.get('category', '').lower(), 'sursa': e['source_url'], 'nume_sursa': e.get('organiser') or ''})
    for e in program.get('evenimente') or []:
        zi, _, ora = e['start'].partition('T')
        lista.append({'zi': zi, 'ora': ora, 'titlu': curat(e['titlu']), 'loc': curat(e.get('loc_nume') or ''), 'localitate': '', 'fel': e['fel'],
                      'sursa': e['sursa']['url'], 'nume_sursa': e['sursa']['nume']})
    vazute, rezultat = set(), []
    for e in sorted(lista, key=lambda e: (e['zi'], e['ora'] or '99')):
        cheie = (e['zi'], e['titlu'].lower())
        if cheie not in vazute:
            vazute.add(cheie)
            rezultat.append(e)
    return rezultat


def curat(text: str) -> str:
    """Numele din programele de bilete, fără format și cu diacritice."""
    text = re.sub(r'\s*[–-]?\s*\b[23]D\b.*$', '', text)
    for brut, corect in ((' Ramnicu Valcea', ''), ('Saizescu', 'Săizescu'), ('palarioi', 'pălărioi'), ('Casa de Cultura a', 'Casa de Cultură a')):
        text = text.replace(brut, corect)
    return text


def descrie(e: dict, cu_zi: str = '') -> str:
    fel = {'film': 'filmul ', 'copii': 'spectacolul pentru copii ', 'teatru': 'piesa ', 'comedie': 'spectacolul de comedie ', 'sport': 'meciul '}.get(e['fel'], '')
    loc = ', '.join(x for x in (e['loc'], e['localitate'] if e['localitate'] != 'Râmnicu Vâlcea' else '') if x)
    inceput = ', '.join(x for x in (cu_zi, f'la {e["ora"]}' if e['ora'] else '') if x)
    titlu = e['titlu'] if e['titlu'].startswith('Concert') else f'„{e["titlu"]}”' if '„' not in e['titlu'] else e['titlu']
    return (f'{inceput}, ' if inceput else '') + f'{fel}{titlu}' + (f', la {loc}' if loc else '')


def compune(z: date, acum: datetime, zile: dict, meteo: dict, statii: dict, avertizari: list[dict], agenda: list[dict]) -> dict:
    cal, maine = Calendar(zile), z + timedelta(days=1)
    for d in (z - timedelta(days=1), z, maine):
        if d.isoformat() not in zile['ortodox']:
            raise ValueError(f'{d}: lipsește din calendarul ortodox (editorial/azi/zile.json)')
    m, m1 = meteo.get(z.isoformat()), meteo.get(maine.isoformat())
    if not m or not m1:
        raise ValueError(f'prognoza ANM nu acoperă {z} și {maine}')
    folosite, p = ['anm', 'ortodox', 'munca'], []

    # vremea
    text = f'Vremea azi: la Râmnicu Vâlcea, Administrația Națională de Meteorologie anunță {m["descriere"]}. Minima este de {grade(m["min"])}, iar maxima, de {grade(m["max"])}.'
    citiri = [(loc, statii[n]) for n, loc in STATII if n in statii and statii[n]['temperatura'] is not None and statii[n]['la'][:10] == z.isoformat()]
    if citiri:
        ora = citiri[0][1]['la'][11:16].lstrip('0')
        citiri = [(loc, s) for loc, s in citiri if s['la'] == citiri[0][1]['la']]
        text += f' La ora {ora if ora[0] != ":" else "0" + ora} erau ' + si([(grade(s['temperatura']) if i == 0 else grade(s['temperatura']).split()[0]) + f' {loc}' for i, (loc, s) in enumerate(citiri)]) + '.'
    avertizari = pentru_valcea(avertizari, acum)
    ale_noastre = [a for a in avertizari if a['grav']]
    if avertizari:
        for a in avertizari:
            bucati = [mare(a['fel']) + (f' cod {a["culoare"]}' if a['culoare'] else '') + (' doar pentru zona de munte a județului Vâlcea' if a['munte'] else ' pentru județul Vâlcea'), a['text'].rstrip('.;')]
            text += ' ' + ': '.join(x for x in bucati if x) + (f' ({a["interval"].rstrip("; ")})' if a['interval'] else '') + '.'
    else:
        text += f' La ora {acum.hour}:{acum:%M} nu era în vigoare nicio avertizare meteo pentru județ.'
    p.append(text)
    text = f'Vremea mâine: {m1["descriere"]}, între {m1["min"]} și {grade(m1["max"])}.'
    d2 = z + timedelta(days=2)
    if m2 := meteo.get(d2.isoformat()):
        text += f' {mare(ZI[d2.weekday()])}: {m2["descriere"]}, cu maxima de {grade(m2["max"])}.'
    p.append(text)

    # zilele libere
    urm, nume = cal.urmatoarea(z), cal.sarbatoare(z)
    text = f'Zi liberă: azi este sărbătoare legală, {nume}.' if nume else 'Azi e weekend, zi liberă pentru cei mai mulți.' if cal.liber(z) else 'Azi este zi lucrătoare.'
    if cal.stat(z):
        text = 'Azi este zi liberă doar pentru angajații de la stat și se recuperează. La privat se lucrează.'
        folosite.append('stat')
    if urm:
        grup = [urm]
        while cal.sarbatoare(grup[-1] + timedelta(days=1)):
            grup.append(grup[-1] + timedelta(days=1))
        text += (f' Următoarea sărbătoare liberă este {ZI[urm.weekday()]}, {data_ro(urm)}: {cal.sarbatoare(urm)}.' if len(grup) == 1 else
                 ' Următoarele sărbători libere sunt ' + si([f'{ZI[g.weekday()]}, {data_ro(g)} ({cal.sarbatoare(g)})' for g in grup]) + '.')
        for i in range(1, 6):
            d = z + timedelta(days=i)
            if cal.stat(d):
                text += f' {mare(ZI[d.weekday()])}, {data_ro(d)}, este zi liberă doar la stat și se recuperează.'
                folosite.append('stat')
    p.append(text)

    # calendarele
    p.append(f'În calendarul ortodox: {cal.ortodox(z)["text"]}. Mâine: {cal.ortodox(maine)["text"]}.')
    alte = []
    if c := zile['catolic'].get(z.isoformat()):
        alte.append(f'În calendarul romano-catolic: {c}.')
        folosite.append('catolic')
    if e := zile['evreiesc'].get(z.isoformat()):
        alte.append(f'În calendarul evreiesc: {e}.')
        folosite.append('evreiesc')
    if alte:
        p.append(' '.join(alte))

    # unde ieșim, de notat
    surse_ev = []
    ale_zilei = [e for e in agenda if e['zi'] == z.isoformat()]
    ale_zilei = sorted(ale_zilei, key=lambda e: e['fel'] == 'film')[:3]
    if ale_zilei:
        p.append('Unde ieșim azi: ' + '; '.join(descrie(e) for e in sorted(ale_zilei, key=lambda e: e['ora'])) + '.')
        surse_ev += ale_zilei
    note = [(n['zi'], f'{ZI[date.fromisoformat(n["zi"]).weekday()]}, {data_ro(date.fromisoformat(n["zi"]))}, {n["text"]}', n['sursa'])
            for n in zile['de_notat'] if n['de_la'] <= z.isoformat() < n['zi']]
    viitoare = [e for e in agenda if z.isoformat() < e['zi'] <= (z + timedelta(days=ORIZONT)).isoformat() and e['fel'] != 'film'
                and e['titlu'].lower() not in ' '.join(n[1] for n in note).lower()][:3]
    folosite += [n[2] for n in note]
    surse_ev += viitoare
    note = sorted([(a, b) for a, b, _ in note] + [(e['zi'], descrie(e, f'{ZI[date.fromisoformat(e["zi"]).weekday()]}, {data_ro(date.fromisoformat(e["zi"]))}')) for e in viitoare])
    if note:
        p.append('De notat: ' + '; '.join(b for _, b in note) + '.')

    surse = [dict(zile['surse'][k]) for k in dict.fromkeys(folosite)]
    for e in surse_ev:
        if e['sursa'] not in {s['url'] for s in surse}:
            surse.append({'name': (e['nume_sursa'] or 'Organizatorul') + ' — ' + ('programul' if e['nume_sursa'] and e['titlu'].startswith(e['nume_sursa']) else e['titlu']), 'url': e['sursa'], 'tier': 'T1'})
    stare = nume if nume else 'weekend' if cal.liber(z) else 'zi de lucru'
    ale_noastre.sort(key=lambda a: a['munte'])  # codul pe tot județul are întâietate
    alerta = f'{cod(ale_noastre[0])}, ' if ale_noastre else ''
    zi_lunga = f'{ZI[z.weekday()]}, {data_ro(z)}'
    titlu = f'Vâlcea azi, {zi_lunga}: {stare}, {alerta}{m["text"]}, cel mult {grade(m["max"])}'
    liber_text = f'Azi e sărbătoare liberă, {nume}' if nume else 'Azi e weekend' if cal.liber(z) else 'Azi se lucrează'
    scurt = f'{liber_text}. La Râmnicu Vâlcea: {m["text"]}, cel mult {grade(m["max"])}. Mâine: {m1["text"]}, cu maxima de {grade(m1["max"])}.'
    if ale_noastre:
        scurt += f' Atenție, {cod(ale_noastre[0])}, în județul Vâlcea.'
    if urm and (urm - z).days <= ORIZONT:
        scurt += f' Următoarea sărbătoare liberă: {ZI[urm.weekday()]}, {data_ro(urm)}, {cal.sarbatoare(urm)}.'
    return {
        'articol': {'id': f'valcea-azi-{z.day}-{LUNA[z.month - 1]}-{z.year}', 'section': 'UTIL', 'headline': titlu,
                    'dek': 'Ce e bine de știut despre ziua de azi: vremea, sărbătorile din calendar, zilele libere și ce urmează.',
                    'paragraphs': p, 'sources': surse, 'editorial_product': 'PE SCURT'},
        'social': {'facebook': scurt + ' Calendarul zilei și ce urmează sunt în articol.',
                   'instagram': f'Vâlcea azi, {zi_lunga} {z.year}. {scurt} #valcea #ramnicuvalcea #vremea'},
        'azi': desen(cal, z, meteo, avertizari),
        'redactie': {'sursa_url': zile['surse']['anm']['url'], 'nota': 'Compus automat de scripts/azi.py, fără AI.'}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--zi', default='')
    ap.add_argument('--scrie', action='store_true')
    args = ap.parse_args(argv)
    acum = datetime.now(schi.ORA_ROMANIEI)
    z = date.fromisoformat(args.zi) if args.zi else acum.date()
    zile = json.loads(ZILE.read_text(encoding='utf-8'))
    if args.scrie and not (zile['activ'] and zile['de_la'] <= z.isoformat() <= zile['pana_la']):
        print(f'„Vâlcea azi” nu e programat pentru {z} (editorial/azi/zile.json).')
        return 0
    content = lambda nume: json.loads((ROOT / 'content' / nume).read_text(encoding='utf-8'))  # noqa: E731
    art_id = f'valcea-azi-{z.day}-{LUNA[z.month - 1]}-{z.year}'
    if args.scrie and (any(a['id'] == art_id for a in content('articles.json')['articles']) or (PROPUNERI / f'{art_id}.json').exists()):
        print(f'{art_id} există deja.')
        return 0
    try:
        statii = schi.statii(schi.citeste_json(schi.ANM + 'starea-vremii'), {n for n, _ in STATII})
    except Exception as err:  # citirile stațiilor sunt un plus; articolul poate ieși și fără ele
        print(f'::warning::Fără citirile stațiilor ANM: {err}')
        statii = {}
    propunere = compune(z, acum, zile, prognoza(schi.citeste_json(schi.ANM + 'prognoza-orase')), statii,
                        schi.avertizari(schi.citeste_json(schi.ANM + 'avertizari-generale'), schi.citeste_json(schi.ANM + 'avertizari-nowcasting'), None),
                        evenimente(content('events.json'), content('program_cultural.json')))
    text = json.dumps(propunere, ensure_ascii=False, indent=1) + '\n'
    if args.scrie:
        PROPUNERI.mkdir(parents=True, exist_ok=True)
        (PROPUNERI / f'{art_id}.json').write_text(text, encoding='utf-8')
        print(f'Scris: editorial/propuneri/{art_id}.json')
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
