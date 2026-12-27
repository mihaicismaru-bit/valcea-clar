#!/usr/bin/env python3
"""Adună zilnic programul cultural al orașului și scrie content/program_cultural.json.

Filmele vin din programul Cinema City. Spectacolele și concertele vin de la organizatori (Teatrul Ariel,
Filarmonica) și de la casele de bilete (iaBilet, Ticketstore, Bilete.ro). Același spectacol, vândut în mai multe
locuri, are aceeași sală și aceeași oră, deci apare o singură dată, cu toate locurile de unde se cumpără.

Când o sursă nu răspunde, rămân evenimentele ei vechi, cu data veche a verificării, iar scripts/ghid_cultura.py
le ascunde după termen. Un eveniment care nu mai apare la nicio sursă citită azi iese din agendă.

    python3 scripts/cultura.py                 # probă, arată ce s-a găsit
    python3 scripts/cultura.py --actualizeaza  # scrie fișierul
"""
import argparse
import html
import json
import re
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from colectare import _robots_permite, descarca
from schi import text_simplu

ROOT = Path(__file__).resolve().parents[1]
GHID = ROOT / 'content' / 'cultura.json'
PROGRAM = ROOT / 'content' / 'program_cultural.json'
ORA_ROMANIEI = ZoneInfo('Europe/Bucharest')

CINEMA_CITY = 'https://www.cinemacity.ro/ro/data-api-service/v1/quickbook/10107/'
CINEMA_ID = '1827'  # Râmnicu Vâlcea
ZILE_CINEMA = 8
FILARMONICA = 'https://filarmonica-valcea.ro/evenimente/'
ARIEL = 'https://www.arieltheatre.ro/'
IABILET = 'https://m.iabilet.ro/bilete-in-ramnicu-valcea/'
TICKETSTORE = 'https://ticketstore.ro/ro/evenimente/ramnicu-valcea'
BILETE_GEO = 'https://www.bilete.ro/en/venues/MK735GW7ZC/cinema-geo-saizescu'
LUNI = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()
GENURI = {
    'action': 'acțiune', 'adventure': 'aventură', 'animation': 'animație', 'biography': 'biografic', 'comedy': 'comedie',
    'crime': 'polițist', 'documentary': 'documentar', 'drama': 'dramă', 'family': 'familie', 'fantasy': 'fantezie',
    'history': 'istoric', 'horror': 'horror', 'music': 'muzical', 'musical': 'muzical', 'mystery': 'mister',
    'romance': 'romantic', 'sci-fi': 'SF', 'thriller': 'thriller', 'war': 'război', 'western': 'western'}
FELURI_IABILET = (
    ('stand-up', 'comedie'), ('comedie', 'comedie'), ('copii', 'copii'), ('teatru', 'teatru'), ('festival', 'festival'),
    ('party', 'petrecere'), ('petrecer', 'petrecere'), ('expozi', 'expozitie'))

_robots = {}
_ultima = {}


def citeste(url):
    """O pagină, cu regulile robots.txt respectate și cu o pauză între două cereri la același site."""
    if not _robots_permite(url, _robots):
        raise PermissionError(f'robots.txt nu permite {url}')
    site = url.split('/')[2]
    asteapta = _ultima.get(site, 0) + 0.7 - time.monotonic()
    if asteapta > 0:
        time.sleep(asteapta)
    try:
        return descarca(url)[1]
    finally:
        _ultima[site] = time.monotonic()


def fara_diacritice(text):
    return unicodedata.normalize('NFD', text).encode('ascii', 'ignore').decode()


def slug(text):
    return re.sub(r'[^a-z0-9]+', '-', fara_diacritice(text.lower())).strip('-')


def curat_titlu(text):
    """Fără numele orașului, pe care casele de bilete îl lipesc de titlu."""
    text = ' '.join(html.unescape(text).split())
    text = re.sub(r'(?i)^r[âa]mnicu[ -]v[âa]lcea\s*:\s*', '', text)
    text = re.sub(r'(?i)\s*(?:[-–|,]|\bla\b)\s*r[âa]mnicu[ -]v[âa]lcea\s*$', '', text)
    text = re.sub(r'(?i)\s*[-–]\s*premier[ăa]!?\s*$', '', text)
    return text.capitalize() if text.isupper() else text


