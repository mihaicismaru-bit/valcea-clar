#!/usr/bin/env python3
"""Comentariile de pe Facebook și Instagram, citite și primite cu răspuns doar prin API.

    python3 scripts/comentarii.py citeste <director> [--zile 7]
    python3 scripts/comentarii.py raspunde          # lista aprobată vine din variabila RASPUNSURI

citeste: scrie comentarii.json, cu comentariile altora la care pagina nu a răspuns încă. Jurnalul
rulării e public, deci pe ecran apar doar numere; workflow-ul tipărește fișierul criptat.

raspunde: RASPUNSURI = [{"retea": "facebook" | "instagram", "id": "<id comentariu>", "text": "..."}].
Răspunsul primește semnătura AI, în afară de cel văzut și aprobat de redactor, care are "aprobat": true.
Sare peste comentariile la care am răspuns deja, face pauză între răspunsuri și se oprește la prima eroare, ca să nu pară spam. Respectă sync/pauza.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402
from raport import moment  # noqa: E402

MAX_RASPUNSURI = 15
PAUZA_SECUNDE = 20
MAX_TEXT = 1000
SEMNATURA_AI = '🤖 Răspuns scris cu AI pentru redacția Vâlcea Clar.'  # AI Act, art. 50 alin. 1
CAMPURI_FB = 'id,message,created_time,permalink_url,from,parent{id}'
CAMPURI_IG = 'id,text,timestamp,username'


def _pagini(graph, cale: str, token: str, **parametri) -> list[dict]:
    rez, dupa = [], {}
    for _ in range(5):
        d = graph('GET', cale, token, **parametri, **dupa)
        rez += d.get('data') or []
        paginare = d.get('paging') or {}
        cursor = (paginare.get('cursors') or {}).get('after')
        if not cursor or not paginare.get('next'):
            break
        dupa = {'after': cursor}
    return rez


def fara_raspuns(comentarii: list[dict]) -> list[dict]:
    """Comentariile altora după care, în același fir, nu urmează un răspuns al nostru."""
    ultimul: dict[str, datetime] = {}
    for c in comentarii:
        if c['al_nostru']:
            ultimul[c['fir']] = max(moment(c['cand']), ultimul.get(c['fir'], moment(c['cand'])))
    return [c for c in comentarii if not c['al_nostru']
            and not (c['fir'] in ultimul and ultimul[c['fir']] >= moment(c['cand']))]


def facebook(graph, pagina: str, token: str, de_la: datetime) -> list[dict]:
    rez = []
    postari = _pagini(graph, f'{pagina}/posts', token, limit=50, since=int(de_la.timestamp()),
                      fields='id,message,permalink_url,comments.limit(0).summary(true)')
    for p in postari:
        if not ((p.get('comments') or {}).get('summary') or {}).get('total_count'):
            continue
        lista = _pagini(graph, f'{p["id"]}/comments', token, filter='stream', limit=100, fields=CAMPURI_FB)
        rez += fara_raspuns([{
            'retea': 'facebook', 'id': c['id'], 'text': c.get('message', ''), 'cand': c['created_time'],
            'autor': (c.get('from') or {}).get('name'), 'al_nostru': (c.get('from') or {}).get('id') == pagina,
            'fir': (c.get('parent') or {}).get('id') or c['id'], 'link': c.get('permalink_url'),
            'postare': (p.get('message') or '')[:120]} for c in lista])
    return rez


def instagram(graph, ig: str, cont: str, token: str, de_la: datetime) -> list[dict]:
    rez = []
    for m in _pagini(graph, f'{ig}/media', token, limit=50, since=int(de_la.timestamp()),
                     fields='id,caption,permalink,timestamp,comments_count'):
        if not m.get('comments_count') or moment(m['timestamp']) < de_la:
            continue
        lista = []
        for c in _pagini(graph, f'{m["id"]}/comments', token, limit=50,
                         fields=f'{CAMPURI_IG},replies.limit(50){{{CAMPURI_IG}}}'):
            lista += [{'retea': 'instagram', 'id': x['id'], 'text': x.get('text', ''), 'cand': x['timestamp'],
                       'autor': x.get('username'), 'al_nostru': x.get('username') == cont, 'fir': c['id'],
                       'link': m.get('permalink'), 'postare': (m.get('caption') or '')[:120]}
                      for x in [c, *((c.get('replies') or {}).get('data') or [])]]
        if not lista:  # fără instagram_manage_comments, Graph întoarce o listă goală, nu o eroare
            raise RuntimeError(f'{m["comments_count"]} comentarii numărate, dar niciunul citit; '
                               'probabil lipsește dreptul instagram_manage_comments')
        rez += fara_raspuns(lista)
    return rez


def citeste(iesire: Path, zile: int, token: str, graph=social.graph) -> int:
    de_la = datetime.now(timezone.utc) - timedelta(days=zile)
    date: dict = {'generat': datetime.now(timezone.utc).isoformat(), 'zile': zile}
    try:
        date['drepturi'] = graph('GET', 'debug_token', token, input_token=token)['data'].get('scopes')
    except RuntimeError as err:
        date['drepturi'] = str(err)
    pagina, token = social.deschide_pagina(token)
    ig = pagina.get('instagram_business_account') or {}
    esuate = 0
    for nume, f in (('facebook', lambda: facebook(graph, pagina['id'], token, de_la)),
                    ('instagram', lambda: instagram(graph, ig['id'], ig['username'], token, de_la))):
        try:
            date[nume] = f()
            print(f'{nume}: {len(date[nume])} comentarii fără răspuns')
        except (RuntimeError, KeyError) as err:  # o rețea căzută nu o oprește pe cealaltă
            esuate += 1
            date[nume] = {'eroare': str(err)}
            print(f'{nume}: necitit ({err})')
    iesire.mkdir(parents=True, exist_ok=True)
    (iesire / 'comentarii.json').write_text(json.dumps(date, ensure_ascii=False, indent=1), encoding='utf-8')
    return 1 if esuate else 0


def valideaza(brut: str) -> list[dict]:
    try:
        lista = json.loads(brut)
    except json.JSONDecodeError:
        raise SystemExit('RASPUNSURI nu e JSON valid.') from None
    if not isinstance(lista, list) or not 1 <= len(lista) <= MAX_RASPUNSURI:
        raise SystemExit(f'RASPUNSURI trebuie să aibă între 1 și {MAX_RASPUNSURI} răspunsuri.')
    for r in lista:
        if (not isinstance(r, dict) or set(r) - {'aprobat'} != {'retea', 'id', 'text'} or r['retea'] not in ('facebook', 'instagram')
                or not isinstance(r['id'], str) or not r['id'].replace('_', '').isdigit()
                or not isinstance(r['text'], str) or not 1 <= len(r['text'].strip()) <= MAX_TEXT):
            raise SystemExit('Fiecare răspuns are retea, id (cifre), text (cel mult 1000 de caractere) și, opțional, aprobat.')
    if len({r['id'] for r in lista}) != len(lista):
        raise SystemExit('Același comentariu apare de două ori.')
    return lista


def deja_raspuns(graph, r: dict, pagina: str, cont: str, token: str) -> bool:
    """Am răspuns deja direct sub comentariu? (Un comentariu inexistent dă eroare aici, înainte de trimitere.)"""
    if r['retea'] == 'facebook':
        lista = _pagini(graph, f'{r["id"]}/comments', token, limit=100, fields='from')
        return any((c.get('from') or {}).get('id') == pagina for c in lista)
    lista = _pagini(graph, f'{r["id"]}/replies', token, limit=50, fields='username')
    return any(c.get('username') == cont for c in lista)


def raspunde(lista: list[dict], token: str, graph=social.graph, dormi=time.sleep) -> int:
    pagina, token = social.deschide_pagina(token)
    cont = (pagina.get('instagram_business_account') or {}).get('username', '')
    trimise = 0
    for r in lista:
        try:
            if deja_raspuns(graph, r, pagina['id'], cont, token):
                print(f'{r["retea"]} {r["id"]}: avea deja răspuns, sar peste')
                continue
            if trimise:
                dormi(PAUZA_SECUNDE)
            cale = f'{r["id"]}/{"comments" if r["retea"] == "facebook" else "replies"}'
            nou = graph('POST', cale, token, message=r['text'].strip() + ('' if r.get('aprobat') is True else f'\n\n{SEMNATURA_AI}'))['id']
        except (RuntimeError, OSError, KeyError) as err:
            print(f'{r["retea"]} {r["id"]}: EROARE ({err}). Mă opresc; verifică înainte de reluare.')
            return 1
        trimise += 1
        print(f'{r["retea"]} {r["id"]}: răspuns trimis ({nou})')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='mod', required=True)
    c = sub.add_parser('citeste')
    c.add_argument('iesire', type=Path)
    c.add_argument('--zile', type=int, default=7)
    sub.add_parser('raspunde')
    args = ap.parse_args(argv)
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        raise SystemExit('Secretul META_PAGE_TOKEN lipsește.')
    if args.mod == 'citeste':
        return citeste(args.iesire, args.zile, token)
    lista = valideaza(os.environ.get('RASPUNSURI', ''))
    if social.PAUZA.exists():
        print('Fluxul e pe pauză (sync/pauza există). Nu răspund.')
        return 1
    return raspunde(lista, token)


if __name__ == '__main__':
    sys.exit(main())
