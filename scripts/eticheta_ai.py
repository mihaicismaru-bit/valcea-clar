#!/usr/bin/env python3
"""Eticheta AI oficială a Meta pe clipurile Vocile Vâlcii deja publicate.

Fără argumente doar arată care clipuri o au. Cu --aplica o pune pe cele de pe Facebook.
Pe Instagram se poate doar citi: după publicare, eticheta se pune din aplicație.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402

GRAPH_ETICHETA = 'https://graph.facebook.com/v27.0'  # prima versiune care schimbă eticheta după publicare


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
    args = ap.parse_args(argv)
    social.GRAPH = GRAPH_ETICHETA
    pagina, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    esuate = 0
    for clip, e in social.citeste_json(args.stare / 'vocile.json', {}).items():
        if e.get('facebook'):
            try:
                postare = f'{pagina["id"]}_{social.graph("GET", e["facebook"], token, fields="post_id")["post_id"]}'
                stare = citeste(postare, token)
                if args.aplica and stare != 'da':
                    # Facebook nu lasă eticheta să fie citită înapoi: contează răspunsul la scriere.
                    pusa = social.graph('POST', postare, token, is_ai_generated='true').get('success') is True
                    stare = 'pusă acum' if pusa else 'EȘUAT (fără confirmare)'
                    esuate += not pusa
            except (RuntimeError, OSError, KeyError) as err:
                esuate += 1
                stare = f'EȘUAT ({err})'
            print(f'{clip}, Facebook: {stare}')
        if e.get('instagram'):
            print(f'{clip}, Instagram: {citeste(e["instagram"], token)}')
    return 1 if esuate else 0


if __name__ == '__main__':
    sys.exit(main())
