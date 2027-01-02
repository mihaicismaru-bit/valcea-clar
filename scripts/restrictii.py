"""Drumurile naționale din Vâlcea închise sau cu restricții, din tabelele dispeceratului CNAIR.

Pagina nu are câte un link pentru fiecare restricție, deci colectare.py nu le vedea. Fiecare rând din
județ devine un element pentru coadă, cu textul oficial inclus. Trierea decide dacă e știre. Fără AI.
"""
from __future__ import annotations

import hashlib
import re
from datetime import datetime
from zoneinfo import ZoneInfo

RO = ZoneInfo('Europe/Bucharest')
SECTIUNI = {'2': 'drum închis', '5': 'circulație cu restricții'}  # starea carosabilului se schimbă din oră în oră
NUME_COLOANE = {'PANA LA KM': 'PÂNĂ LA KM', 'PANA LA DATA': 'PÂNĂ LA DATA', 'INTRE LOCALITATILE': 'ÎNTRE LOCALITĂȚILE'}


def _data(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text).replace(tzinfo=RO)
    except ValueError:
        return None


def elemente(pagina: str, sursa: dict, acum: datetime) -> list[dict]:
    """Restricțiile în vigoare din județ. Prelungirea aceleiași restricții nu e element nou; altă cauză, da."""
    from schi import _Randuri  # schi importă colectare, care importă modulul de față
    parser = _Randuri()
    parser.feed(pagina)
    randuri = [{NUME_COLOANE.get(k, k): v for k, v in r.items()} for r in parser.randuri]
    randuri = [r for r in randuri if r.get('INDICATIV DRUM') and r.get('DE LA KM')]
    if not randuri:
        raise RuntimeError('tabelele dispeceratului nu mai au forma știută')
    rezultat = []
    for r in randuri:
        stare = SECTIUNI.get(r.get('NR. CRT.', '').split('.')[0])
        intre = r.get('ÎNTRE LOCALITĂȚILE', '').strip(' -')
        if not stare or '(VL)' not in intre:
            continue
        expira = _data(r.get('PÂNĂ LA DATA', ''))
        if expira and expira <= acum:
            continue
        drum = r['INDICATIV DRUM'].replace(' ', '')
        cauza = re.sub(r'\W+', ' ', r.get('CAUZA', '')).strip().lower()
        cheie = '-'.join([drum, r['DE LA KM'], r.get('PÂNĂ LA KM', ''), hashlib.sha1(cauza.encode()).hexdigest()[:8]])
        link = {
            'url': f'{sursa["url"]}#{re.sub(r"[^0-9a-z]+", "-", cheie.lower())}',
            'text': f'CNAIR: {stare} pe {drum}, {intre}: {r.get("CAUZA", "")}'[:300],
            'din_tabel': True,
            'text_sursa': '\n'.join([f'CNAIR, dispeceratul drumurilor naționale, rând din tabel: {stare}.',
                                     *(f'{k}: {v}' for k, v in r.items() if v)]),
        }
        if expira:
            link['expira'] = expira.isoformat()
        rezultat.append(link)
    return rezultat
