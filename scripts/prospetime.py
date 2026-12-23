#!/usr/bin/env python3
"""Regulile de prospețime ale ghidului „Unde ieșim” și reverificarea săptămânală.

Regula: un telefon sau un program apare pe site doar dacă a fost regăsit la sursă în ultimele
TERMEN zile; altfel dispare singur, la următoarea construire. Datele din OpenStreetMap se socotesc
bune doar dacă fișa localului a fost editată în ultimul an, și numai pentru telefon: programul de acolo
s-a dovedit greșit față de site-ul localului, deci apare doar programul publicat de local. Meniul și prețul de azi au regula lor,
în scripts/meniuri.py și content/meniuri.js: apar numai în ziua în care au fost publicate.

  python3 scripts/prospetime.py                 arată ce s-a regăsit
  python3 scripts/prospetime.py --actualizeaza  scrie datele noi în content/restaurante.json
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from localuri_verifica import normalizeaza, telefoane
from social import deschide_pagina
from vedete import cont_public

ROOT = Path(__file__).resolve().parents[1]
GHID = ROOT / 'content' / 'restaurante.json'
AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'
TERMEN = 45
VARSTA_OSM = 365
OSM = re.compile(r'https://www\.openstreetmap\.org/((?:node|way|relation)/\d+)$')
CHEI_TELEFON = ('phone', 'contact:phone', 'contact:mobile', 'mobile')


def zile(de_la: str, azi: date) -> int:
    return (azi - date.fromisoformat(de_la)).days


def proaspat(verificat: str | None, azi: date) -> bool:
    return bool(verificat) and zile(verificat, azi) <= TERMEN


def curat(local: dict, azi: date) -> dict:
    """Localul fără telefoanele și programul care nu mai sunt verificate la zi."""
    bune = [t for t in local.get('telefoane') or [] if proaspat(t.get('verificat'), azi)]
    rezultat = {**local, 'telefoane': bune, 'confirmat': local['confirmat'] and bool(bune)}
    if not local.get('program_sursa') or not proaspat(local.get('program_verificat'), azi):
        rezultat.pop('program', None)
    return rezultat


def ultima(localuri: list[dict]) -> str:
    """Ziua celei mai recente reverificări."""
    return max(t.get('verificat', '') for local in localuri for t in local.get('telefoane') or [])


def citeste(url: str) -> str:
    cerere = urllib.request.Request(url, headers={'User-Agent': AGENT})
    with urllib.request.urlopen(cerere, timeout=30) as raspuns:
        return raspuns.read(8_000_000).decode('utf-8', 'replace')


def citeste_sursa(url: str) -> str:
    """Pagina de la sursă. Descrierea de pe Instagram vine prin API-ul oficial, nu din pagina web."""
    cont = re.match(r'https://www\.instagram\.com/([\w.]+)/$', url)
    if not cont:
        return citeste(url)
    token = os.environ.get('META_PAGE_TOKEN')
    if not token:
        raise RuntimeError('lipsește META_PAGE_TOKEN')
    ig_id = deschide_pagina(token)[0]['instagram_business_account']['id']
    return cont_public(ig_id, token, cont[1]).get('biography') or ''


def din_osm(iduri: set[str], azi: date, citeste=citeste) -> dict[str, dict]:
    """Etichetele fișelor care mai există și au fost editate în ultimul an."""
    fise = {}
    for fel in ('node', 'way', 'relation'):
        numere = sorted(i.split('/')[1] for i in iduri if i.startswith(fel + '/'))
        for i in range(0, len(numere), 100):
            adresa = f'https://api.openstreetmap.org/api/0.6/{fel}s.json?{fel}s={",".join(numere[i:i + 100])}'
            for el in json.loads(citeste(adresa))['elements']:
                if el.get('visible', True) and zile(el['timestamp'][:10], azi) <= VARSTA_OSM:
                    fise[f'{fel}/{el["id"]}'] = el.get('tags') or {}
    return fise


def reverifica(localuri: list[dict], azi: date, citeste=citeste_sursa) -> list[str]:
    """Pune data de azi pe ce se regăsește la sursă. Ce nu se regăsește își păstrează data veche și expiră."""
    iduri = {m[1] for local in localuri for t in local.get('telefoane') or [] if (m := OSM.match(t['url']))}
    fise = din_osm(iduri, azi, citeste)
    pagini = {t['url'] for local in localuri for t in local.get('telefoane') or [] if not OSM.match(t['url'])}

    def numere(url):
        try:
            text = citeste(url)
        except Exception as eroare:
            print(f'{url}: {eroare}', file=sys.stderr)
            return set()
        return set(telefoane(text))

    with ThreadPoolExecutor(6) as grup:
        gasite = dict(zip(pagini, grup.map(numere, pagini)))
    lipsa = []
    for local in localuri:
        for telefon in local.get('telefoane') or []:
            fisa = OSM.match(telefon['url'])
            if fisa:
                tags = fise.get(fisa[1], {})
                regasit = telefon['numar'] in {normalizeaza(n) for c in CHEI_TELEFON for n in re.split('[;,]', tags.get(c, ''))}
            else:
                regasit = telefon['numar'] in gasite[telefon['url']]
            if regasit:
                telefon['verificat'] = azi.isoformat()
            else:
                lipsa.append(f'{local["nume"]}: {telefon["numar"]} nu se regăsește la {telefon["url"]}')
        if sursa := local.get('program_sursa'):
            try:
                regasit = sursa['text'] in citeste(sursa['url'])
            except Exception as eroare:
                print(f'{sursa["url"]}: {eroare}', file=sys.stderr)
                regasit = False
            if regasit:
                local['program_verificat'] = azi.isoformat()
            else:
                lipsa.append(f'{local["nume"]}: programul nu se regăsește la {sursa["url"]}')
    return lipsa


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actualizeaza', action='store_true')
    parser.add_argument('--la-zi', action='store_true', help='iese cu 1 dacă ultima reverificare e mai veche de o săptămână')
    args = parser.parse_args()
    azi = datetime.now(ZoneInfo('Europe/Bucharest')).date()
    doc = json.loads(GHID.read_text(encoding='utf-8'))
    if args.la_zi:
        return int(zile(ultima(doc['localuri']), azi) >= 7)
    for rand in reverifica(doc['localuri'], azi):
        print('LIPSĂ', rand)
    curate = [curat(local, azi) for local in doc['localuri']]
    print(f'Pe site: {sum(bool(r["telefoane"]) for r in curate)} localuri cu telefon, {sum("program" in r for r in curate)} cu program')
    for local in doc['localuri']:
        date_noi = {t['numar']: t['verificat'] for t in local.get('telefoane') or [] if t.get('verificat')}
        if date_noi or local.get('program_verificat'):
            print('DATE', json.dumps([local['id'], date_noi, local.get('program_verificat')]))
    if args.actualizeaza:
        GHID.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
