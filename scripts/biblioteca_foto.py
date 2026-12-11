#!/usr/bin/env python3
"""Construiește biblioteca de fotografii reale de context (editorial/foto_context.json)
din Wikimedia Commons: pentru fiecare localitate din județul Vâlcea alege o fotografie
cu licență liberă (CC0, CC BY, CC BY-SA sau domeniu public), cu autor și link.

Rulează în GitHub Actions (are acces la Commons). Intrările existente, inclusiv pozele
proprii ale redacției (`fisier`), se păstrează; se adaugă doar localități noi.

    python3 scripts/biblioteca_foto.py
"""
from __future__ import annotations

import html
import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BIBLIOTECA = ROOT / 'editorial' / 'foto_context.json'
API = 'https://commons.wikimedia.org/w/api.php'
UA = 'VALCEA-CLAR-foto-context/1.0 (https://valceaclar.ro/)'
CATEGORII = ['Category:Communes in Vâlcea County', 'Category:Cities in Vâlcea County',
             'Category:Towns in Vâlcea County']
# Municipiile și orașele au categorii proprii, în afara listelor de comune.
ORASE = ['Category:Râmnicu Vâlcea', 'Category:Drăgășani', 'Category:Băbeni', 'Category:Băile Govora',
         'Category:Băile Olănești', 'Category:Bălcești', 'Category:Berbești', 'Category:Brezoi',
         'Category:Călimănești', 'Category:Horezu', 'Category:Ocnele Mari']
LICENTE = re.compile(r'^(CC0|CC BY(-SA)? [0-9.]+|Public domain|PD.*)$', re.I)
EVITA = re.compile(r'(map|harta|hartă|locator|coat|stema|logo|flag|steag|svg|diagram|plan|scan|document|'
                   r'portrait|people|oameni|occupation|war|soldier|sun|papusa|frumoase|q[0-9]{4,})', re.I)


def api(**p) -> dict:
    p.update(format='json', formatversion='2')
    url = f'{API}?{urllib.parse.urlencode(p)}'
    for incercare in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60) as r:
                return json.loads(r.read().decode())
        except Exception:
            time.sleep(2 + incercare * 3)
    return {}


def simplu(text: str) -> str:
    return unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()


def subcategorii(cat: str) -> list[str]:
    r = api(action='query', list='categorymembers', cmtitle=cat, cmtype='subcat', cmlimit='500')
    return [m['title'] for m in r.get('query', {}).get('categorymembers', [])]


def nume_localitate(cat: str) -> str:
    nume = cat.split(':', 1)[1]
    nume = re.split(r',| \(', nume)[0].strip()
    return re.sub(r'\s+(commune|town|city|municipality)$', '', nume, flags=re.I).strip()


def fotografii(cat: str) -> list[dict]:
    r = api(action='query', generator='categorymembers', gcmtitle=cat, gcmtype='file', gcmlimit='50',
            prop='imageinfo', iiprop='url|size|extmetadata|mime', iiurlwidth='1600')
    rezultat = []
    for pagina in r.get('query', {}).get('pages', []):
        info = (pagina.get('imageinfo') or [{}])[0]
        meta = info.get('extmetadata') or {}
        licenta = (meta.get('LicenseShortName') or {}).get('value', '')
        autor = html.unescape(re.sub('<[^>]+>', '', (meta.get('Artist') or {}).get('value', ''))).strip()
        titlu = pagina.get('title', '')
        if info.get('mime') not in ('image/jpeg', 'image/png') or EVITA.search(titlu):
            continue
        if not LICENTE.match(licenta.strip()) or not autor:
            continue
        w, h = info.get('width', 0), info.get('height', 0)
        if w < 1000 or h < 600 or not (1.2 <= w / h <= 2.0):
            continue
        an = re.search(r'(19|20)\d\d', (meta.get('DateTimeOriginal') or {}).get('value', '')
                       or (meta.get('DateTime') or {}).get('value', ''))
        rezultat.append({
            'titlu': titlu, 'w': w, 'an': an.group(0) if an else '',
            'url': f'https://commons.wikimedia.org/wiki/Special:Redirect/file/{urllib.parse.quote(titlu.split(":", 1)[1])}',
            'sursa': info.get('descriptionurl', ''),
            'credit': f'{autor[:60]} / Wikimedia Commons, {licenta}',
            'calitate': 'Quality images' in json.dumps(meta) or 'Featured' in json.dumps(meta),
        })
    rezultat.sort(key=lambda f: (f['calitate'], f['an'], f['w']), reverse=True)
    return rezultat


def main() -> int:
    doc = json.loads(BIBLIOTECA.read_text(encoding='utf-8'))
    existente = {simplu(c) for f in doc['fotografii'] for c in f.get('cuvinte', [])}
    adaugate = 0
    localitati = list(ORASE)
    for cat in CATEGORII:
        localitati += subcategorii(cat)
    for cat in sorted(set(localitati)):
        nume = nume_localitate(cat)
        if not nume or simplu(nume) in existente:
            continue
        alese = fotografii(cat)
        if not alese:  # pozele stau adesea în categoriile satelor sau ale monumentelor
            for sub in subcategorii(cat)[:12]:
                alese += fotografii(sub)
            alese.sort(key=lambda f: (f['calitate'], f['an'], f['w']), reverse=True)
        if not alese:
            print(f'Fără fotografie potrivită: {nume}')
            continue
        f = alese[0]
        cuvinte = sorted({nume.lower(), simplu(nume)})
        doc['fotografii'].append({
            'id': 'loc-' + re.sub(r'[^a-z0-9]+', '-', simplu(nume)).strip('-'),
            'url': f['url'], 'sursa': f['sursa'], 'credit': f['credit'], 'an': f['an'] or 'arhivă',
            'loc': nume, 'cuvinte': cuvinte,
            **({'general': True} if simplu(nume) == 'ramnicu valcea' else {}),
        })
        existente.add(simplu(nume))
        adaugate += 1
        print(f'Adăugat: {nume} ← {f["titlu"]}')
        time.sleep(0.5)
    BIBLIOTECA.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{adaugate} localități noi în bibliotecă ({len(doc["fotografii"])} în total).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
