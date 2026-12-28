#!/usr/bin/env python3
"""Șterge de pe Facebook și Instagram postările și Reels ale știrilor scoase de pe site.

O știre e scoasă dacă are postări în evidență (ramura redactie-stare), dar nu mai e nici în
content/articles.json, nici în editorial/social. Rezumatele zilei nu se ating decât cu
--rezumate, care le alege pe cele de pe Facebook în care apare măcar o știre scoasă.
Implicit doar arată ce ar șterge; ștergerea cere --sterge și numărul exact de postări.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RETELE = ('facebook', 'instagram')


def de_sters(evidenta: dict, pastrate: set[str]) -> list[tuple[str, str, str]]:
    return [(id_, retea, rand[retea]) for id_, rand in evidenta.items()
            if id_ not in pastrate and not id_.startswith('rezumat-')
            for retea in RETELE if rand.get(retea)]


def rezumate_de_sters(evidenta: dict, pastrate: set[str]) -> list[tuple[str, str, str]]:
    return [(id_, 'facebook', rand['facebook']) for id_, rand in evidenta.items()
            if id_.startswith('rezumat-') and rand.get('facebook')
            and any(stire not in pastrate for stire in rand.get('stiri', []))]


def pastrate() -> set[str]:
    articole = {a['id'] for a in json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))['articles']}
    if not articole:
        raise SystemExit('articles.json e gol; nu șterg nimic.')
    return articole | {f.stem for f in social.SOCIAL.glob('*.json')}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stare', type=Path, required=True)
    ap.add_argument('--sterge', type=int, default=0, help='numărul de postări confirmat la probă')
    ap.add_argument('--rezumate', action='store_true', help='doar rezumatele de pe Facebook cu știri scoase')
    args = ap.parse_args(argv)
    ramase = pastrate()
    fisiere = {n: social.citeste_json(args.stare / n, {}) for n in ('postate.json', 'reels.json')}
    alege = rezumate_de_sters if args.rezumate else de_sters
    lista = [(n, *rand) for n, ev in fisiere.items() for rand in alege(ev, ramase)]
    print(f'{len(lista)} {"rezumate cu știri scoase" if args.rezumate else "postări ale știrilor scoase"}.')
    if args.sterge and args.sterge != len(lista):
        print(f'Am primit confirmare pentru {args.sterge}; mă opresc.')
        return 1
    _, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    esuate = 0
    for nume, id_, retea, postare in lista:
        eticheta = f'{nume.removesuffix(".json")} {retea} {id_}'
        try:
            if args.sterge:
                social.graph('DELETE', postare, token)
                rand = fisiere[nume][id_]
                rand.setdefault('sterse', {})[retea] = rand.pop(retea)
                rand['sters_la'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
                (args.stare / nume).write_text(json.dumps(fisiere[nume], ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
                print(f'ȘTERS {eticheta}')
            else:
                camp = 'permalink' if retea == 'instagram' else 'permalink_url'
                print(f'EXISTĂ {eticheta} {social.graph("GET", postare, token, fields=camp).get(camp, "")}')
        except (RuntimeError, OSError) as err:
            esuate += 1
            print(f'EȘUAT {eticheta}: {err}')
    print(f'Gata: {len(lista) - esuate} reușite, {esuate} eșuate.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