def ora_locala(text):
    """„2027-01-25T19:00:00+02:00” → „2027-01-25T19:00”. Ora scrisă e cea de pe afiș, oricare ar fi fusul."""
    gasit = re.match(r'(\d{4}-\d\d-\d\d)T(\d\d:\d\d)', text or '')
    return f'{gasit[1]}T{gasit[2]}' if gasit else ''


def json_ld(pagina):
    """Toate obiectele schema.org din pagină, la un loc."""
    gasite = []
    for bucata in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', pagina, re.S):
        try:
            date_pagina = json.loads(bucata, strict=False)
        except ValueError:
            continue
        for obiect in date_pagina if isinstance(date_pagina, list) else [date_pagina]:
            gasite += obiect.get('@graph') or [obiect]
    return gasite


def eveniment_ld(pagina):
    for obiect in json_ld(pagina):
        if str(obiect.get('@type', '')).endswith('Event') and obiect.get('startDate'):
            return obiect
    raise ValueError('pagina nu are datele evenimentului')


def anulat(ld):
    return bool(re.search('Cancelled|Postponed', ld.get('eventStatus') or ''))


def lei(text):
    valoare = float(str(text).replace(',', '.'))
    if not 0 <= valoare < 10000:
        raise ValueError(f'preț neverosimil: {text}')
    return int(valoare) if valoare == int(valoare) else round(valoare, 2)


def nume_bilet(text):
    """Categoria biletului, fără emoji și fără explicația lungă pe care unii organizatori o scriu după liniuță."""
    text = ' '.join(re.sub(r'[^\w\s.,;:!?„”"\'()|/%&+-]', '', html.unescape(text)).split())
    text = re.sub(r'\bRosie\b', 'Roșie', re.sub(r'\bAlbastra\b', 'Albastră', text))
    if len(text) > 45:
        text = re.split(r' - |(?<=[.”"])\s', text)[0]
    return text.strip(' -.|')


def oameni_noi(nume, titlu):
    """Numele de pe scenă care nu se citesc deja în titlu."""
    nume = [n for n in nume if n and slug(n) not in ('tba', 'invitati')]
    return [] if all(slug(n) in slug(titlu) for n in nume) else nume


# --- Filmele ---

def titlu_film(nume):
    """Cinema City lipește „dub” de titlu, uneori tăiat la „d”; limba o știm deja din seanță."""
    return re.sub(r'\s+d(?:ub?|ublat)?$', '', ' '.join(nume.split()))


def cinema(zile_json, zi_json):
    """`zi_json(zi)` întoarce programul unei zile. Zilele apropiate au toate orele; din rest rămân doar filmele puse în vânzare."""
    zile = [z for z in zile_json['body']['dates'] if re.fullmatch(r'\d{4}-\d\d-\d\d', z)]
    if not zile:
        raise ValueError('programul nu are nicio zi')
    limita = (date.fromisoformat(zile[0]) + timedelta(days=ZILE_CINEMA)).isoformat()
    filme, program, in_curand = {}, [], {}
    for zi in zile:
        doc = zi_json(zi)['body']
        for f in doc['films']:
            atribute = f.get('attributeIds') or []
            filme[f['id']] = {
                'titlu': titlu_film(f['name']), 'durata': f.get('length') or None, 'link': f['link'],
                'varsta': next((a.upper().replace('-', '') for a in atribute if re.fullmatch(r'ag|(?:ap|n|im)-?\d\d(?:-?xxx)?', a)), ''),
                'genuri': [GENURI[a] for a in atribute if a in GENURI]}
        seanse = sorted(((ora_locala(e['eventDateTime']), e) for e in doc['events']), key=lambda p: p[0])
        if zi >= limita:
            for f in doc['films']:
                in_curand.setdefault(f['id'], zi)
            continue
        pe_film = {}
        for start, e in seanse:
            atribute = e.get('attributeIds') or []
            pe_film.setdefault(e['filmId'], []).append({
                'start': start,
                'format': next((n for a, n in (('4dx', '4DX'), ('imax', 'IMAX'), ('3d', '3D')) if a in atribute), '2D'),
                'limba': 'dublat' if 'dubbed' in atribute else 'subtitrat' if 'subbed' in atribute else '',
                'link': e['bookingLink'] if str(e.get('bookingLink')).startswith('https://') else '',
                'epuizat': bool(e.get('soldOut'))})
        program.append({'zi': zi, 'filme': [{'film': i, 'seanse': s} for i, s in pe_film.items()]})
    if not any(z['filme'] for z in program):
        raise ValueError('programul nu are nicio proiecție')
    acum = {f['film'] for z in program for f in z['filme']}
    in_curand = {i: zi for i, zi in in_curand.items() if i not in acum}
    return {'zile': program, 'in_curand': [{'film': i, 'zi': zi} for i, zi in sorted(in_curand.items(), key=lambda p: p[1])],
            'filme': {i: f for i, f in filme.items() if i in acum or i in in_curand}}


