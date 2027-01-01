"""Anunță Bing și celelalte motoare din IndexNow (nu și Google) că au apărut pagini noi.

    python3 scripts/indexnow.py          # știrile publicate sau actualizate în ultima zi
    python3 scripts/indexnow.py --tot    # toate adresele din sitemap-ul public

Cheia nu e secretă: protocolul cere ca ea să fie publică, la https://valceaclar.ro/<cheie>.txt.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.request import Request, urlopen

SITE = 'https://valceaclar.ro'
CHEIE = 'b7d1f0c64e9a4c3f8a52e6d90b174c2e'
CAPAT = 'https://api.indexnow.org/indexnow'
ARTICOLE = Path(__file__).resolve().parents[1] / 'content' / 'articles.json'


def _data(valoare):
    try:
        data = datetime.fromisoformat(str(valoare))
    except ValueError:
        return None
    return data if data.tzinfo else None


def adrese_recente(articole: list[dict], acum: datetime, ore: int = 24) -> list[str]:
    limita = acum - timedelta(hours=ore)
    gasite = []
    for a in articole:
        date = [d for d in (_data(a.get(k)) for k in ('published', 'updated')) if d]
        if date and max(date) >= limita:
            gasite.append(f'{SITE}/stiri/{a["id"]}/')
    return [f'{SITE}/', f'{SITE}/stiri/'] + gasite if gasite else []


def adrese_sitemap(xml: str) -> list[str]:
    return [u for u in re.findall(r'<loc>([^<]+)</loc>', xml) if u.startswith(SITE + '/')]


def trimite(adrese: list[str]) -> int:
    corp = {'host': 'valceaclar.ro', 'key': CHEIE, 'keyLocation': f'{SITE}/{CHEIE}.txt', 'urlList': adrese}
    cerere = Request(CAPAT, data=json.dumps(corp).encode('utf-8'), method='POST',
                     headers={'Content-Type': 'application/json; charset=utf-8'})
    with urlopen(cerere, timeout=30) as raspuns:
        return raspuns.status


def main() -> int:
    if '--tot' in sys.argv[1:]:
        with urlopen(Request(f'{SITE}/sitemap.xml', headers={'User-Agent': 'valcea-clar-indexnow/1.0'}), timeout=30) as r:
            adrese = adrese_sitemap(r.read().decode('utf-8'))
    else:
        adrese = adrese_recente(json.loads(ARTICOLE.read_text(encoding='utf-8'))['articles'], datetime.now(timezone.utc))
    if not adrese:
        print('IndexNow: nicio știre nouă, nu trimit nimic.')
        return 0
    print(f'IndexNow: {len(adrese)} adrese trimise, răspuns {trimite(adrese)}.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
