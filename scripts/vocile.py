#!/usr/bin/env python3
"""Vocile Vâlcii: publică un clip pregătit (personaj AI, declarat) ca Reel pe
Facebook și Instagram Vâlcea Clar.

Fiecare clip are editorial/vocile/<id>.json (video, text facebook, text instagram,
control: lista CONTROL de mai jos, bifată cu true după vizionarea clipului final)
și fișierul video lângă el. Se publică doar la cerere (workflow vocile.yml), o
singură dată: evidența e în stare/vocile.json pe ramura redactie-stare. Fără
comentariu cu link (clipul nu are articol). Respectă sync/pauza.

Opțional, "tiktok" (textul) trimite clipul și pe TikTok, prin Buffer, imediat sau la ora din
"tiktok_la" (ISO, cu fus orar). Un clip programat deja de mână în TikTok nu primește câmpul.

Opțional, "instagram_coautori": ["raeilinca"] face o singură postare comună cu contul
personajului. Clipul nu se mai urcă separat acolo: Instagram recomandă doar unul din
două clipuri identice. Invitația se acceptă din contul personajului.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer  # noqa: E402
import reels  # noqa: E402
import social  # noqa: E402

VOCILE = social.ROOT / 'editorial' / 'vocile'
ETICHETA_AI = 'personaj ai'
# Lista de control, bifată la vizionarea clipului final. Fiecare punct a fost o greșeală reală.
CONTROL = {
    'subtitrari': 'subtitrarea e a acestui clip și se potrivește cu ce se aude',
    'voce': 'vocea se potrivește personajului și vorbește românește curat',
    'numere': 'nicio plăcuță de înmatriculare și nicio persoană reală recognoscibilă',
    'miscare': 'mașinile și oamenii din fundal se mișcă firesc',
}


def citeste_clip(clip_id: str) -> tuple[dict, bytes]:
    cale = VOCILE / f'{clip_id}.json'
    if not cale.exists():
        raise SystemExit(f'Nu există editorial/vocile/{clip_id}.json')
    clip = json.loads(cale.read_text(encoding='utf-8'))
    for camp in ('facebook', 'instagram') + (('tiktok',) if 'tiktok' in clip else ()):
        if ETICHETA_AI not in clip.get(camp, '').lower():
            raise SystemExit(f'Textul {camp} trebuie să spună că e un personaj AI.')
    if len(re.findall(r'#\w+', clip.get('tiktok', ''))) > 5 or len(clip.get('tiktok', '')) > 2200:
        raise SystemExit('TikTok primește cel mult 5 hashtaguri și 2200 de caractere.')
    if clip.get('tiktok_la') and datetime.fromisoformat(clip['tiktok_la']).tzinfo is None:
        raise SystemExit('tiktok_la are nevoie de fus orar, de exemplu 2027-01-05T19:00:00+02:00.')
    control = clip.get('control') or {}
    if control != 'dinainte de listă':
        lipsa = [f'{k} ({v})' for k, v in CONTROL.items() if control.get(k) is not True]
        if lipsa:
            raise SystemExit('Lista de control nu e completă: ' + '; '.join(lipsa))
    return clip, (VOCILE / clip['video']).read_bytes()


def publica(clip_id: str, stare: Path, token: str) -> int:
    clip, video = citeste_clip(clip_id)
    cale_ev = stare / 'vocile.json'
    evidenta = social.citeste_json(cale_ev, {})
    e = evidenta.setdefault(clip_id, {})
    for retea in ('facebook', 'instagram'):  # postat deja, dar pierdut din evidență
        if clip.get(f'{retea}_id') and not e.get(retea):
            e[retea] = clip[f'{retea}_id']
    if e.get('facebook') and e.get('instagram'):
        print(f'{clip_id} e deja publicat.')
        return 0
    pagina, token = social.deschide_pagina(token)
    ig_id = (pagina.get('instagram_business_account') or {}).get('id')
    cod = 0
    try:
        if not e.get('facebook'):
            e['facebook'] = reels.publica_facebook(pagina['id'], token, video, clip['facebook'], '')
            print(f'Reel Facebook: {clip_id} ({e["facebook"]})')
        if ig_id and not e.get('instagram'):
            e['instagram'] = reels.publica_instagram(ig_id, token, video, clip['instagram'],
                                                      coautori=clip.get('instagram_coautori'))
            print(f'Reel Instagram: {clip_id} ({e["instagram"]})')
        e['publicat'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        e.pop('eroare', None)
    except Exception as err:
        e['eroare'] = str(err)[:200]
        print(f'Eroare la {clip_id}: {e["eroare"]}')
        cod = 1
    cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return cod


def publica_tiktok(clip_id: str, stare: Path, cheie: str, acum: datetime | None = None, b=buffer) -> int:
    clip, _ = citeste_clip(clip_id)
    if 'tiktok' not in clip:
        return 0
    cale_ev = stare / 'vocile.json'
    evidenta = social.citeste_json(cale_ev, {})
    e = evidenta.setdefault(clip_id, {})
    if e.get('tiktok'):
        print(f'{clip_id}: trimis deja la TikTok sau neclar ({e["tiktok"]}).')
        return 0
    if not cheie:
        print('Secretul BUFFER_API_KEY lipsește; clipul nu ajunge pe TikTok.')
        return 1
    acum = acum or datetime.now(timezone.utc)
    la = datetime.fromisoformat(clip['tiktok_la']) if clip.get('tiktok_la') else None
    salveaza = lambda: cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    cod = 0
    try:
        org, canal = b.canal(cheie)
        date = b.postare(canal, clip['tiktok'], b.incarca(cheie, org, VOCILE / clip['video']), la, acum)
        e['tiktok'] = 'neclar: verifică în Buffer'  # dacă rularea moare aici, clipul nu pleacă de două ori
        salveaza()
        e['tiktok'] = b.creeaza(cheie, date)
        e.pop('eroare_tiktok', None)
        print(f'TikTok, prin Buffer: {clip_id} ({clip.get("tiktok_la") or "acum"})')
    except (buffer.Refuzat, buffer.Neclar) as err:
        if isinstance(err, buffer.Refuzat):
            e.pop('tiktok', None)
        e['eroare_tiktok'] = str(err)[:200]
        print(f'Eroare TikTok la {clip_id}: {e["eroare_tiktok"]}')
        cod = 1
    salveaza()
    return cod


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--id', required=True)
    ap.add_argument('--stare', type=Path, required=True)
    args = ap.parse_args(argv)
    if social.PAUZA.exists():
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        print('Secretul META_PAGE_TOKEN lipsește; nu postez nimic.')
        return 1
    # TikTok merge separat: o eroare la Meta nu îl oprește și invers
    return max(publica(args.id, args.stare, token),
               publica_tiktok(args.id, args.stare, os.environ.get('BUFFER_API_KEY', '')))


if __name__ == '__main__':
    sys.exit(main())