# --- Filarmonica ---

def nume_propriu(text):
    """„MAYA OPRIȚOIU – flaut” → „Maya Oprițoiu, flaut”."""
    text = re.sub(r'[A-ZĂÂÎȘȚŞŢÉ]{2,}', lambda m: m[0].capitalize(), text)
    text = text.replace(' A Filarmonicii', ' a Filarmonicii').replace(' De Cameră', ' de Cameră')
    text = re.sub(r'\s*–\s*|\s+-\s+', ', ', text).strip(' ,')
    return re.sub(r',\s*Pregătirea corului\W+Dirijor:\s*', ', pregătit de ', text)


def filarmonica_detalii(pagina):
    ld = eveniment_ld(pagina)
    corp = pagina.split('elementor-widget-theme-post-content', 1)[-1].split('post-navigation', 1)[0]
    randuri = [r for r in (text_simplu(p) for p in re.findall(r'<p\b[^>]*>.*?</p>', corp, re.S)) if r]
    descriere = html.unescape(html.unescape(ld.get('description') or '')).replace('\\n', '')
    oameni = [r for r in (text_simplu(p) for p in re.findall(r'<p\b[^>]*>.*?</p>', descriere, re.S)) if r]
    bilet = next((i for i, r in enumerate(randuri) if re.search(r'(?i)pre[țt] bilet|invita[țt]i|intrare', r)), len(randuri))
    rand = randuri[bilet] if bilet < len(randuri) else ''
    preturi = [lei(n) for n in re.findall(r'(\d+) lei', rand)]
    return {
        'titlu': curat_titlu(ld['name']), 'start': ora_locala(ld['startDate']), 'sfarsit': ora_locala(ld.get('endDate')),
        'loc': (ld.get('location') or {}).get('name') or '', 'fel': 'concert', 'organizator': 'Filarmonica Ion Dumitrescu',
        'interpreti': [nume_propriu(r) for r in oameni],
        'program': [re.sub(r'\s*–\s*p\.\s*a\.$', ' (primă audiție)', r) for r in randuri[:bilet] if r not in oameni and not re.search(r'(?i)dirijor|solist|^(?:orchestra|corul)\b', r) and '–' in r][:8],
        'preturi': [['Întreg', preturi[0]]] + ([['Elevi, studenți, pensionari și șomeri', preturi[1]]] if len(preturi) == 2 else []) if preturi else [],
        'intrare': 'Intrare pe bază de invitație' if re.search(r'(?i)invita[țt]i', rand) else 'Intrare liberă' if re.search(r'(?i)liber|gratuit', rand) else '',
        'anulat': anulat(ld)}


