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
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social_vizual  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SOCIAL = ROOT / 'editorial' / 'social'
PAUZA = ROOT / 'sync' / 'pauza'
# Rețelele: "instagram_foto": false oprește cardurile foto pe Instagram (acolo merg doar
# Reels; statisticile din decembrie 2026 au arătat 0 vizualizări la postările foto).
RETELE = ROOT / 'editorial' / 'retele.json'
GRAPH = 'https://graph.facebook.com/v26.0'
GRAPH_ETICHETA = 'https://graph.facebook.com/v27.0'  # prima versiune care schimbă eticheta AI după publicare
USER_AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/despre/)'
MAX_PE_RULARE = 3
MAX_VECHIME_ORE = 72
MAX_INCERCARI = 3
# Nota stă la începutul textului, nu la sfârșit: AI Act, art. 50 alin. 4, aplicat din 2 august 2026.
NOTA_AI = 'Text redactat cu AI, pe baza surselor din articol.'
CHEMARE_FB = 'Urmărește pagina Vâlcea Clar pentru știrile din Vâlcea, pe scurt.'
CHEMARE_FB_SECTIUNE = {
    'LOCURI DE MUNCĂ': 'Urmărește pagina Vâlcea Clar pentru anunțurile de angajare și știrile din județ.',
}
# Ghidul pus în primul comentariu, sub linkul articolului. Doar la secțiunile unde se
# potrivește: sub un accident sau un anunț de la spital nu recomandăm ieșiri în oraș.
GHID_IN_COMENTARIU = {
    **dict.fromkeys(('SPORT', 'CULTURĂ', 'EVENIMENTE', 'WEEKEND CLAR'),
                    'Unde mai ieșim în Vâlcea: https://valceaclar.ro/unde-iesim/'),
    'ECONOMIE': 'Cât costă o locuință în Vâlcea: https://valceaclar.ro/imobiliare/',
}


def citeste_json(path: Path, implicit):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return implicit


# ---------------------------------------------------------------- Graph API

def graph(metoda: str, cale: str, token: str, **parametri) -> dict:
    baza = parametri.pop('_baza', None) or GRAPH
    parametri['access_token'] = token
    date = urllib.parse.urlencode(parametri).encode()
    if metoda in ('GET', 'DELETE'):
        req = urllib.request.Request(f'{baza}/{cale}?{date.decode()}', method=metoda,
                                     headers={'User-Agent': USER_AGENT})
    else:
        req = urllib.request.Request(f'{baza}/{cale}', data=date, method='POST', headers={'User-Agent': USER_AGENT})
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


def _credit(art: dict) -> str:
    c = art.get('credit_foto')
    return f'\n\n{c}.' if c else ''


def _cuvinte(text: str) -> set[str]:
    return {c for c in re.findall(r'\w+', text.lower()) if len(c) > 3 or c.isdigit()}


def _repeta(paragraf: str, intro: str) -> bool:
    """Paragraful nu aduce nimic peste introducere: aceleași cifre și aproape aceleași cuvinte."""
    p, i = _cuvinte(paragraf), _cuvinte(intro)
    cifre = {c for c in p if any(x.isdigit() for x in c)}
    return bool(p) and cifre <= i and len(p & i) / len(p) >= 0.9


def chemare_facebook(art: dict) -> str:
    return CHEMARE_FB_SECTIUNE.get(art.get('section'), CHEMARE_FB)


def text_facebook(art: dict) -> str:
    """Textul complet al postării: introducerea, nota AI, articolul, creditul și chemarea; fără link în text."""
    intro = art['facebook'].strip()
    corp = [p.strip() for p in art.get('paragraphs') or [] if p.strip()] or [art.get('dek', '')]
    if _repeta(corp[0], intro):
        corp = corp[1:]
    return '\n\n'.join([intro, NOTA_AI, *corp]).strip() + _credit(art) + f'\n\n{chemare_facebook(art)}'


def comentariu_facebook(art: dict) -> str:
    ghid = GHID_IN_COMENTARIU.get(art.get('section'))
    return f'Articolul complet, cu sursele: {art["url"]}' + (f'\n\n{ghid}' if ghid else '')


def posteaza_facebook(pagina_id: str, token: str, art: dict, imagine_url: str | None = None) -> str:
    """Card cu titlul + textul complet în postare; linkul spre articol în primul comentariu.

    Facebook arată mai puțin postările cu link, așa că linkul nu stă în text."""
    if imagine_url:
        r = graph('POST', f'{pagina_id}/photos', token, url=imagine_url, caption=text_facebook(art))
        postare = r.get('post_id') or r['id']
    else:
        postare = graph('POST', f'{pagina_id}/feed', token, message=text_facebook(art))['id']
    try:
        graph('POST', f'{postare}/comments', token, message=comentariu_facebook(art))
    except RuntimeError as err:
        print(f'Comentariul cu link nu a mers ({err}); postarea rămâne fără link.')
    return postare


def eticheta_ai(postare: str, token: str) -> str:
    """Eticheta AI oficială a Meta pe o postare de Facebook. O nereușită nu oprește și nu repetă postarea."""
    try:
        r = graph('POST', postare, token, is_ai_generated='true', _baza=GRAPH_ETICHETA)
    except (RuntimeError, OSError) as err:
        return f'EȘUAT ({err})'
    return 'pusă' if r.get('success') is True else 'EȘUAT (fără confirmare)'


