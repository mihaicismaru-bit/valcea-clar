#!/usr/bin/env python3
"""Reels VÂLCEA CLAR: un videoclip vertical pentru cele mai importante știri ale zilei,
publicat ca Reel pe pagina de Facebook și pe Instagram.

    python3 scripts/reels.py proba --id <articol> --iesire reels/   # doar videoclipul
    python3 scripts/reels.py posteaza --stare stare --iesire reels/ # alege, face, publică

Reguli:
- doar știri cu fotografie reală (fotografia verificată a articolului de pe site,
  apoi fotografia oficială a sursei sau o fotografie de context reală), cu credit;
  fără ilustrații AI, fără voce, fără fețe generate;
- cel mult `max_pe_zi` Reels pe zi (ora României) și unul pe rulare, alese după
  secțiune (urgențe și siguranță întâi) și apoi cele mai noi;
- nimic dacă editorial/reels.json are "activ": false sau există sync/pauza.

Evidența stă în <stare>/reels.json pe ramura redactie-stare. Videoclipul se
urcă direct la Meta (încărcare reluabilă), deci nu trebuie găzduit nicăieri.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402
import social_vizual  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'editorial' / 'reels.json'
ARTICOLE = ROOT / 'content' / 'articles.json'
RUPLOAD = 'https://rupload.facebook.com'
ORA_RO = ZoneInfo('Europe/Bucharest')
MAX_VECHIME_ORE = 36
MAX_INCERCARI = 2
ORDINE_SECTIUNI = ['URGENȚE', 'SIGURANȚĂ', 'ADMINISTRAȚIE', 'BANI PUBLICI', 'MOBILITATE', 'SĂNĂTATE',
                   'UTIL', 'EDUCAȚIE', 'ENERGIE', 'MEDIU', 'ECONOMIE', 'LOCURI DE MUNCĂ', 'COMUNITATE',
                   'EVENIMENTE', 'CULTURĂ', 'SPORT']


def config() -> dict:
    return {'activ': False, 'max_pe_zi': 2, **social.citeste_json(CONFIG, {})}


# ---------------------------------------------------------------- fotografia

def foto_site(art_id: str, descarca=social_vizual._descarca) -> tuple[bytes, dict] | None:
    """Fotografia verificată a articolului de pe site (articles.json), dacă e reală."""
    date = social.citeste_json(ARTICOLE, {})
    for a in date.get('articles', []):
        if a.get('id') != art_id:
            continue
        if not a.get('image') or a.get('image_synthetic') or a.get('image_provenance_status') != 'VERIFIED':
            return None
        meta = {'tip': 'site', 'credit': f'Foto: {a["image_credit"]}' if a.get('image_credit') else ''}
        if a.get('image_contextual_archive'):
            meta['marcaj'] = 'FOTO DE CONTEXT'
        for url in (a.get('image_fetch_url'), f'https://valceaclar.ro/media/{a["image"]}'):
            if not url:
                continue
            try:
                continut = descarca(url)
            except Exception:
                continue
            if social_vizual._imagine_buna(continut):
                return continut, meta
    return None


def foto_reala(art: dict, descarca=social_vizual._descarca) -> tuple[bytes, dict] | None:
    return (foto_site(art['id'], descarca) or social_vizual.foto_oficiala(art, descarca)
            or social_vizual.foto_context(art, descarca))


# ---------------------------------------------------------------- alegerea

def _zi(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(ORA_RO).date().isoformat()


def facute_azi(evidenta: dict, acum: datetime) -> int:
    azi = acum.astimezone(ORA_RO).date().isoformat()
    return sum(1 for e in evidenta.values() if e.get('publicat') and _zi(e['publicat']) == azi)


def candidati(evidenta: dict, acum: datetime) -> list[dict]:
    rezultat = []
    for f in sorted(social.SOCIAL.glob('*.json')):
        art = json.loads(f.read_text(encoding='utf-8'))
        e = evidenta.get(art['id'], {})
        if e.get('publicat') or e.get('fara_foto') or e.get('incercari', 0) >= MAX_INCERCARI:
            continue
        if acum - datetime.fromisoformat(art['published']) > timedelta(hours=MAX_VECHIME_ORE):
            continue
        rezultat.append(art)

    def cheie(a):
        s = a.get('section', '')
        rang = ORDINE_SECTIUNI.index(s) if s in ORDINE_SECTIUNI else len(ORDINE_SECTIUNI)
        return rang, -datetime.fromisoformat(a['published']).timestamp()
    return sorted(rezultat, key=cheie)


# ---------------------------------------------------------------- Meta

def _rupload(url: str, token: str, video: bytes) -> dict:
    req = urllib.request.Request(url, data=video, method='POST', headers={
        'Authorization': f'OAuth {token}', 'offset': '0', 'file_size': str(len(video)),
        'Content-Type': 'application/octet-stream', 'User-Agent': social.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode() or '{}')
    except urllib.error.HTTPError as err:
        raise RuntimeError(f'Încărcarea video a eșuat: HTTP {err.code}') from None


def legenda_facebook(art: dict, credit: str) -> str:
    return f'{art["facebook"].strip()}' + (f'\n\n{credit}.' if credit else '')


def legenda_instagram(art: dict, credit: str) -> str:
    return (f'{art["instagram"].strip()}' + (f'\n\n{credit}.' if credit else '')
            + '\n\nArticolul complet pe valceaclar.ro (link în bio).')


def reel_facebook(pagina_id: str, token: str, video: bytes, art: dict, credit: str, dormi=time.sleep) -> str:
    start = social.graph('POST', f'{pagina_id}/video_reels', token, upload_phase='start')
    video_id = start['video_id']
    _rupload(start.get('upload_url') or f'{RUPLOAD}/video-upload/{social.GRAPH.rsplit("/", 1)[1]}/{video_id}',
             token, video)
    social.graph('POST', f'{pagina_id}/video_reels', token, upload_phase='finish', video_id=video_id,
                 video_state='PUBLISHED', description=legenda_facebook(art, credit))
    for _ in range(30):  # așteaptă procesarea, ca să poată primi comentariul cu linkul
        stare = social.graph('GET', video_id, token, fields='status').get('status') or {}
        if stare.get('video_status') in ('ready', 'published') or \
                (stare.get('publishing_phase') or {}).get('status') == 'complete':
            break
        if stare.get('video_status') == 'error':
            raise RuntimeError('Facebook nu a procesat videoclipul')
        dormi(10)
    try:
        social.graph('POST', f'{video_id}/comments', token, message=f'Articolul complet: {art["url"]}')
    except RuntimeError as err:
        print(f'Comentariul cu link la Reel nu a mers ({err}).')
    return video_id


def reel_instagram(ig_id: str, token: str, video: bytes, art: dict, credit: str, dormi=time.sleep) -> str:
    container = social.graph('POST', f'{ig_id}/media', token, media_type='REELS', upload_type='resumable',
                             caption=legenda_instagram(art, credit), share_to_feed='true')
    _rupload(container['uri'], token, video)
    for _ in range(40):
        stare = social.graph('GET', container['id'], token, fields='status_code').get('status_code')
        if stare == 'FINISHED':
            break
        if stare in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram nu a procesat videoclipul ({stare})')
        dormi(10)
    else:
        raise RuntimeError('Instagram procesează încă videoclipul; reîncerc la rularea următoare')
    return social.graph('POST', f'{ig_id}/media_publish', token, creation_id=container['id'])['id']


# ---------------------------------------------------------------- rulare

def fa_video(art: dict, iesire: Path, foto=None) -> tuple[Path, dict] | None:
    import reels_video
    foto = foto or foto_reala(art)
    if not foto:
        return None
    iesire.mkdir(parents=True, exist_ok=True)
    cale = iesire / f'{art["id"]}.mp4'
    info = reels_video.randeaza(art, foto, cale)
    print(f'Video: {cale.name}, {info["durata"]} s, {cale.stat().st_size // 1024} KB, {foto[1].get("credit")}')
    return cale, foto[1]


def proba(art_id: str, iesire: Path) -> int:
    cale = social.SOCIAL / f'{art_id}.json'
    if not cale.exists():
        print(f'Nu există editorial/social/{art_id}.json')
        return 1
    if not fa_video(json.loads(cale.read_text(encoding='utf-8')), iesire):
        print('Știrea nu are o fotografie reală; nu fac Reel.')
    return 0


def posteaza(stare: Path, token: str, iesire: Path, fortat: str = '') -> int:
    cfg = config()
    if not cfg['activ'] and not fortat:
        print('Reels oprite (editorial/reels.json: "activ": false).')
        return 0
    cale_ev = stare / 'reels.json'
    evidenta = social.citeste_json(cale_ev, {})
    acum = datetime.now(timezone.utc)
    if fortat:
        lista = [json.loads((social.SOCIAL / f'{fortat}.json').read_text(encoding='utf-8'))]
    elif facute_azi(evidenta, acum) >= int(cfg['max_pe_zi']):
        print('Limita de Reels pe azi e atinsă.')
        return 0
    else:
        lista = candidati(evidenta, acum)
    if not lista:
        print('Nicio știre nouă pentru Reel.')
        return 0
    pagina = ig_id = None
    for art in lista:
        e = evidenta.setdefault(art['id'], {})
        if not social.pagina_live(art['url']):
            print(f'Încă nu e pe site: {art["url"]}')
            continue
        facut = fa_video(art, iesire)
        if not facut:
            e['fara_foto'] = True
            print(f'Fără fotografie reală, sar peste: {art["id"]}')
            continue
        video, meta = facut[0].read_bytes(), facut[1]
        if pagina is None:
            pagina, token = social.deschide_pagina(token)
            ig_id = (pagina.get('instagram_business_account') or {}).get('id')
        e['incercari'] = e.get('incercari', 0) + 1
        credit = meta.get('credit', '')
        try:
            if not e.get('facebook'):
                e['facebook'] = reel_facebook(pagina['id'], token, video, art, credit)
                print(f'Reel Facebook: {art["headline"]}')
            if ig_id and not e.get('instagram'):
                e['instagram'] = reel_instagram(ig_id, token, video, art, credit)
                print(f'Reel Instagram: {art["headline"]}')
            e['publicat'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            e.pop('eroare', None)
        except Exception as err:
            e['eroare'] = str(err)[:200]
            print(f'Eroare la {art["id"]}: {e["eroare"]}')
        break  # un singur Reel pe rulare
    cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('etapa', choices=['proba', 'posteaza'])
    ap.add_argument('--id', default='', help='articolul (obligatoriu la proba; la posteaza îl forțează)')
    ap.add_argument('--stare', type=Path)
    ap.add_argument('--iesire', type=Path, default=Path('reels'))
    args = ap.parse_args(argv)
    if social.PAUZA.exists():
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    if args.etapa == 'proba':
        return proba(args.id, args.iesire)
    if args.stare is None:
        ap.error('--stare e obligatoriu la posteaza')
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        print('Secretul META_PAGE_TOKEN lipsește; nu postez nimic.')
        return 0
    return posteaza(args.stare, token, args.iesire, args.id)


if __name__ == '__main__':
    sys.exit(main())
