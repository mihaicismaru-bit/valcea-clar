#!/usr/bin/env python3
"""Meniul zilei și postările de azi ale restaurantelor din ghid.

Citește doar ce se poate citi pe căi oficiale: conturile profesionale de Instagram ale localurilor,
prin Business Discovery (ca vedete.py), și magazinul online al localurilor care își datează meniul.
Paginile de Facebook nu se citesc de aici; pe site, cititorul le deschide în fereastra oficială Meta.

Scrie meniuri.json pe ramura redactie-stare. Pagina „Meniul zilei” îl ia direct de acolo, deci un
meniu nou apare fără republicarea site-ului, iar unul vechi e ascuns de browser după dată.
Nu copiază meniuri sau fotografii: păstrează localul, prețul, un citat scurt și linkul.
"""
import argparse
import html
import json
import os
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from social import USER_AGENT, deschide_pagina
from vedete import cont_public

ROOT = Path(__file__).resolve().parents[1]
ORA_ROMANIEI = ZoneInfo('Europe/Bucharest')
MENIU = re.compile(r'\bmeniu(?:l|ri|rile)?\s+(?:zilei|de\s+azi|de\s+ast[aă]zi|de\s+pr[aâ]nz)\b', re.I)
PRET = re.compile(r'(\d{2,3}(?:[.,]\d{1,2})?)\s*(?:de\s+)?(?:lei|ron)\b', re.I)
CITAT = 170


def citat(text: str) -> str:
    """Începutul textului, fără etichete, tăiat la un cuvânt întreg."""
    text = ' '.join(re.sub(r'#[^\s#]+', '', text or '').split())
    if len(text) <= CITAT:
        return text
    return text[:CITAT].rsplit(' ', 1)[0].rstrip(' ,.;:-') + '…'


def pret(text: str) -> str:
    """Prețul din text, doar când e unul singur; altfel nu alegem noi."""
    gasite = {p.replace('.', ',') for p in PRET.findall(text or '')}
    return f'{gasite.pop()} lei' if len(gasite) == 1 else ''


def din_instagram(local: dict, cont: dict, acum: datetime) -> list[dict]:
    """Postările de azi ale localului; cele care anunță meniul zilei sunt marcate."""
    randuri = []
    for postare in (cont.get('media') or {}).get('data') or []:
        moment = datetime.strptime(postare['timestamp'], '%Y-%m-%dT%H:%M:%S%z').astimezone(ORA_ROMANIEI)
        if moment.date() != acum.date():
            continue
        text = postare.get('caption') or ''
        meniu = bool(MENIU.search(text))
        randuri.append({
            'local': local['id'], 'nume': local['nume'], 'localitate': local['localitate'],
            'la': moment.isoformat(timespec='minutes'), 'meniu': meniu, 'pret': pret(text) if meniu else '',
            'text': citat(text), 'url': postare['permalink'], 'sursa': 'Instagram',
        })
    return randuri


def din_magazin(local: dict, produse: list, acum: datetime) -> list[dict]:
    """Meniul din magazinul online, doar dacă imaginea lui poartă data de azi."""
    azi = acum.date().isoformat()
    for produs in produse:
        if not any(azi in f'{img.get("name")} {img.get("src")}' for img in produs.get('images') or []):
            continue
        interval = produs['prices'].get('price_range') or {}
        zecimale = 10 ** int(produs['prices'].get('currency_minor_unit', 2))
        capete = [interval.get('min_amount') or produs['prices']['price'], interval.get('max_amount')]
        capete = [f'{int(c) / zecimale:.2f}'.replace('.', ',').removesuffix(',00') for c in capete if c]
        return [{
            'local': local['id'], 'nume': local['nume'], 'localitate': local['localitate'],
            'la': acum.isoformat(timespec='minutes'), 'meniu': True, 'pret': '–'.join(dict.fromkeys(capete)) + ' lei',
            'text': 'Meniul de azi e publicat pe site-ul restaurantului.', 'url': produs['permalink'], 'sursa': 'site',
        }]
    return []


def confirmari(localuri: list[dict], vechi: dict, randuri: list[dict], platforma: str, acum: datetime) -> dict:
    """Ultima zi în care fiecare local a fost găsit cu meniul zilei; pagina le ascunde pe cele mai vechi de 7 zile."""
    azi = acum.date().isoformat()
    gasiti = {r['local'] for r in randuri if r['meniu']}
    gasiti |= {local['id'] for local in localuri
               if (nume := (local.get('meniul_zilei') or {}).get('papadream')) and nume.lower() in platforma.lower()}
    return {**vechi, **dict.fromkeys(sorted(gasiti), azi)}