def filarmonica(citeste):
    lista = [o for o in json_ld(citeste(FILARMONICA)) if o.get('@type') == 'Event' and o.get('url')]
    if not lista:
        raise ValueError('pagina de evenimente nu mai are forma știută')
    vanzare = 'https://www.bilete.ro/organizatori/V2M7OR2RC3/filarmonica-ramnicu-valcea'
    for ld in lista:
        yield ld['url'], lambda url=ld['url']: (lambda e: {**e, 'bilete': [vanzare] if e['preturi'] else []})(filarmonica_detalii(citeste(url)))


# --- Teatrul Ariel ---

def ariel_detalii(pagina, url):
    meta = html.unescape(re.search(r'<meta name="description" content="([^"]*)"', pagina)[1])
    ziua, luna, an = re.search(r'-(\d{1,2})-([a-z]+)-(\d{4})$', url).groups()
    ora = re.search(r'ora (\d{1,2})[:.](\d\d)', meta)
    text = text_simplu(pagina)
    tarif = re.search(r'Tarif bilet:\s*(.{0,160}?)(?:Durata|Bilete online|$)', text)
    preturi = []
    for bucata in (tarif[1].split(' / adult') if tarif else []):
        suma = re.search(r'(\d+) lei', bucata)
        if suma:
            preturi.append(['Elevi, studenți și pensionari' if 'elev' in bucata and len(tarif[1].split(' / adult')) > 1 else 'Întreg', lei(suma[1])])
    durata = re.search(r'Durata spectacolului:\s*((?:\d+ h(?: și \d+ (?:de )?minute)?|\d+ (?:de )?minute|\d+ or[ăe](?: și \d+ (?:de )?minute)?))', text)
    vanzare = re.search(r'href="(https://www\.bilete\.ro/bilete/[^"]+)"', pagina)
    regia = re.search(r'regia ([^:,.]+)', meta)
    return {
        'titlu': curat_titlu(html.unescape(re.search(r'<title>(.*?)</title>', pagina, re.S)[1]).split(' | ')[0]),
        'start': f'{an}-{LUNI.index(luna) + 1:02d}-{int(ziua):02d}T{int(ora[1]):02d}:{ora[2]}',
        'loc': 'Cinema Geo Saizescu' if 'Geo Saizescu' in meta else (re.search(r'ora \d+[:.]\d\d, ([^.]+?), Râmnicu', meta) or ['', ''])[1],
        'fel': 'copii' if int(ora[1]) < 15 else 'teatru', 'organizator': 'Teatrul Municipal Ariel',
        'interpreti': [f'Regia: {regia[1].strip()}'] if regia else [],
        'durata': re.sub(r'(\d+) minute', lambda m: m[0] if int(m[1]) < 20 else f'{m[1]} de minute', durata[1]) if durata else '', 'preturi': preturi[::-1],
        'bilete': [vanzare[1]] if vanzare else [],
        'intrare': 'Intrare pe bază de invitație' if re.search(r'(?i)invita[țt]i[ei]', meta) else ''}


def ariel(citeste):
    pagina = citeste(ARIEL)
    adrese = dict.fromkeys(re.findall(r'href="(/evenimente/[a-z0-9-]+-\d{1,2}-[a-z]+-\d{4})"', pagina))
    # o lună fără spectacole e posibilă; o pagină fără secțiunea lor înseamnă că s-a schimbat site-ul
    if not adrese and 'Spectacole în' not in pagina:
        raise ValueError('pagina teatrului nu mai are forma știută')
    for cale in adrese:
        url = ARIEL.rstrip('/') + cale
        yield url, lambda url=url: ariel_detalii(citeste(url), url)


# --- Casele de bilete ---

