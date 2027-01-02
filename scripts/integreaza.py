#!/usr/bin/env python3
"""Mută propunerile aprobate (editorial/propuneri/*.json) în content/articles.json.

Rulează pe main după merge-ul unui pull request de redacție. Fiecare propunere devine
articol curent, primul pe site; cele mai vechi articole curente trec în arhivă când
sunt mai mult de MAX_CURENTE. Fișierul propunerii se șterge după integrare.

    python3 scripts/integreaza.py            # integrează și scrie fișierele
    python3 scripts/integreaza.py --verifica # doar validează propunerile
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cautare  # noqa: E402
import verdict  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
ARTICOLE = ROOT / 'content' / 'articles.json'
PROPUNERI = ROOT / 'editorial' / 'propuneri'
SOCIAL = ROOT / 'editorial' / 'social'
POLITICIENI = ROOT / 'editorial' / 'politicieni.json'
SURSE = ROOT / 'editorial' / 'surse.json'
EVENIMENTE = ROOT / 'content' / 'events.json'
SITE = 'https://valceaclar.ro'
MAX_CURENTE = 12
OBLIGATORII = ('id', 'section', 'headline', 'dek', 'paragraphs', 'sources', 'editorial_product')


def ora_romaniei(cand: datetime) -> datetime:
    """Ora României (EET/EEST), fără dependențe: ultima duminică din martie și octombrie, 01:00 UTC."""
    an = cand.year

    def ultima_duminica(luna: int) -> datetime:
        d = datetime(an, luna + 1, 1, 1, tzinfo=timezone.utc) - timedelta(days=1)
        return d - timedelta(days=(d.weekday() + 1) % 7)

    vara = ultima_duminica(3) <= cand < ultima_duminica(10)
    return cand.astimezone(timezone(timedelta(hours=3 if vara else 2)))


def valideaza(propunere: dict, nume: str, existente: set[str]) -> list[str]:
    erori = []
    art = propunere.get('articol') or {}
    for camp in OBLIGATORII:
        if not art.get(camp):
            erori.append(f'{nume}: lipsește {camp}')
    if art.get('id') in existente:
        erori.append(f'{nume}: id-ul {art.get("id")} există deja în articles.json')
    for s in art.get('sources') or []:
        if not str(s.get('url', '')).startswith(('http://', 'https://')):
            erori.append(f'{nume}: sursă fără link valid')
    presa = cautare.gazde_surse(json.loads(SURSE.read_text(encoding='utf-8'))['sources'])[1]
    adrese = [str(s.get('url', '')) for s in art.get('sources') or []]
    if adrese and all(cautare.e_presa(u, presa) for u in adrese):
        erori.append(f'{nume}: doar surse din presă; articolul are nevoie de o sursă oficială (stil.md, secțiunea 6)')
    foto = art.get('foto')
    if foto:
        if not foto.get('fisier') or not (ROOT / foto['fisier']).is_file():
            erori.append(f'{nume}: foto.fisier lipsește din repo ({foto.get("fisier")})')
        if not foto.get('credit'):
            erori.append(f'{nume}: foto fără credit')
    if len(art.get('paragraphs') or []) < 1:
        erori.append(f'{nume}: articolul nu are paragrafe')
    erori += [f'{nume}: {e}' for e in verdict.probleme(art)]
    return erori


def _cheie(nume: str) -> str:
    import unicodedata
    simplu = unicodedata.normalize('NFKD', nume).encode('ascii', 'ignore').decode().lower()
    return ' '.join(sorted(simplu.replace('-', ' ').split()))


def invata_persoane(persoane: list[dict], url_articol: str, zi: str) -> list[str]:
    """Adaugă în editorial/politicieni.json oamenii cu funcție publică noi, numiți în articol."""
    if not persoane or not POLITICIENI.exists():
        return []
    doc = json.loads(POLITICIENI.read_text(encoding='utf-8'))
    stiute = {_cheie(p['nume']) for p in doc.get('persoane', [])}
    noi = []
    for p in persoane:
        nume, functie = (p.get('nume') or '').strip(), (p.get('functie') or '').strip()
        if len(nume.split()) < 2 or not functie or _cheie(nume) in stiute:
            continue
        doc['persoane'].append({'nume': nume, 'functie': functie, 'partid': (p.get('partid') or '').strip(),
                                'sursa': url_articol, 'facebook': '', 'adaugat': zi})
        stiute.add(_cheie(nume))
        noi.append(nume)
    if noi:
        POLITICIENI.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return noi


def _ziua(text: str):
    try:
        return datetime.strptime(str(text or '')[:10], '%Y-%m-%d').date()
    except ValueError:
        return None


def adauga_eveniment(ev: dict | None, art: dict, sursa_url: str, cand: datetime) -> bool:
    """Pune în content/events.json evenimentul anunțat de articol și scoate evenimentele trecute."""
    doc = json.loads(EVENIMENTE.read_text(encoding='utf-8')) if EVENIMENTE.exists() else {'events': []}
    azi = cand.date()
    # evenimentele încheiate ies din agendă
    doc['events'] = [e for e in doc.get('events') or []
                     if (_ziua(e.get('event_end') or e.get('event_start') or e.get('start')) or azi) >= azi]
    adaugat = False
    zi = _ziua((ev or {}).get('data'))
    if ev and zi and zi >= azi:
        sfarsit = _ziua(ev.get('data_sfarsit')) or zi
        ora = ev.get('ora') if re.fullmatch(r'\d{1,2}:\d{2}', ev.get('ora') or '') else ''
        fus = ora_romaniei(datetime(zi.year, zi.month, zi.day, 12, tzinfo=timezone.utc)).strftime('%z')
        fus = f'{fus[:3]}:{fus[3:]}'
        start = f'{zi.isoformat()}T{ora.zfill(5) if ora else "00:00"}:00{fus}'
        pret = (ev.get('pret') or '').strip()
        doc['events'] = [e for e in doc['events'] if e.get('story_id') != art['id']]
        doc['events'].append({
            'id': f'{art["id"]}',
            'event_id': f'{art["id"]}',
            'story_id': art['id'],
            'title': ev.get('titlu') or art['headline'],
            'category': ev.get('categorie') or 'Eveniment',
            'start': start,
            'event_start': zi.isoformat(),
            'event_end': sfarsit.isoformat(),
            'start_time': ora.zfill(5) if ora else None,
            'venue': ev.get('loc') or None,
            'locality': ev.get('localitate') or None,
            'price_status': 'free' if re.search(r'(?i)gratuit|liber', pret) else ('paid' if pret else 'unknown'),
            'price': pret or None,
            'ticket_url': ev.get('bilete_url') if str(ev.get('bilete_url') or '').startswith('https://') else None,
            'organiser': ev.get('organizator') or None,
            'source_url': sursa_url or ((art.get('sources') or [{}])[0].get('url')),
            'checked_at': cand.isoformat(),
            'status': 'scheduled',
            'canonical_source': 'VÂLCEA CLAR',
        })
        adaugat = True
    doc['events'].sort(key=lambda e: str(e.get('start') or ''))
    doc['updated_at'] = cand.isoformat()
    EVENIMENTE.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return adaugat


def integreaza(doar_verifica: bool = False, cand: datetime | None = None) -> list[str]:
    fisiere = sorted(PROPUNERI.glob('*.json'))
    if not fisiere:
        print('Nicio propunere de integrat.')
        return []
    doc = json.loads(ARTICOLE.read_text(encoding='utf-8'))
    articole = doc['articles']
    existente = {a['id'] for a in articole}
    propuneri, erori = [], []
    for f in fisiere:
        p = json.loads(f.read_text(encoding='utf-8'))
        if p.get('articol', {}).get('id') in existente:
            # deja publicat (de obicei o a doua propunere pe același subiect): o scoatem, nu blocăm restul
            print(f'::warning title=Propunere dublă::{f.name}: id-ul există deja pe site; propunerea e ștearsă.')
            if not doar_verifica:
                f.unlink()
            continue
        erori += valideaza(p, f.name, existente)
        existente.add(p.get('articol', {}).get('id'))
        propuneri.append((f, p))
    if erori:
        raise SystemExit('Propuneri invalide:\n' + '\n'.join(erori))
    if doar_verifica:
        print(f'{len(propuneri)} propuneri valide.')
        return []

    cand = ora_romaniei(cand or datetime.now(timezone.utc).replace(microsecond=0))
    prioritate = max((int(a.get('priority') or 0) for a in articole), default=2000000)
    curente = [i for i in doc.get('current_story_ids') or []]
    arhiva = [i for i in doc.get('archive_story_ids') or []]
    titluri = []
    for f, p in propuneri:
        prioritate += 1
        art = dict(p['articol'])
        art.update({
            'priority': prioritate,
            'canonical_source': 'VÂLCEA CLAR',
            'canonical_path': f'/stiri/{art["id"]}/',
            'archive_only': False,
            'active_now': True,
            'archive_status': 'active',
            'published': cand.isoformat(),
        })
        articole.insert(0, art)
        titluri.append(art['headline'])
        social = p.get('social') or {}
        if art['section'] == 'IMOBILIARE':  # nu a trecut testul de relevanță: doar pagina „Imobiliare”, fără prima pagină și rețele
            art.update({'archive_only': True, 'active_now': False, 'archive_status': 'archived'})
            arhiva.insert(0, art['id'])
            social = {}
        else:
            curente.insert(0, art['id'])
        if social.get('facebook') or social.get('instagram'):
            SOCIAL.mkdir(parents=True, exist_ok=True)
            (SOCIAL / f'{art["id"]}.json').write_text(json.dumps({
                'id': art['id'], 'headline': art['headline'], 'dek': art['dek'], 'section': art['section'],
                'url': f'{SITE}/stiri/{art["id"]}/', 'published': art['published'],
                'facebook': social.get('facebook', ''), 'instagram': social.get('instagram', ''),
                **({'reel': social['reel']} if social.get('reel') else {}),
                **({'reel_credit': social['reel_credit']} if 'reel_credit' in social else {}),
                **({'video_ai': social['video_ai']} if 'video_ai' in social else {}),
                'paragraphs': art.get('paragraphs') or [],
                'surse': art.get('sources') or [],
                'sursa_url': (p.get('redactie') or {}).get('sursa_url', ''),
                'whitelist': bool((p.get('redactie') or {}).get('whitelist')),
                'foto': art.get('foto'),
                **({'grafic': art['grafic']} if art.get('grafic') else {}),
                **({'azi': p['azi']} if p.get('azi') else {}),  # „Vâlcea azi”: din el se desenează cardul și Reel-ul
                # `image_cautat` pus în propunere = fără poză de context, nici pe site, nici pe rețele
                'fara_foto_context': bool(art.get('image_cautat')),
            }, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        for nume in invata_persoane((p.get('redactie') or {}).get('persoane_publice') or [],
                                    f'{SITE}/stiri/{art["id"]}/', cand.date().isoformat()):
            print(f'Persoană publică nouă: {nume}')
        if adauga_eveniment(p.get('eveniment'), art, (p.get('redactie') or {}).get('sursa_url', ''), cand):
            print(f'În agenda „Unde ieșim”: {art["headline"]}')
        f.unlink()

    dupa_id = {a['id']: a for a in articole}
    while len(curente) > MAX_CURENTE:
        vechi = curente.pop()
        arhiva.insert(0, vechi)
        a = dupa_id.get(vechi)
        if a:
            a.update({'archive_only': True, 'active_now': False, 'archive_status': 'archived'})

    doc['current_story_ids'] = curente
    doc['archive_story_ids'] = arhiva
    doc['updated_local'] = cand.isoformat()
    ARTICOLE.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for t in titluri:
        print(f'Integrat: {t}')
    return titluri


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--verifica', action='store_true')
    args = ap.parse_args(argv)
    integreaza(doar_verifica=args.verifica)
    return 0


if __name__ == '__main__':
    sys.exit(main())
