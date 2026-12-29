#!/usr/bin/env python3
"""Postările publice de Instagram ale „vedetelor” din Vâlcea intră în coada redacției.

Citește prin API-ul oficial Meta (Instagram Business Discovery) conturile din
editorial/vedete.json. Merg doar conturile profesionale; Facebook-ul altora și
conturile personale nu se pot citi pe calea asta. Fiecare postare nouă cu text:
- intră în coada.json cu textul inclus (text_sursa), ca declarație a titularului (T2);
- dacă titularul a fost de acord (`foto.permis`), prima ei fotografie se salvează în
  <stare>/vedete/<id>.jpg și ajunge la articol, cu creditul din listă.

Tokenul din META_PAGE_TOKEN are nevoie de instagram_basic, instagram_manage_insights
și pages_read_engagement. Fără token sau fără drepturi, scriptul spune ce lipsește și
nu oprește colectarea.

    python3 scripts/vedete.py --stare stare
    python3 scripts/vedete.py --proba     # arată ce conturi se pot citi, nu scrie nimic
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from social import USER_AGENT, citeste_json, deschide_pagina, graph  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
VEDETE = ROOT / 'editorial' / 'vedete.json'
PAUZA = ROOT / 'sync' / 'pauza'
ORE_IN_URMA = 48
MIN_TEXT = 120
MAX_PE_CONT = 3
MAX_COADA = 400
CAMPURI = ('username,name,biography,website,followers_count,'
           'media.limit(10){caption,media_type,media_url,permalink,timestamp,children{media_url,media_type}}')


def cont_public(ig_id: str, token: str, nume: str) -> dict:
    if not re.fullmatch(r'[A-Za-z0-9._]{1,30}', nume):
        raise ValueError(f'nume de cont nevalid: {nume!r}')
    return graph('GET', ig_id, token, fields=f'business_discovery.username({nume}){{{CAMPURI}}}')['business_discovery']


def prima_foto(postare: dict) -> str:
    """Adresa primei fotografii din postare (nu din clipuri)."""
    copii = (postare.get('children') or {}).get('data') or []
    for m in [postare, *copii]:
        if m.get('media_type') == 'IMAGE' and m.get('media_url'):
            return m['media_url']
    return ''


def _descarca(url: str) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as resp:
        date = resp.read(15_000_000)
    if not date.startswith(b'\xff\xd8\xff'):
        raise RuntimeError('fotografia nu e JPEG')
    return date


def element(cont: dict, postare: dict, acum: str) -> dict:
    # NFKC: literele „bold” din Unicode, folosite des pe Instagram, devin litere obișnuite
    text = unicodedata.normalize('NFKC', postare.get('caption') or '').strip()
    zi = postare['timestamp'][:10]
    return {
        'id': 'ig-' + hashlib.sha1(postare['permalink'].encode()).hexdigest()[:10],
        'sursa': 'instagram',
        'sursa_nume': f'{cont["nume"]} (Instagram)',
        'url': postare['permalink'],
        'text': ' '.join(text.split())[:300],
        'text_sursa': (f'Postare publică pe Instagram a contului @{cont["instagram"]}\n'
                       f'Titular: {cont["nume"]}, {cont["functie"]}\nData postării: {zi}\n\n{text}\n'),
        'tier': 'T2',
        'whitelist': False,
        'zona': cont.get('zona', ''),
        'gasit': acum,
        'stare': 'nou',
    }


def ruleaza(stare: Path, conturi: list[dict], citeste, descarca=_descarca, acum: datetime | None = None) -> int:
    acum = acum or datetime.now(timezone.utc)
    prag = acum - timedelta(hours=ORE_IN_URMA)
    vazute_path, coada_path = stare / 'vedete_vazute.json', stare / 'coada.json'
    vazute = citeste_json(vazute_path, [])
    coada = citeste_json(coada_path, [])
    stiute = set(vazute) | {e['url'] for e in coada}
    noi = 0
    for cont in conturi:
        try:
            postari = (citeste(cont['instagram']).get('media') or {}).get('data') or []
        except RuntimeError as err:  # un cont căzut nu oprește restul
            print(f'@{cont["instagram"]}: {err}')
            continue
        adaugate = 0
        for p in postari:
            if adaugate >= MAX_PE_CONT:
                break
            if p['permalink'] in stiute or len((p.get('caption') or '').strip()) < MIN_TEXT:
                continue
            if datetime.strptime(p['timestamp'], '%Y-%m-%dT%H:%M:%S%z') < prag:
                continue
            el = element(cont, p, acum.isoformat(timespec='seconds'))
            foto = cont.get('foto') or {}
            url_foto = prima_foto(p) if foto.get('permis') else ''
            if url_foto:
                try:
                    date = descarca(url_foto)
                    (stare / 'vedete').mkdir(parents=True, exist_ok=True)
                    (stare / 'vedete' / f'{el["id"]}.jpg').write_bytes(date)
                    el['foto'] = {'fisier_stare': f'vedete/{el["id"]}.jpg', 'credit': foto['credit'],
                                  'sursa': p['permalink'],
                                  'legenda': f'Imagine publicată de {cont["nume"]} pe Instagram.'}
                except Exception as err:  # fără poză, textul rămâne bun
                    print(f'@{cont["instagram"]}: fotografia nu s-a descărcat ({type(err).__name__})')
            coada.append(el)
            vazute.append(p['permalink'])
            stiute.add(p['permalink'])
            adaugate += 1
        noi += adaugate
    if noi:
        coada = coada[-MAX_COADA:]
        coada_path.write_text(json.dumps(coada, ensure_ascii=False, indent=1), encoding='utf-8')
        vazute_path.write_text(json.dumps(vazute[-5000:], ensure_ascii=False, indent=0), encoding='utf-8')
        pastrate = {e['foto']['fisier_stare'] for e in coada if e.get('foto', {}).get('fisier_stare')}
        for f in (stare / 'vedete').glob('*.jpg'):
            if f'vedete/{f.name}' not in pastrate:
                f.unlink()
    print(f'Instagram: {len(conturi)} conturi, {noi} postări noi în coadă.')
    return noi


def arata_tokenul(token: str) -> None:
    """Ce permisiuni are tokenul și până când e valabil (fără să-l afișeze)."""
    try:
        d = graph('GET', 'debug_token', token, input_token=token)['data']
    except RuntimeError as err:
        print(f'Token: nu se poate verifica ({err})')
        return
    expira = d.get('expires_at')
    cand = datetime.fromtimestamp(expira, timezone.utc).strftime('%Y-%m-%d %H:%M UTC') if expira else 'fără dată de expirare'
    print(f'Aplicație: {d.get("application")} ({d.get("app_id")})')
    print(f'Token {d.get("type")}: valabilitate {cand}; permisiuni: {", ".join(sorted(d.get("scopes") or []))}')


def proba(nume: list[str], citeste) -> None:
    for n in nume:
        try:
            c = citeste(n)
        except RuntimeError as err:
            print(f'-- @{n}: {err}')
            continue
        bio = ' '.join((c.get('biography') or '').split())
        print(f'OK @{n} | {c.get("name")} | {c.get("followers_count")} urmăritori | {bio} | site: {c.get("website") or "-"}')
        recente = (datetime.now(timezone.utc) - timedelta(days=5)).strftime('%Y-%m-%d')
        for i, p in enumerate((c.get('media') or {}).get('data') or []):
            nou = p['timestamp'][:10] >= recente
            if i >= 3 and not nou:
                break
            text = unicodedata.normalize('NFKC', ' '.join((p.get('caption') or '').split()))
            text = text if nou else text[:90]  # ultimele 5 zile, cu textul întreg
            print(f'     {p["timestamp"][:10]} {p["media_type"]} foto={"da" if prima_foto(p) else "nu"} {p["permalink"]} {text}')


def proba_facebook(pagini: list[str], token: str, ale_noastre: str) -> None:
    """Ce pagini de Facebook se pot citi prin API. Paginile altora cer Page Public Content Access."""
    for pagina in [ale_noastre, *pagini]:
        for ce, cale, campuri in (('date', pagina, 'id,name,category,link'),
                                  ('postări', f'{pagina}/feed', 'created_time,permalink_url')):
            try:
                r = graph('GET', cale, token, fields=campuri, **({'limit': 3} if ce == 'postări' else {}))
            except RuntimeError as err:
                print(f'-- fb {pagina} {ce}: {err}')
                continue
            print(f'OK fb {pagina} {ce}:', len(r['data']) if 'data' in r else r)


def demo_facebook(pagina: dict, token_pagina: str, alta_pagina: str) -> None:
    """Pentru evaluatorii Meta (în engleză): citirea paginii noastre, apoi refuzul pentru pagina altcuiva."""
    campuri = 'message,created_time,permalink_url'
    print(f'GET /{pagina["id"]}/feed?fields={campuri}&limit=3   (our own Page, Vâlcea Clar)')
    try:
        for p in graph('GET', f'{pagina["id"]}/feed', token_pagina, fields=campuri, limit=3).get('data', []):
            print('  New post -> editorial queue')
            print(f'    created_time : {p["created_time"]}')
            print(f'    permalink_url: {p["permalink_url"]}')
            print(f'    message      : {" ".join((p.get("message") or "").split())[:110]}...')
    except RuntimeError as err:
        print(f'  Refused: {err}')
    print(f'\nGET /{alta_pagina}/feed?fields={campuri}&limit=3   (public Page of a local official)')
    try:
        r = graph('GET', f'{alta_pagina}/feed', token_pagina, fields=campuri, limit=3)
        print(f'  {len(r.get("data", []))} posts')
    except RuntimeError as err:
        print(f'  Refused: {err}')


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stare', type=Path)
    ap.add_argument('--proba', action='store_true')
    ap.add_argument('--cont', default='', help='cu --proba: doar acest cont de Instagram')
    ap.add_argument('--facebook', action='store_true', help='cu --proba: verifică și paginile de Facebook')
    ap.add_argument('--demo-facebook', action='store_true', help='demonstrație pentru evaluarea aplicației la Meta')
    args = ap.parse_args(argv)
    if not args.proba and not args.demo_facebook and not args.stare:
        ap.error('dă --stare DIR, --proba sau --demo-facebook')
    if PAUZA.exists() and args.stare:
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    doc = json.loads(VEDETE.read_text(encoding='utf-8'))
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        print('Instagram: lipsește META_PAGE_TOKEN; sar peste.')
        return 0
    if args.demo_facebook:
        pagina, token_pagina = deschide_pagina(token)
        demo_facebook(pagina, token_pagina, 'CBuican')
        return 0
    if not args.proba and not doc['conturi']:
        print('Instagram: niciun cont în editorial/vedete.json.')
        return 0
    if args.proba:
        arata_tokenul(token)
    try:
        pagina, _ = deschide_pagina(token)
        ig_id = pagina['instagram_business_account']['id']
        if args.proba and args.facebook and doc.get('facebook_candidati'):  # ~50 de cereri: doar la nevoie
            proba_facebook(doc['facebook_candidati'], token, pagina['id'])
        if not args.cont:
            cont_public(ig_id, token, 'instagram')  # contul Meta există mereu: verifică drepturile
    except (RuntimeError, KeyError) as err:
        print(f'Instagram: tokenul nu poate citi conturi publice ({err}). '
              'Trebuie instagram_basic, instagram_manage_insights și pages_read_engagement.')
        return 0

    def citeste(nume: str) -> dict:
        return cont_public(ig_id, token, nume)

    if args.proba:
        proba(args.cont.split(',') if args.cont else [c['instagram'] for c in doc['conturi']] + doc.get('candidati', []), citeste)
    else:
        ruleaza(args.stare, doc['conturi'], citeste)
    return 0


if __name__ == '__main__':
    sys.exit(main())