def iabilet_detalii(pagina):
    ld = eveniment_ld(pagina)
    pagini = [e['name'] for o in json_ld(pagina) if o.get('@type') == 'BreadcrumbList' for e in o['itemListElement']]
    tema = fara_diacritice(' '.join(pagini[2:3])).lower()
    # prețul de vânzare are inclus comisionul
    preturi = [[nume_bilet(n), lei(p)] for n, p in re.findall(r'data-tariff-name="([^"]*)"\s+data-tariff-sell-price="([\d.]+)"', pagina)]
    acces = re.search(r'acces(?:ul)? (?:începe )?(?:de la|la) (?:ora )?(\d\d:\d\d)', text_simplu(pagina), re.I)
    loc = ld.get('location') or {}
    strada = (loc.get('address') or {}).get('streetAddress') or ''
    return {
        'titlu': curat_titlu(ld['name']), 'start': ora_locala(ld['startDate']) or ld['startDate'][:10],
        'sfarsit': (ld.get('endDate') or '')[:10] if (ld.get('endDate') or '')[:10] > ld['startDate'][:10] else '',
        'acces': acces[1] if acces else '', 'loc': loc.get('name') or '', 'adresa': strada.split(',')[0],
        'fel': next((fel for semn, fel in FELURI_IABILET if semn in tema), 'concert'),
        'interpreti': [p['name'] for p in ld.get('performer') or [] if p.get('name')],
        'preturi': [p for p in preturi if p[1]], 'gratuit_dizabilitati': any(not p[1] and 'dizabilit' in p[0].lower() for p in preturi),
        'epuizat': 'SoldOut' in str((ld.get('offers') or {}).get('availability')), 'anulat': anulat(ld)}


def iabilet(citeste):
    pagina = citeste(IABILET)
    adrese = dict.fromkeys(re.findall(r'<a href="(/bilete-[^"?]+-\d+/)[^"]*"\s+class="title"', pagina))
    if not adrese:
        raise ValueError('lista de evenimente nu mai are forma știută')
    for cale in adrese:
        url = 'https://m.iabilet.ro' + cale
        yield url, lambda url=url: iabilet_detalii(citeste(url))


def ticketstore_detalii(pagina):
    ld = eveniment_ld(pagina)
    loc = ld.get('location') or {}
    oferte = ld.get('offers') or []
    return {
        'titlu': curat_titlu(ld['name']), 'start': ora_locala(ld['startDate']), 'loc': loc.get('name') or '',
        'adresa': re.sub(r'\s*Nr\.\s*', ' ', (loc.get('address') or {}).get('streetAddress') or ''),
        'fel': 'comedie' if re.search(r'(?i)stand-?up|comed', f'{ld["name"]} {ld["@type"]}') else 'teatru' if ld['@type'] == 'TheaterEvent' else 'concert',
        'preturi': [[nume_bilet(o['name']), lei(o['price'])] for o in (oferte if isinstance(oferte, list) else [oferte]) if o.get('name') and o.get('price')],
        'anulat': anulat(ld)}


def ticketstore(citeste):
    lista = next((o['itemListElement'] for o in json_ld(citeste(TICKETSTORE)) if o.get('@type') == 'ItemList'), None)
    if lista is None:
        raise ValueError('lista de evenimente nu mai are forma știută')
    for rand in lista:
        yield rand['url'], lambda url=rand['url']: ticketstore_detalii(citeste(url))


def bilete_detalii(pagina):
    ld = eveniment_ld(pagina)
    organizator = next((o['name'] for o in json_ld(pagina) if o.get('@id') == (ld.get('organizer') or {}).get('@id') and o.get('name')), '')
    # la Geo Saizescu, ce nu vinde un teatru sau Filarmonica e film
    return {'titlu': curat_titlu(ld['name']), 'start': ora_locala(ld['startDate']), 'loc': (ld.get('location') or {}).get('name') or '',
            'fel': 'teatru' if 'teatr' in organizator.lower() else 'concert' if 'filarmonic' in organizator.lower() else 'film',
            'preturi': [], 'anulat': anulat(ld)}


def bilete_geo(citeste):
    pagina = citeste(BILETE_GEO)
    if 'cinema-geo-saizescu' not in pagina:
        raise ValueError('pagina sălii nu mai are forma știută')
    for cale in dict.fromkeys(re.findall(r'href="(/en/tickets/[A-Z0-9]{8,}/[^"]+)"', pagina)):
        yield 'https://www.bilete.ro' + cale.replace('/en/tickets/', '/bilete/'), lambda cale=cale: bilete_detalii(citeste('https://www.bilete.ro' + cale))


