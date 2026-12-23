#!/usr/bin/env python3
"""Pregătește contul Cloudflare pentru serviciul de recenzii și scrie wrangler.toml.

Rulează din .github/workflows/recenzii.yml, cu CLOUDFLARE_API_TOKEN în mediu. Creează doar ce
lipsește (baza D1, protecția Turnstile, subdomeniul workers.dev), deci se poate rula din nou oricând.
"""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path

API = 'https://api.cloudflare.com/client/v4'
NUME = 'valcea-recenzii'
AICI = Path(__file__).resolve().parent


def cere(metoda, cale, date=None, lipsa_e_ok=False):
    cerere = urllib.request.Request(
        API + cale, method=metoda, data=json.dumps(date).encode() if date is not None else None,
        headers={'Authorization': 'Bearer ' + os.environ['CLOUDFLARE_API_TOKEN'], 'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(cerere, timeout=60) as raspuns:
            return json.load(raspuns)['result']
    except urllib.error.HTTPError as exc:
        if lipsa_e_ok and exc.code == 404:
            return None
        raise SystemExit(f'Cloudflare a refuzat {metoda} {cale}: {exc.code} {exc.read().decode()[:400]}')


def main():
    conturi = cere('GET', '/accounts')
    if len(conturi) != 1:
        raise SystemExit(f'Tokenul trebuie să vadă exact un cont Cloudflare, vede {len(conturi)}.')
    cont = f'/accounts/{conturi[0]["id"]}'

    baze = [b for b in cere('GET', f'{cont}/d1/database?name={NUME}') if b['name'] == NUME]
    baza = baze[0] if baze else cere('POST', f'{cont}/d1/database', {'name': NUME})

    widgeturi = [w for w in cere('GET', f'{cont}/challenges/widgets?per_page=100') if w['name'] == NUME]
    widget = (cere('GET', f'{cont}/challenges/widgets/{widgeturi[0]["sitekey"]}') if widgeturi else
              cere('POST', f'{cont}/challenges/widgets', {'name': NUME, 'domains': ['valceaclar.ro'], 'mode': 'managed'}))
    print(f'::add-mask::{widget["secret"]}')

    subdomeniu = (cere('GET', f'{cont}/workers/subdomain', lipsa_e_ok=True)
                  or cere('PUT', f'{cont}/workers/subdomain', {'subdomain': 'valceaclar'}))['subdomain']

    (AICI / 'wrangler.toml').write_text(
        f'name = "{NUME}"\nmain = "worker.js"\ncompatibility_date = "2026-12-01"\n'
        f'account_id = "{conturi[0]["id"]}"\nworkers_dev = true\n\n'
        f'[vars]\nTURNSTILE_SITEKEY = "{widget["sitekey"]}"\n\n'
        f'[[d1_databases]]\nbinding = "DB"\ndatabase_name = "{NUME}"\ndatabase_id = "{baza["uuid"]}"\n',
        encoding='utf-8')
    secrete = AICI / '.secrete.json'
    secrete.touch(mode=0o600)
    secrete.write_text(json.dumps(
        {'TURNSTILE_SECRET': widget['secret'], 'CHEIE_ADMIN': os.environ['RECENZII_CHEIE_ADMIN']}), encoding='utf-8')
    adresa = f'https://{NUME}.{subdomeniu}.workers.dev'
    with open(os.environ.get('GITHUB_OUTPUT', os.devnull), 'a', encoding='utf-8') as iesire:
        iesire.write(f'adresa={adresa}\n')
    print(f'Serviciul va răspunde la {adresa}')


if __name__ == '__main__':
    main()
