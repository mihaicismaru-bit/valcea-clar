#!/usr/bin/env python3
"""Postează pe Facebook și Instagram articolele VÂLCEA CLAR publicate de redacție.

Citește editorial/social/<id>.json (scrise de integreaza.py la publicare) și ține
evidența postărilor în <stare>/postate.json, pe ramura redactie-stare.

Două etape, ca Instagram să găsească imaginea la o adresă publică:
    python3 scripts/social.py carduri --stare stare    # face cardurile 1080x1350
    (workflow-ul urcă ramura de stare pe GitHub)
    python3 scripts/social.py posteaza --stare stare   # postează pe Facebook și Instagram

Postează doar după ce pagina articolului răspunde pe valceaclar.ro, cel mult
MAX_PE_RULARE articole pe rulare și nimic mai vechi de MAX_VECHIME_ORE.
Tokenul de pagină vine din META_PAGE_TOKEN; fără el, nu face nimic.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOCIAL = ROOT / 'editorial' / 'social'
PAUZA = ROOT / 'sync' / 'pauza'
GRAPH = 'https://graph.facebook.com/v26.0'
USER_AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/despre/)'
MAX_PE_RULARE = 3
MAX_VECHIME_ORE = 72
MAX_INCERCARI = 3

HARTIE, CERNEALA, ACCENT, GRI = (245, 242, 236), (23, 22, 19), (140, 34, 48), (109, 105, 98)
FONTURI = {
    'serif_bold': ['/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'],
    'sans': ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'],
    'sans_bold': ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'],
}


def citeste_json(path: Path, implicit):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return implicit


def _font(tip: str, marime: int):
    from PIL import ImageFont
    for cale in FONTURI[tip]:
        if Path(cale).exists():
            return ImageFont.truetype(cale, marime)
    return ImageFont.load_default(size=marime)


def _rupe(text: str, font, latime: int, draw) -> list[str]:
    cuvinte, linii, linie = text.split(), [], ''
    for c in cuvinte:
        proba = f'{linie} {c}'.strip()
        if draw.textlength(proba, font=font) <= latime:
            linie = proba
        else:
            if linie:
                linii.append(linie)
            linie = c
    if linie:
        linii.append(linie)
    return linii


def deseneaza_card(art: dict, destinatie: Path) -> Path:
    """Card 4:5 pentru Instagram: bandă VÂLCEA CLAR, secțiune, titlu, șapou, adresa site-ului."""
    from PIL import Image, ImageDraw
    W, H, M = 1080, 1350, 88
    img = Image.new('RGB', (W, H), HARTIE)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 150], fill=ACCENT)
    d.text((M, 75), 'VÂLCEA CLAR', font=_font('serif_bold', 64), fill=(255, 255, 255), anchor='lm')
    d.text((M, 236), art.get('section', '').upper(), font=_font('sans_bold', 34), fill=ACCENT, anchor='ls')
    y = 300
    for marime in (84, 74, 64, 56):
        f_titlu = _font('serif_bold', marime)
        linii = _rupe(art['headline'], f_titlu, W - 2 * M, d)
        if len(linii) <= 6:
            break
    for linie in linii[:7]:
        d.text((M, y), linie, font=f_titlu, fill=CERNEALA)
        y += int(marime * 1.18)
    y += 36
    d.line([M, y, M + 140, y], fill=ACCENT, width=6)
    y += 40
    f_dek = _font('sans', 38)
    for linie in _rupe(art.get('dek', ''), f_dek, W - 2 * M, d)[:6]:
        if y > H - 200:
            break
        d.text((M, y), linie, font=f_dek, fill=GRI)
        y += 52
    d.line([M, H - 130, W - M, H - 130], fill=(215, 209, 199), width=2)
    d.text((M, H - 72), 'valceaclar.ro', font=_font('sans_bold', 40), fill=CERNEALA, anchor='ls')
    d.text((W - M, H - 72), 'Ce se întâmplă. Ce știm. Ce contează.', font=_font('sans', 28), fill=GRI, anchor='rs')
    destinatie.parent.mkdir(parents=True, exist_ok=True)
    img.save(destinatie, 'JPEG', quality=90)
    return destinatie


# ---------------------------------------------------------------- Graph API

def graph(metoda: str, cale: str, token: str, **parametri) -> dict:
    parametri['access_token'] = token
    date = urllib.parse.urlencode(parametri).encode()
    if metoda == 'GET':
        req = urllib.request.Request(f'{GRAPH}/{cale}?{date.decode()}', headers={'User-Agent': USER_AGENT})
    else:
        req = urllib.request.Request(f'{GRAPH}/{cale}', data=date, method='POST', headers={'User-Agent': USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        try:
            eroare = json.loads(err.read().decode()).get('error', {})
        except Exception:
            eroare = {}
        # Fără token sau alte date sensibile în mesaj: doar codul și tipul erorii.
        raise RuntimeError(f'Graph {err.code}: cod {eroare.get("code")}/{eroare.get("error_subcode")} '
                           f'{eroare.get("type", "")}'.strip()) from None


def pagina_live(url: str) -> bool:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT}, method='GET')
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            return resp.status == 200
    except Exception:
        return False


def asteapta_pagina(url: str, dormi=time.sleep) -> bool:
    """Verifică pagina; cu SOCIAL_ASTEAPTA_MIN > 0 reîncearcă la 30 s, cât durează publicarea."""
    termen = time.monotonic() + 60 * float(os.environ.get('SOCIAL_ASTEAPTA_MIN', '0') or 0)
    while True:
        if pagina_live(url):
            return True
        if time.monotonic() >= termen:
            return False
        dormi(30)


def posteaza_facebook(pagina_id: str, token: str, art: dict) -> str:
    r = graph('POST', f'{pagina_id}/feed', token, message=art['facebook'], link=art['url'])
    return r['id']


def posteaza_instagram(ig_id: str, token: str, art: dict, imagine_url: str, asteapta=time.sleep) -> str:
    legenda = f'{art["instagram"]}\n\nArticolul complet pe valceaclar.ro (link în bio).'
    container = graph('POST', f'{ig_id}/media', token, image_url=imagine_url, caption=legenda)['id']
    for _ in range(12):
        stare = graph('GET', container, token, fields='status_code').get('status_code')
        if stare == 'FINISHED':
            break
        if stare in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram nu a procesat imaginea ({stare})')
        asteapta(5)
    return graph('POST', f'{ig_id}/media_publish', token, creation_id=container)['id']


# ---------------------------------------------------------------- rulare

def de_postat(postate: dict, acum: datetime) -> list[dict]:
    rezultat = []
    for f in sorted(SOCIAL.glob('*.json')):
        art = json.loads(f.read_text(encoding='utf-8'))
        evidenta = postate.get(art['id'], {})
        if evidenta.get('facebook') and evidenta.get('instagram'):
            continue
        if evidenta.get('incercari', 0) >= MAX_INCERCARI:
            continue
        publicat = datetime.fromisoformat(art['published'])
        if acum - publicat > timedelta(hours=MAX_VECHIME_ORE):
            continue
        rezultat.append(art)
    return sorted(rezultat, key=lambda a: a['published'])


def carduri(stare: Path) -> int:
    postate = citeste_json(stare / 'postate.json', {})
    for art in de_postat(postate, datetime.now(timezone.utc)):
        cale = stare / 'carduri' / f'{art["id"]}.jpg'
        if not cale.exists():
            deseneaza_card(art, cale)
            print(f'Card: {cale.name}')
    return 0


def _simplu(text: str) -> str:
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower()) if c.isalnum())


def deschide_pagina(token: str) -> tuple[dict, str]:
    """Primește un token de pagină sau de utilizator; întoarce (pagina, tokenul paginii).

    Cu un token de utilizator alege din me/accounts pagina VÂLCEA CLAR (sau
    META_PAGE_ID, sau singura pagină) și folosește tokenul ei de pagină.
    """
    campuri = 'id,name,instagram_business_account{id,username}'
    try:
        conturi = graph('GET', 'me/accounts', token, fields=campuri + ',access_token').get('data') or []
    except RuntimeError:
        conturi = []
    if not conturi:
        return graph('GET', 'me', token, fields=campuri), token
    dorita = os.environ.get('META_PAGE_ID', '')
    alese = ([p for p in conturi if p['id'] == dorita] if dorita else []) \
        or [p for p in conturi if 'valceaclar' in _simplu(p.get('name', ''))] \
        or (conturi if len(conturi) == 1 else [])
    if not alese:
        nume = ', '.join(p.get('name', '?') for p in conturi)
        raise RuntimeError(f'Tokenul vede mai multe pagini ({nume}); setează META_PAGE_ID.')
    pagina = alese[0]
    return pagina, pagina.pop('access_token')


def posteaza(stare: Path, token: str, repo: str) -> int:
    postate = citeste_json(stare / 'postate.json', {})
    lista = de_postat(postate, datetime.now(timezone.utc))[:MAX_PE_RULARE]
    if not lista:
        print('Nimic de postat.')
        return 0
    pagina, token = deschide_pagina(token)
    ig_id = (pagina.get('instagram_business_account') or {}).get('id')
    print(f'Pagina: {pagina.get("name")} ({pagina["id"]}); Instagram: {ig_id or "nelegat"}')
    for art in lista:
        evidenta = postate.setdefault(art['id'], {})
        if not asteapta_pagina(art['url']):
            print(f'Încă nu e pe site, aștept: {art["url"]}')
            continue
        evidenta['incercari'] = evidenta.get('incercari', 0) + 1
        try:
            if not evidenta.get('facebook') and art.get('facebook'):
                evidenta['facebook'] = posteaza_facebook(pagina['id'], token, art)
                print(f'Facebook: {art["headline"]}')
            if ig_id and not evidenta.get('instagram') and art.get('instagram'):
                imagine = f'https://raw.githubusercontent.com/{repo}/redactie-stare/carduri/{art["id"]}.jpg'
                evidenta['instagram'] = posteaza_instagram(ig_id, token, art, imagine)
                print(f'Instagram: {art["headline"]}')
            evidenta.pop('eroare', None)
        except Exception as err:
            evidenta['eroare'] = str(err)[:200]
            print(f'Eroare la {art["id"]}: {evidenta["eroare"]}')
        evidenta['ultima_incercare'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    (stare / 'postate.json').write_text(json.dumps(postate, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


def verifica(token: str) -> int:
    """Arată ce pagină și ce cont de Instagram deschide tokenul, fără să posteze."""
    pagina, _ = deschide_pagina(token)
    ig = pagina.get('instagram_business_account') or {}
    print(f'Pagina: {pagina.get("name")} ({pagina.get("id")})')
    print(f'Instagram: @{ig["username"]} ({ig["id"]})' if ig else 'Instagram: nelegat de pagină')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('etapa', choices=['carduri', 'posteaza', 'verifica'])
    ap.add_argument('--stare', type=Path)
    args = ap.parse_args(argv)
    if PAUZA.exists():
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    if args.etapa != 'verifica' and args.stare is None:
        ap.error('--stare e obligatoriu pentru carduri și posteaza')
    if args.etapa == 'carduri':
        return carduri(args.stare)
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        print('Secretul META_PAGE_TOKEN lipsește; nu postez nimic.')
        return 0
    if args.etapa == 'verifica':
        return verifica(token)
    return posteaza(args.stare, token, os.environ.get('GITHUB_REPOSITORY', 'mihaicismaru-bit/valcea-clar'))


if __name__ == '__main__':
    sys.exit(main())
