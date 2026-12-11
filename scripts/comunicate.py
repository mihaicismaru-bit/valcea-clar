#!/usr/bin/env python3
"""Comunicatele trimise pe email intră în coada redacției.

Citește prin IMAP căsuța de comunicate (Gmail, parolă de aplicație), doar mesajele
trimise la adresa de comunicate (de ex. cont+comunicate@gmail.com). Fiecare mesaj nou:
- textul lui (corp + PDF-uri atașate) se salvează în <stare>/comunicate/<id>.txt,
  fără adresa expeditorului; fișierul e public pe ramura redactie-stare și e sursa citată;
- intră în coada.json ca element nou, cu textul inclus (text_sursa), ca redacția să nu-l descarce.

Fără secretele GMAIL_ADRESA și GMAIL_PAROLA_APLICATIE scriptul nu face nimic.
"""
from __future__ import annotations

import argparse
import email
import email.policy
import email.utils
import hashlib
import imaplib
import io
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from redactie import html_in_text  # noqa: E402

MAX_TEXT = 12_000
ZILE_IN_URMA = 4


def _id(message_id: str) -> str:
    return 'em-' + hashlib.sha1(message_id.encode('utf-8')).hexdigest()[:10]


def _pdf(date: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ''
    try:
        reader = PdfReader(io.BytesIO(date))
        return '\n\n'.join((p.extract_text() or '').strip() for p in reader.pages[:20])
    except Exception:  # PDF stricat: ignorăm atașamentul, nu mesajul
        return ''


def text_mesaj(msg: email.message.EmailMessage) -> str:
    """Corpul mesajului (text simplu, altfel HTML curățat) plus textul PDF-urilor atașate."""
    parti, simplu, html = [], None, None
    for parte in msg.walk():
        tip = parte.get_content_type()
        if parte.is_multipart():
            continue
        if parte.get_filename() and tip == 'application/pdf':
            text = _pdf(parte.get_payload(decode=True) or b'')
            if text:
                parti.append(f'[Atașament: {parte.get_filename()}]\n{text}')
        elif tip == 'text/plain' and simplu is None and not parte.get_filename():
            simplu = parte.get_content()
        elif tip == 'text/html' and html is None and not parte.get_filename():
            html = parte.get_content()
    corp = (simplu or (html_in_text(html) if html else '')).strip()
    return '\n\n'.join([corp, *parti]).strip()[:MAX_TEXT]


def element_din_mesaj(msg: email.message.EmailMessage, repo: str, acum: str) -> tuple[dict, str]:
    nume, _adresa = email.utils.parseaddr(msg.get('From', ''))
    expeditor = nume.strip() or 'Expeditor necunoscut'
    subiect = ' '.join((msg.get('Subject') or '(fără subiect)').split())
    data = msg.get('Date', '')
    ident = _id(msg.get('Message-ID') or f'{expeditor}|{subiect}|{data}')
    corp = text_mesaj(msg)
    fisier = (f'Comunicat primit pe email de redacția VÂLCEA CLAR\n'
              f'De la: {expeditor}\nSubiect: {subiect}\nData: {data}\n\n{corp}\n')
    url = f'https://github.com/{repo}/blob/redactie-stare/comunicate/{ident}.txt'
    el = {
        'id': ident,
        'sursa': 'email',
        'sursa_nume': f'{expeditor} (comunicat pe email)',
        'url': url,
        'text': subiect,
        'text_sursa': fisier[:MAX_TEXT],
        'tier': 'T2',
        'whitelist': False,
        'zona': '',
        'gasit': acum,
        'stare': 'nou',
    }
    return el, fisier


def citeste_casuta(adresa: str, parola: str, destinatar: str) -> list[email.message.EmailMessage]:
    din = (datetime.now(timezone.utc) - timedelta(days=ZILE_IN_URMA)).strftime('%d-%b-%Y')
    with imaplib.IMAP4_SSL('imap.gmail.com') as imap:
        imap.login(adresa, parola)
        imap.select('INBOX', readonly=True)  # nu marcăm nimic drept citit
        _, date = imap.search(None, 'SINCE', din, 'TO', f'"{destinatar}"')
        mesaje = []
        for num in (date[0] or b'').split():
            _, parti = imap.fetch(num, '(BODY.PEEK[])')
            brut = next((p[1] for p in parti if isinstance(p, tuple)), None)
            if brut:
                mesaje.append(email.message_from_bytes(brut, policy=email.policy.default))
        return mesaje


def adauga_in_coada(stare: Path, mesaje, repo: str) -> int:
    coada_path = stare / 'coada.json'
    coada = json.loads(coada_path.read_text(encoding='utf-8')) if coada_path.exists() else []
    ids = {e['id'] for e in coada}
    acum = datetime.now(timezone.utc).isoformat(timespec='seconds')
    (stare / 'comunicate').mkdir(parents=True, exist_ok=True)
    noi = 0
    for msg in mesaje:
        el, fisier = element_din_mesaj(msg, repo, acum)
        if el['id'] in ids or len(el['text_sursa']) < 200:
            continue
        (stare / 'comunicate' / f'{el["id"]}.txt').write_text(fisier, encoding='utf-8')
        coada.append(el)
        ids.add(el['id'])
        noi += 1
    coada_path.write_text(json.dumps(coada, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return noi


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stare', type=Path, required=True)
    args = ap.parse_args(argv)
    adresa = os.environ.get('GMAIL_ADRESA', '').strip()
    parola = os.environ.get('GMAIL_PAROLA_APLICATIE', '').strip()
    if not adresa or not parola:
        print('Comunicate: lipsesc GMAIL_ADRESA / GMAIL_PAROLA_APLICATIE; sar peste.')
        return 0
    utilizator, domeniu = adresa.split('@', 1)
    destinatar = os.environ.get('GMAIL_DESTINATAR', '').strip() or f'{utilizator}+comunicate@{domeniu}'
    repo = os.environ.get('GITHUB_REPOSITORY', 'mihaicismaru-bit/valcea-clar')
    mesaje = citeste_casuta(adresa, parola, destinatar)
    noi = adauga_in_coada(args.stare, mesaje, repo)
    print(f'Comunicate: {len(mesaje)} mesaje în ultimele {ZILE_IN_URMA} zile, {noi} noi în coadă.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