def lista_platformei(pagina: str) -> str:
    """Doar lista restaurantelor cu meniul zilei, fără recomandările din josul paginii."""
    text = ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', pagina))).split())
    lista = re.search(r'Rezultate gasite(.*?)(?:Preparate Populare|$)', text)
    return lista[1] if lista else ''


def citeste_platforma() -> str:
    """Lista publică a restaurantelor cu meniul zilei de pe PapaDream; luăm din ea doar cine are meniu."""
    try:
        cerere = urllib.request.Request('https://www.papadream.ro/meniul-zilei', headers={'User-Agent': USER_AGENT})
        with urllib.request.urlopen(cerere, timeout=20) as raspuns:
            return lista_platformei(raspuns.read(5_000_000).decode('utf-8', 'replace'))
    except OSError as eroare:
        print(f'PapaDream: {eroare}', file=sys.stderr)
        return ''


def citeste_json(url: str):
    cerere = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(cerere, timeout=20) as raspuns:
        return json.loads(raspuns.read(3_000_000))


def aduna(localuri: list[dict], acum: datetime, cont, produse) -> tuple[list[dict], int]:
    """Întoarce rândurile, cele mai noi întâi, și câte surse au răspuns."""
    sarcini = [(din_instagram, local, cont, local['instagram']) for local in localuri if local.get('instagram')]
    sarcini += [(din_magazin, local, produse, local['meniul_zilei']['api']) for local in localuri
                if (local.get('meniul_zilei') or {}).get('api')]

    def una(sarcina):
        functie, local, citeste, adresa = sarcina
        try:
            return functie(local, citeste(adresa), acum)
        except Exception as eroare:
            print(f'{local["nume"]}: {eroare}', file=sys.stderr)
            return None

    with ThreadPoolExecutor(4) as grup:
        rezultate = list(grup.map(una, sarcini))
    randuri = [rand for rezultat in rezultate for rand in rezultat or []]
    return sorted(randuri, key=lambda r: r['la'], reverse=True), sum(r is not None for r in rezultate)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stare', type=Path, help='folderul ramurii redactie-stare; fără el doar afișează')
    args = parser.parse_args(argv)
    token = os.environ.get('META_PAGE_TOKEN', '')
    localuri = json.loads((ROOT / 'content' / 'restaurante.json').read_text(encoding='utf-8'))['localuri']
    if token:
        ig_id = deschide_pagina(token)[0]['instagram_business_account']['id']
    else:
        print('Lipsește META_PAGE_TOKEN; citesc doar site-urile.')
        localuri = [{**local, 'instagram': ''} for local in localuri]
    acum = datetime.now(timezone.utc).astimezone(ORA_ROMANIEI)
    randuri, raspunsuri = aduna(localuri, acum, lambda nume: cont_public(ig_id, token, nume), citeste_json)
    print(f'{raspunsuri} surse citite, {len(randuri)} postări de azi, {sum(r["meniu"] for r in randuri)} cu meniul zilei')
    for rand in randuri:
        print(f'- {rand["la"]} {rand["nume"]} {"MENIU " + rand["pret"] if rand["meniu"] else ""}: {rand["text"]}')
    if not raspunsuri:
        return 1  # nu ștergem ce era bun din cauza unei pene
    # „publicari” = localul și-a anunțat singur meniul; „confirmari” ține și ce am găsit pe PapaDream
    fisier = args.stare / 'meniuri.json' if args.stare else None
    stare = json.loads(fisier.read_text(encoding='utf-8')) if fisier and fisier.exists() else {}
    vechi = stare.get('confirmari', {})
    # lista PapaDream se citește o dată pe zi
    azi = acum.date().isoformat()
    are_azi = sum(1 for local in localuri if (local.get('meniul_zilei') or {}).get('papadream') and vechi.get(local['id']) == azi)
    dovezi = confirmari(localuri, vechi, randuri, '' if are_azi > 1 else citeste_platforma(), acum)
    publicari = {**stare.get('publicari', {}), **{r['local']: azi for r in randuri if r['meniu']}}
    print('Cu meniul zilei:', ', '.join(f'{k} {v}' for k, v in dovezi.items()))
    if fisier:
        fisier.write_text(
            json.dumps({'actualizat': acum.isoformat(timespec='minutes'), 'postari': randuri, 'confirmari': dovezi, 'publicari': publicari}, ensure_ascii=False, indent=1) + '\n',
            encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
