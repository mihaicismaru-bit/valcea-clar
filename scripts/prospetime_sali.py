#!/usr/bin/env python3
"""Reverificarea săptămânală a ghidului de săli (content/sali.json).

Fiecare telefon, program, preț sau dotare se caută din nou la sursa lui: numărul, respectiv fragmentele din
`sursa.texte` (variantele se despart prin „|”). Când informația e scrisă într-o imagine de pe Instagram
(`sursa.imagine`), se verifică doar că postarea mai e publică. Ce se regăsește primește data de azi; ce nu, își păstrează data
veche și dispare de pe site după TERMEN zile. Un preț schimbat la sursă nu se mai regăsește, deci nu rămâne greșit.

  python3 scripts/prospetime_sali.py                 arată ce s-a regăsit
  python3 scripts/prospetime_sali.py --actualizeaza  scrie datele noi
"""
import argparse
import html
import json
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

from ghid_fitness import FAPTE
from localuri_verifica import telefoane
from prospetime import citeste
from social import deschide_pagina
from vedete import cont_public

SALI = Path(__file__).resolve().parents[1] / 'content' / 'sali.json'


def simplu(text):
    return re.sub(r'\s+', ' ', html.unescape(text))


def pagina(url, citeste=citeste):
    """Sursa paginii și textul ei fără etichete; la site-urile făcute din JavaScript, și pachetul cu texte."""
    brut = citeste(url)
    if len(re.sub(r'<script.*?</script>|<style.*?</style>|<[^>]+>', '', brut, flags=re.S).strip()) < 300:
        brut += ''.join(citeste(urljoin(url, cale)) for cale in re.findall(r'src="([^"]+/index-[\w-]+\.js)"', brut))
    return simplu(brut) + '\n' + simplu(re.sub(r'<[^>]+>', ' ', brut))


def pagini_instagram(conturi, token):
    """Descrierea fiecărui cont și ultimele postări, prin API-ul oficial."""
    ig_id = deschide_pagina(token)[0]['instagram_business_account']['id']
    texte = {}
    for cont in conturi:
        try:
            date_cont = cont_public(ig_id, token, cont)
        except Exception as eroare:
            print(f'@{cont}: {eroare}', file=sys.stderr)
            continue
        texte[f'https://www.instagram.com/{cont}/'] = simplu(date_cont.get('biography') or '')
        for postare in (date_cont.get('media') or {}).get('data') or []:
            texte[postare['permalink']] = simplu(postare.get('caption') or '')
    return texte


def reverifica(sali, azi, texte):
    """`texte` = {url: textul sursei}. Întoarce ce nu s-a regăsit."""
    lipsa = []
    for sala in sali:
        for t in sala.get('telefoane') or []:
            if t['numar'] in set(telefoane(texte.get(t['url'], ''))):
                t['verificat'] = azi.isoformat()
            else:
                lipsa.append(f'{sala["nume"]}: {t["numar"]} nu se regăsește la {t["url"]}')
        for cheie in FAPTE:
            if cheie not in sala:
                continue
            sursa = sala[cheie]['sursa']
            text = texte.get(sursa['url'], '')
            # scris într-o imagine: ne uităm doar dacă postarea mai e publică
            text = text or ('postare' if sursa.get('imagine') and sursa['url'] in texte else '')
            lipsesc = [f for f in sursa.get('texte', []) if not any(v in text for v in f.split('|'))]
            if text and not lipsesc:
                sala[cheie]['verificat'] = azi.isoformat()
            else:
                lipsa.append(f'{sala["nume"]}: {cheie} nu se regăsește la {sursa["url"]} ({", ".join(lipsesc)})')
    return lipsa


def surse(sali):
    return {t['url'] for s in sali for t in s.get('telefoane') or []} | {s[c]['sursa']['url'] for s in sali for c in FAPTE if c in s}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--actualizeaza', action='store_true')
    args = parser.parse_args()
    doc = json.loads(SALI.read_text(encoding='utf-8'))
    adrese = surse(doc['sali'])

    def incearca(url):
        try:
            return pagina(url)
        except Exception as eroare:
            print(f'{url}: {eroare}', file=sys.stderr)
            return ''

    site_uri = sorted(a for a in adrese if 'instagram.com' not in a)
    with ThreadPoolExecutor(6) as grup:
        texte = dict(zip(site_uri, grup.map(incearca, site_uri)))
    if token := os.environ.get('META_PAGE_TOKEN'):
        texte |= pagini_instagram(sorted({s['instagram'] for s in doc['sali'] if s.get('instagram')}), token)
    else:
        print('lipsește META_PAGE_TOKEN, sursele de pe Instagram nu se verifică', file=sys.stderr)
    lipsa = reverifica(doc['sali'], datetime.now(ZoneInfo('Europe/Bucharest')).date(), texte)
    for rand in lipsa:
        print('LIPSĂ', rand)
    print(f'{len(lipsa)} informații neregăsite din {sum(len(s.get("telefoane") or []) + sum(c in s for c in FAPTE) for s in doc["sali"])}')
    if args.actualizeaza:
        SALI.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
