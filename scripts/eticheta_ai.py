#!/usr/bin/env python3
"""Eticheta AI oficială a Meta pe clipurile Vocile Vâlcii și pe cartolinele cu ilustrație deja publicate.

Fără argumente doar arată care o au. Cu --aplica o pune pe cele de pe Facebook.
Pe Instagram se poate doar citi: după publicare, eticheta se pune din aplicație.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402


def citeste(obiect: str, token: str) -> str:
    try:
        v = social.graph('GET', obiect, token, fields='is_ai_generated').get('is_ai_generated')
        return {True: 'da', False: 'nu'}.get(v, 'necunoscut')
    except RuntimeError as err:
        return f'necitit ({err})'


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stare', type=Path, required=True)
    ap.add_argument('--aplica', action='store_true')
    ap.add_argument('--doar', choices=['clipuri', 'ilustratii'])
    args = ap.parse_args(argv)
    social.GRAPH = social.GRAPH_ETICHETA
    pagina, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    esuate = 0
    lista = []  # (nume, postarea de Facebook sau clipul ei, Instagram)
    if args.doar != 'ilustratii':
        lista += [(n, e.get('facebook'), e.get('instagram'), True)
                  for n, e in social.citeste_json(args.stare / 'vocile.json', {}).items()]
    if args.doar != 'clipuri':
        lista += [(n, e.get('facebook'), e.get('instagram'), False)
                  for n, e in social.citeste_json(args.stare / 'postate.json', {}).items()
                  if social.citeste_json(args.stare / 'carduri' / f'{n}.json', {}).get('tip') == 'ilustratie']
    for nume, facebook, instagram, clip in lista:
        if facebook:
            try:
                postare = facebook
                if clip:
                    postare = f'{pagina["id"]}_{social.graph("GET", facebook, token, fields="post_id")["post_id"]}'
                stare = citeste(postare, token)
                if args.aplica and stare != 'da':
                    # Facebook nu lasă eticheta să fie citită înapoi: contează răspunsul la scriere.
                    stare = social.eticheta_ai(postare, token)
            except (RuntimeError, OSError, KeyError) as err:
                stare = f'EȘUAT ({err})'
            esuate += stare.startswith('EȘUAT')
            print(f'{nume}, Facebook: {stare}')
        if instagram:
            print(f'{nume}, Instagram: {citeste(instagram, token)}')
    return 1 if esuate else 0


if __name__ == '__main__':
    sys.exit(main())
