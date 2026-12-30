"""Contactul pe WhatsApp al redacției: un singur număr, aceleași formulări peste tot.

Pornire: numărul în content/site.json, câmpul „whatsapp” (cifre, cu prefixul țării: 40XXXXXXXXX).
Cât timp câmpul e gol, site-ul rămâne exact ca înainte, cu contactul pe e-mail.
"""
from html import escape
from pathlib import Path
from urllib.parse import quote
import json
import os
import re

ROOT = Path(__file__).resolve().parents[1]
RUTA = '/scrie-ne/'
EMAIL = 'redactie@valceaclar.ro'
# simbolul WhatsApp din Simple Icons (CC0)
SIMBOL = (
    '<svg class="wa-simbol" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198-.57-.347m-5.421 7.403h-.004a9.87 9.87 0 01-5.031-1.378l-.361-.214-3.741.982.998-3.648-.235-.374a9.86 9.86 0 01-1.51-5.26c.001-5.45 4.436-9.884 9.888-9.884 2.64 0 5.122 1.03 6.988 2.898a9.825 9.825 0 012.893 6.994c-.003 5.45-4.437 9.884-9.885 9.884m8.413-18.297A11.815 11.815 0 0012.05 0C5.495 0 .16 5.335.157 11.892c0 2.096.547 4.142 1.588 5.945L.057 24l6.305-1.654a11.882 11.882 0 005.683 1.448h.005c6.554 0 11.89-5.335 11.893-11.893a11.821 11.821 0 00-3.48-8.413Z"/></svg>'
)
CONFIDENTIALITATE = [
    'Mesaje primite pe WhatsApp',
    'Când ne scrii pe WhatsApp primim numărul tău de telefon, numele din profil, textul și fișierele trimise. Le folosim ca să '
    'verificăm informația, să îți răspundem și, dacă se confirmă, să scriem știrea. Nu îți publicăm numele sau numărul fără acordul '
    'tău. Mesajele trec prin Meta, care operează WhatsApp după propriile reguli, și sunt păstrate la furnizorii noștri tehnici, '
    'Cloudflare și GitHub, într-un spațiu care nu e public. Le citește și un sistem de inteligență artificială al companiei '
    'Anthropic, care ne ajută să găsim subiectele și să pregătim răspunsuri. Le ștergem automat după 180 de zile. '
    'La primul mesaj primești automat o mulțumire. Ca să nu o repetăm, păstrăm tot 180 de zile un cod obținut din numărul tău, nu numărul însuși. '
    f'Poți cere ștergerea lor pe WhatsApp sau la {EMAIL}.']


def numar():
    """Numărul activ sau „”. Un număr scris greșit oprește construirea, ca să nu trimitem cititorii la altcineva."""
    valoare = os.environ.get('VALCEA_CLAR_WHATSAPP')
    if valoare is None:
        valoare = json.loads((ROOT / 'content' / 'site.json').read_text(encoding='utf-8')).get('whatsapp', '')
    if valoare and not re.fullmatch(r'407\d{8}', valoare):
        raise ValueError('content/site.json: „whatsapp” trebuie să fie 407 urmat de 8 cifre')
    return valoare


def citibil(nr):
    return f'0{nr[2:5]} {nr[5:8]} {nr[8:]}'


def legatura(mesaj=''):
    return f'https://wa.me/{numar()}' + (f'?text={quote(mesaj, safe="")}' if mesaj else '')


def buton(text, mesaj='', clasa='buton'):
    return f'<a class="{clasa}" href="{escape(legatura(mesaj))}" rel="nofollow noopener">{SIMBOL}{escape(text)}</a>'


def sau_pe_whatsapp(mesaj, text='pe WhatsApp'):
    """Completarea unei propoziții care dă deja adresa de e-mail."""
    return f' sau <a href="{escape(legatura(mesaj))}" rel="nofollow noopener">{text}</a>' if numar() else ''


def invitatie_articol(titlu, url):
    """Sub surse, unde cititorul verifică știrea. Nu cere poze: textul apare și sub accidente sau decese."""
    if not numar():
        return ''
    return ('<aside class="scrie-ne"><p><strong>Știi mai mult sau ai găsit o greșeală?</strong> '
            'Mesajul ajunge doar la redacție.</p>'
            + buton('Scrie-ne pe WhatsApp', f'Despre știrea „{titlu}”\n{url}\n\n', 'buton-contur') + '</aside>')


def invitatie_acasa():
    if not numar():
        return ''
    return ('<aside class="scrie-ne"><p><strong>Ai văzut ceva în Vâlcea?</strong> '
            'Trimite-ne o informație, o poză sau un document. Verificăm înainte să publicăm.</p>'
            + buton('Scrie-ne pe WhatsApp', clasa='buton-contur') + '</aside>')


def pagina(u):
    return (
        '<div class="legal article"><h1>Trimite o informație</h1>'
        '<p class="dek">Ai văzut, ai aflat sau ai pățit ceva ce contează pentru Vâlcea? Spune-ne.</p>'
        f'<div class="scrie-ne-cai">{buton("Scrie-ne pe WhatsApp")}'
        f'<a class="buton-contur" href="mailto:{EMAIL}?subject={quote("Informație pentru VÂLCEA CLAR")}">Trimite un e-mail</a></div>'
        f'<p class="scrie-ne-date">WhatsApp: {citibil(numar())}<br>E-mail: {EMAIL}</p>'
        '<section><h2>Ce ne ajută</h2><ul><li>Ce s-a întâmplat, unde și când.</li>'
        '<li>Poze sau clipuri făcute de tine ori documentul, dacă îl ai.</li>'
        '<li>De unde știi: ai fost acolo, ți-a spus cineva sau ai citit undeva.</li></ul></section>'
        '<section><h2>Ce facem cu mesajul</h2><p>Căutăm confirmarea la o sursă oficială sau într-un document. Publicăm doar ce se '
        'confirmă, așa că nu orice mesaj devine știre. Nu îți publicăm numele sau numărul fără acordul tău. '
        f'<a href="{u("/confidentialitate/")}">Ce date păstrăm</a></p></section>'
        '<section><h2>E o urgență?</h2><p>Sună întâi la <a href="tel:112">112</a>. Nu te pune în pericol pentru o poză.</p></section></div>')