def posteaza_instagram(ig_id: str, token: str, art: dict, imagine_url: str, asteapta=time.sleep,
                       ai: bool = False) -> str:
    legenda = f'{art["instagram"]}{_credit(art)}\n\nArticolul complet pe valceaclar.ro (link în bio).'
    container = graph('POST', f'{ig_id}/media', token, image_url=imagine_url, caption=legenda,
                      **({'is_ai_generated': 'true'} if ai else {}))['id']
    for _ in range(12):
        stare = graph('GET', container, token, fields='status_code').get('status_code')
        if stare == 'FINISHED':
            break
        if stare in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram nu a procesat imaginea ({stare})')
        asteapta(5)
    return graph('POST', f'{ig_id}/media_publish', token, creation_id=container)['id']


# ---------------------------------------------------------------- rulare

def instagram_foto() -> bool:
    return bool(citeste_json(RETELE, {}).get('instagram_foto', True))


def de_postat(postate: dict, acum: datetime) -> list[dict]:
    rezultat = []
    cu_ig = instagram_foto()
    for f in sorted(SOCIAL.glob('*.json')):
        art = json.loads(f.read_text(encoding='utf-8'))
        if art.get('doar_reel'):  # video fără articol: se publică doar ca Reel
            continue
        evidenta = postate.get(art['id'], {})
        if evidenta.get('facebook') and (evidenta.get('instagram') or not cu_ig):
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
        meta_cale = stare / 'carduri' / f'{art["id"]}.json'
        if meta_cale.exists():
            continue
        if art.get('azi'):  # „Vâlcea azi” are desenul ei; dacă nu iese, rămâne cardul obișnuit
            try:
                import azi_video
                fb = stare / 'carduri' / f'{art["id"]}-fb.jpg'
                fb.parent.mkdir(parents=True, exist_ok=True)
                azi_video.card(art['azi'], fb)
                (fb.parent / f'{art["id"]}-ig.jpg').write_bytes(fb.read_bytes())
                meta_cale.write_text(json.dumps({'tip': 'azi', 'credit': ''}, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
                print(f'Carduri: {art["id"]} (Vâlcea azi)')
                continue
            except Exception as err:
                print(f'::warning::Desenul „Vâlcea azi” nu a ieșit, fac cardul obișnuit: {err}')
        foto = social_vizual.alege_foto(art)
        social_vizual.salveaza(social_vizual.card_facebook(art, foto), stare / 'carduri' / f'{art["id"]}-fb.jpg')
        social_vizual.salveaza(social_vizual.card_instagram(art, foto), stare / 'carduri' / f'{art["id"]}-ig.jpg')
        meta = foto[1] if foto else {'tip': 'tipografic', 'credit': ''}
        meta_cale.write_text(json.dumps(meta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        print(f'Carduri: {art["id"]} ({meta["tip"]})')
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
            baza = f'https://raw.githubusercontent.com/{repo}/redactie-stare/carduri/{art["id"]}'
            meta = citeste_json(stare / 'carduri' / f'{art["id"]}.json', None)
            ai = bool(meta) and meta.get('tip') == 'ilustratie'
            if meta is not None:
                art['credit_foto'] = meta.get('credit', '')
            if not evidenta.get('facebook') and art.get('facebook'):
                evidenta['facebook'] = posteaza_facebook(pagina['id'], token, art, f'{baza}-fb.jpg' if meta else None)
                print(f'Facebook: {art["headline"]}')
                if ai:
                    evidenta['eticheta_ai'] = eticheta_ai(evidenta['facebook'], token)
                    print(f'Eticheta AI: {evidenta["eticheta_ai"]}')
            if ig_id and instagram_foto() and not evidenta.get('instagram') and art.get('instagram'):
                imagine = f'{baza}-ig.jpg' if meta else f'{baza}.jpg'
                evidenta['instagram'] = posteaza_instagram(ig_id, token, art, imagine, ai=ai)
                print(f'Instagram: {art["headline"]}')
            evidenta.pop('eroare', None)
        except Exception as err:
            evidenta['eroare'] = str(err)[:200]
            print(f'Eroare la {art["id"]}: {evidenta["eroare"]}')
        evidenta['ultima_incercare'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    (stare / 'postate.json').write_text(json.dumps(postate, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


def inlocuieste(stare: Path, token: str, art_id: str) -> int:
    """Șterge postările deja publicate ale unui articol, ca rularea `posteaza` să le refacă
    cu cardul nou. Pe Instagram, dacă ștergerea nu merge, postarea veche rămâne și nu
    se mai postează alta (fără dubluri)."""
    postate = citeste_json(stare / 'postate.json', {})
    evidenta = postate.get(art_id)
    if not evidenta:
        print(f'{art_id} nu a fost postat; nimic de înlocuit.')
        return 0
    _, token = deschide_pagina(token)
    for retea in ('facebook', 'instagram'):
        if not evidenta.get(retea):
            continue
        try:
            graph('DELETE', evidenta[retea], token)
            print(f'{retea}: postarea veche ștearsă.')
            evidenta.pop(retea)
        except RuntimeError as err:
            print(f'{retea}: nu s-a putut șterge ({err}); rămâne postarea veche.')
    evidenta['incercari'] = 0
    (stare / 'carduri' / f'{art_id}.json').unlink(missing_ok=True)  # cardul se desenează din nou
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
    ap.add_argument('etapa', choices=['carduri', 'posteaza', 'verifica', 'inlocuieste'])
    ap.add_argument('--stare', type=Path)
    ap.add_argument('--id', help='articolul de înlocuit (pentru inlocuieste)')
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
    if args.etapa == 'inlocuieste':
        return inlocuieste(args.stare, token, args.id or '')
    return posteaza(args.stare, token, os.environ['GITHUB_REPOSITORY'])


if __name__ == '__main__':
    sys.exit(main())
