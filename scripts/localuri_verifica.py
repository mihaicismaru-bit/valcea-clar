#!/usr/bin/env python3
"""Caută telefoanele localurilor pe site-urile lor și în ghidurile publice. Nu scrie în ghid.

Citește adresele din editorial/localuri_surse.json și arată ce numere de telefon apar pe fiecare
pagină. Rulează din Actions, după localuri_osm.py; rezultatul se compară cu content/restaurante.json.
"""
import html
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SURSE = ROOT / 'editorial' / 'localuri_surse.json'
TELEFON = re.compile(r'(?<!\d)(?:\+?40|0040|0)[\s.\-/()]*(?:[237](?:[\s.\-/()]*\d){8})(?!\d)')


def normalizeaza(numar):
    """„+40 741 242 347” și „0741.242.347” devin amândouă 0741242347."""
    cifre = re.sub(r'\D', '', numar)
    cifre = re.sub(r'^(?:0040|40)', '0', cifre)
    return cifre if len(cifre) == 10 and cifre.startswith('0') else ''


def telefoane(text):
    return sorted({n for n in map(normalizeaza, TELEFON.findall(text)) if n})


def citeste(url):
    cerere = urllib.request.Request(url, headers={'User-Agent': 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'})
    try:
        with urllib.request.urlopen(cerere, timeout=25) as raspuns:
            pagina = raspuns.read(3_000_000).decode('utf-8', 'replace')
    except (OSError, ValueError) as exc:
        return {'url': url, 'eroare': str(exc)[:120]}
    tel = telefoane(' '.join(re.findall(r'tel:([^"\'>]+)', pagina)))
    text = html.unescape(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', pagina)))
    text = re.sub(r'\s+', ' ', text)
    adresa = re.findall(r'.{0,10}\b(?:Str\.|Strada|Calea|Bd\.|B-dul|Bulevardul|Aleea|Splaiul)\s.{5,60}', text)[:4]
    return {'url': url, 'titlu': (re.findall(r'(?is)<title[^>]*>(.*?)</title>', pagina) or [''])[0].strip()[:90],
            'tel': tel, 'in_text': telefoane(text)[:8], 'adresa': adresa}


def main():
    urluri = json.loads(SURSE.read_text(encoding='utf-8'))['pagini']
    with ThreadPoolExecutor(8) as grup:
        for rezultat in grup.map(citeste, urluri):
            print('VER', json.dumps(rezultat, ensure_ascii=False))


if __name__ == '__main__':
    main()
