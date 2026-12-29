#!/usr/bin/env python3
"""Pune fotografii reale la articolele redacției, cu proveniență, pentru site.

Rulează în integrare.yml, după integreaza.py și înainte de build. Pentru fiecare
articol VÂLCEA CLAR recent fără imagine caută, în ordine:
1. poza pusă la dispoziție de sursă și salvată în repo (câmpul `foto` al articolului,
   de ex. pozele de meci de pe pagina de Facebook a CS Vâlcea 1924);
2. fotografia oficială din pagina sursei (og:image), doar surse T1 de pe lista albă;
3. o fotografie reală de context din editorial/foto_context.json (loc exact).
Pe site nu se folosesc ilustrații generate. Câmpurile scrise sunt cele pe care
build.py și media_assets.py le știu deja (image_fetch_url, image_credit,
image_provenance_status=VERIFIED etc.); build-ul descarcă și oglindește poza.
"""
from __future__ import annotations

import json
import sys
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social_vizual  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ARTICOLE = ROOT / 'content' / 'articles.json'
SURSE = ROOT / 'editorial' / 'surse.json'
ZILE = 14


def _gazde_lista_alba() -> set[str]:
    surse = json.loads(SURSE.read_text(encoding='utf-8'))['sources']
    return {urllib.parse.urlparse(s['url']).hostname.removeprefix('www.') for s in surse if s.get('whitelist')}


def _pentru_vizual(art: dict, gazde: set[str]) -> dict:
    surse = art.get('sources') or []
    prima = surse[0] if surse else {}
    gazda = (urllib.parse.urlparse(prima.get('url', '')).hostname or '').removeprefix('www.')
    return {'id': art.get('id', ''), 'headline': art['headline'], 'dek': art.get('dek', ''), 'section': art.get('section', ''),
            'surse': surse, 'sursa_url': prima.get('url', ''),
            'whitelist': prima.get('tier') == 'T1' and gazda in gazde, 'foto': art.get('foto')}


def _extensie(date: bytes) -> str:
    if date.startswith(b'\x89PNG'):
        return '.png'
    if date[:4] == b'RIFF' and date[8:12] == b'WEBP':
        return '.webp'
    return '.jpg'


def campuri_imagine(art: dict, date: bytes, meta: dict) -> dict:
    oficiala = meta['tip'] == 'oficiala'
    if oficiala:
        institutie = meta['credit'].removeprefix('Foto: ')
        caption = meta.get('legenda') or (f'Fotografie pusă la dispoziție de {institutie}.' if meta.get('atasata')
                                          else f'Fotografie publicată de {institutie} odată cu comunicatul.')
    else:
        caption = (meta['marcaj'].replace('FOTO DE CONTEXT · ', 'Foto de context: ')
                   + '; imaginea nu surprinde evenimentul din știre.')
    return {
        'image': f'vc-{art["id"]}{_extensie(date)}',
        'image_caption': caption,
        'image_origin_url': meta['url_imagine'],
        'image_fetch_url': meta['url_imagine'],
        'image_source_url': ((meta.get('sursa') if meta.get('atasata') else '')
                             or ((art.get('sources') or [{}])[0].get('url', '') if oficiala else meta.get('sursa', ''))),
        'image_credit': meta['credit'].removeprefix('Foto: ').removeprefix('Afiș: '),
        'image_rights_basis': 'official_press_material' if oficiala else 'creative_commons',
        'image_provenance_status': 'VERIFIED',
        'image_contextual_archive': not oficiala,
        'image_story_id': art['id'],
        'image_site_eligible': True,
        'image_synthetic': False,
        'image_asset_role': 'site_visual',
    }


def ruleaza(acum: datetime | None = None, descarca=social_vizual._descarca) -> int:
    acum = acum or datetime.now(timezone.utc)
    doc = json.loads(ARTICOLE.read_text(encoding='utf-8'))
    gazde = _gazde_lista_alba()
    schimbate = 0
    for art in doc['articles']:
        if art.get('image') or art.get('image_cautat') or art.get('canonical_source') != 'VÂLCEA CLAR':
            continue
        try:
            publicat = datetime.fromisoformat(art['published'])
        except (KeyError, ValueError):
            continue
        if acum - publicat > timedelta(days=ZILE):
            continue
        vizual = _pentru_vizual(art, gazde)
        foto = (social_vizual.foto_atasata(vizual) or social_vizual.foto_oficiala(vizual, descarca)
                or social_vizual.foto_context(vizual, descarca, istoric=social_vizual._istoric_poze(doc['articles'])))
        if foto:
            date, meta = foto
            art.update(campuri_imagine(art, date, meta))
            print(f'Foto {meta["tip"]}: {art["id"]}')
        else:
            art['image_cautat'] = acum.date().isoformat()
            print(f'Fără foto reală: {art["id"]}')
        schimbate += 1
    if schimbate:
        ARTICOLE.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(ruleaza())