# Ordinea contează: titlul, ora de final și descrierea vin de la primul care are evenimentul.
SURSE = {
    'ariel': ('Teatrul Ariel', ariel), 'filarmonica': ('Filarmonica', filarmonica), 'iabilet': ('iaBilet', iabilet),
    'ticketstore': ('Ticketstore', ticketstore), 'bilete': ('Bilete.ro', bilete_geo)}
CASE_DE_BILETE = ('iabilet', 'ticketstore', 'bilete')


def citeste_surse(surse, citeste, azi):
    """{sursă: (evenimente viitoare, a fost citită întreagă)} și lista problemelor."""
    rezultat, probleme = {}, []
    for cheie, (_, functie) in surse.items():
        gasite, intreaga = [], True
        try:
            for url, detalii in functie(citeste):
                try:
                    eveniment = detalii()
                    if not eveniment['start'] or not eveniment['titlu']:
                        raise ValueError('lipsește data sau titlul')
                    if max(eveniment['start'], eveniment.get('sfarsit') or '')[:10] >= azi:
                        gasite.append({**eveniment, 'url': url, 'sursa': cheie})
                except Exception as eroare:
                    intreaga = False
                    probleme.append(f'{cheie}: {url}: {type(eroare).__name__}: {eroare}')
        except Exception as eroare:
            intreaga = False
            probleme.append(f'{cheie}: {type(eroare).__name__}: {eroare}')
        rezultat[cheie] = (gasite, intreaga)
    return rezultat, probleme


def gaseste_loc(nume, locuri):
    return next((l['id'] for l in locuri if re.search(l['recunoaste'], nume, re.I)), '')


def cheie(eveniment):
    return f'{eveniment["start"]}|{eveniment.get("loc") or slug(eveniment.get("loc_nume") or "")}'


def uneste(rezultate, ghid, vechi, azi):
    """Evenimentele de azi încolo, câte unul pentru fiecare sală și oră."""
    grupe = {}
    for sursa in SURSE:
        for e in rezultate.get(sursa, ([], True))[0]:
            rand = {**e, 'loc': gaseste_loc(e['loc'], ghid['locuri']), 'loc_nume': e['loc']}
            grupe.setdefault(cheie(rand), []).append(rand)
    vechi_pe_cheie = {cheie(e): e for e in vechi}
    evenimente = []
    for k, randuri in grupe.items():
        if any(r.get('anulat') for r in randuri):
            continue
        intreg = {}
        for r in randuri:
            for camp in ('titlu', 'fel', 'start', 'sfarsit', 'acces', 'loc', 'loc_nume', 'adresa', 'organizator', 'interpreti', 'program', 'durata', 'intrare'):
                if r.get(camp) and not intreg.get(camp):
                    intreg[camp] = r[camp]
        intreg['gratuit_dizabilitati'] = any(r.get('gratuit_dizabilitati') for r in randuri)
        for c in ghid['completari']:
            if any(c['url'] in r['url'] for r in randuri):
                intreg.update({camp: v for camp, v in c.items() if camp != 'url'})
        bilete = [{'vanzator': SURSE[r['sursa']][0], 'url': r['url'], 'preturi': r['preturi'], 'epuizat': bool(r.get('epuizat')),
                   'comision': r['sursa'] != 'bilete'} for r in randuri if r['sursa'] in CASE_DE_BILETE]
        intreg['interpreti'] = oameni_noi(intreg.get('interpreti') or [], intreg['titlu'])
        organizatori = [r for r in randuri if r['sursa'] not in CASE_DE_BILETE]
        for r in organizatori:
            if r['preturi']:
                intreg['preturi'] = r['preturi']
            if r.get('bilete') and not any(b['vanzator'] == 'Bilete.ro' for b in bilete):
                bilete.append({'vanzator': 'Bilete.ro', 'url': r['bilete'][0], 'preturi': [], 'epuizat': False, 'comision': False})
        intreg['bilete'] = bilete
        prima = (organizatori or randuri)[0]
        intreg['sursa'] = {'nume': SURSE[prima['sursa']][0], 'url': prima['url']}
        intreg['surse'] = sorted({r['sursa'] for r in randuri})
        intreg['id'] = (vechi_pe_cheie.get(k) or {}).get('id') or f'{slug(intreg["titlu"])[:60].strip("-")}-{intreg["start"][:10]}'
        intreg['verificat'] = azi
        evenimente.append({c: v for c, v in intreg.items() if v not in ('', None, [], False)})
    # o sursă care nu a răspuns nu șterge ce știam de la ea
    cazute = {s for s, (_, intreaga) in rezultate.items() if not intreaga}
    anulate = {k for k, randuri in grupe.items() if any(r.get('anulat') for r in randuri)}
    evenimente += [e for k, e in vechi_pe_cheie.items() if k not in grupe and k not in anulate and cazute & set(e['surse'])
                   and max(e['start'], e.get('sfarsit') or '')[:10] >= azi]
    return sorted(evenimente, key=lambda e: (e['start'], e['titlu']))


