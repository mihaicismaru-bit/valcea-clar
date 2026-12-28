#!/usr/bin/env python3
"""Corectează textul unor postări și Reels de pe pagina de Facebook.

Primește în CORECTURI un JSON {"<id postare sau Reel>": [["text vechi", "text nou"], ...]}.
Implicit arată textul de acum și pe cel nou; îl schimbă doar cu --aplica. Dacă un text vechi
nu apare exact o dată, postarea rămâne neatinsă.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import social  # noqa: E402


def corecteaza(text: str, perechi: list[list[str]]) -> str:
    for vechi, nou in perechi:
        if not vechi or text.count(vechi) != 1:
            raise ValueError(f'„{vechi}” apare de {text.count(vechi) if vechi else 0} ori')
        text = text.replace(vechi, nou)
    if not text.strip():
        raise ValueError('textul nou e gol')
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--aplica', action='store_true')
    args = ap.parse_args(argv)
    corecturi = json.loads(os.environ['CORECTURI'])
    _, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    esuate = 0
    for postare, perechi in corecturi.items():
        # Postările au id-ul „pagina_postare” și câmpul message; un Reel e un video, cu description.
        camp = 'message' if '_' in postare else 'description'
        try:
            acum = social.graph('GET', postare, token, fields=camp).get(camp, '')
            print(f'--- {postare}\nACUM: {acum}')
            nou = corecteaza(acum, perechi)
            print(f'NOU: {nou}')
            if args.aplica:
                social.graph('POST', postare, token, **{camp: nou})
                citit = social.graph('GET', postare, token, fields=camp).get(camp, '')
                if citit.strip() != nou.strip():
                    raise RuntimeError('textul citit după corectare nu e cel nou')
                print('CORECTAT')
        except (RuntimeError, OSError, ValueError) as err:
            esuate += 1
            print(f'EȘUAT {postare}: {err}')
    print(f'Gata: {len(corecturi) - esuate} reușite, {esuate} eșuate.')
    return 1 if esuate else 0


if __name__ == '__main__':
    sys.exit(main())