def verifica_locuri(ghid, citeste, vechi, azi):
    """Ziua în care telefonul și prețurile fiecărei săli au fost regăsite la sursă."""
    rezultat, probleme = dict(vechi), []
    for loc in ghid['locuri']:
        sursa = loc['sursa']
        try:
            pagina = citeste(sursa['url'])
            text, cifre = ' '.join(html.unescape(pagina).split()) + text_simplu(pagina), re.sub(r'[^\d<]', '', pagina)
            lipsa = [t['numar'] for t in loc.get('telefoane') or [] if t['numar'] not in cifre]
            lipsa += [f for f in sursa.get('texte') or [] if not any(v in text for v in f.split('|'))]
            if lipsa:
                raise ValueError('nu mai găsesc ' + ', '.join(lipsa))
            rezultat[loc['id']] = azi
        except Exception as eroare:
            probleme.append(f'{loc["nume"]}: {sursa["url"]}: {eroare}')
    return rezultat, probleme


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actualizeaza', action='store_true')
    args = parser.parse_args()
    ghid = json.loads(GHID.read_text(encoding='utf-8'))
    vechi = json.loads(PROGRAM.read_text(encoding='utf-8')) if PROGRAM.exists() else {}
    acum = datetime.now(ORA_ROMANIEI)
    azi = acum.date().isoformat()

    rezultate, probleme = citeste_surse(SURSE, citeste, azi)
    nou = {'evenimente': uneste(rezultate, ghid, vechi.get('evenimente') or [], azi)}
    nou['locuri'], altele = verifica_locuri(ghid, citeste, vechi.get('locuri') or {}, azi)
    probleme += altele
    try:
        nou['cinema'] = {'la': acum.isoformat(timespec='minutes'), **cinema(
            json.loads(citeste(f'{CINEMA_CITY}dates/in-cinema/{CINEMA_ID}/until/{acum.year + 1}-12-31?attr=&lang=ro_RO')),
            lambda zi: json.loads(citeste(f'{CINEMA_CITY}film-events/in-cinema/{CINEMA_ID}/at-date/{zi}?attr=&lang=ro_RO')))}
    except Exception as eroare:
        probleme.append(f'cinema: {type(eroare).__name__}: {eroare}')
        nou['cinema'] = vechi.get('cinema') or {}
    for rand in probleme:
        print('::warning::' + rand)
    for e in nou['evenimente']:
        print(e['start'], '|', e['titlu'], '|', e.get('fel'), '|', e.get('loc') or e.get('loc_nume'), '|', ', '.join(b['vanzator'] for b in e.get('bilete') or []))
    print(f'{len(nou["evenimente"])} evenimente, {len((nou["cinema"].get("filme") or {}))} filme')
    citite = sum(intreaga for _, intreaga in rezultate.values())
    if args.actualizeaza and (citite or nou['cinema'] != (vechi.get('cinema') or {})):
        PROGRAM.write_text(json.dumps(nou, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    elif args.actualizeaza:
        print('::warning::Nicio sursă nu a răspuns; fișierul rămâne cum era.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
