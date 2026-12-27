"""Ghidul de schi din „Unde ieșim”: comparația de azi și pagina fiecărei stațiuni.

Tot ce se schimbă (pârtii, vreme, drumuri, prețuri) vine în browser din schi.json, scris de
scripts/schi.py, ca să fie la zi fără republicarea site-ului. Aici e doar scheletul paginii.
"""
import html
import json
import re
from datetime import timedelta
from urllib.parse import quote

RUTA = '/unde-iesim/schi/'
DATE = 'https://raw.githubusercontent.com/mihaicismaru-bit/valcea-clar/redactie-stare/schi.json'
CORECTURI = 'redactie@valceaclar.ro'
LUNI = (11, 12, 1, 2, 3, 4)


def h(value):
    return html.escape(str(value), quote=True)


def in_sezon(zi):
    return zi.month in LUNI


def ruta(statiune):
    return f'{RUTA}{statiune["id"]}/'


def telefon_citibil(numar):
    return f'{numar[:4]} {numar[4:7]} {numar[7:]}'


def stiri(statiune, articole, azi, parse_dt, href):
    """Articolele noastre din ultimele 45 de zile despre stațiune."""
    tipar = re.compile(statiune['stiri'], re.I)
    gasite = []
    for a in articole:
        moment = parse_dt(a.get('published'))
        if moment and moment.date() >= azi - timedelta(days=45) and tipar.search(f'{a.get("headline")} {a.get("dek")}'):
            gasite.append((moment, a))
    gasite.sort(key=lambda p: p[0], reverse=True)
    if not gasite:
        return ''
    return ('<section><h2>Știri de la noi</h2><ul class="schi-stiri">'
            + ''.join(f'<li><a href="{h(href(a))}">{h(a["headline"])}</a></li>' for _, a in gasite[:5]) + '</ul></section>')


def pagina(corp, statiuni, u, file_locale, titlu, date, id_=''):
    alte = ''.join(
        f'<a class="{"is-active" if cheie == id_ else ""}" href="{u(cale)}"{" aria-current=page" if cheie == id_ else ""}>{h(nume)}</a>'
        for cheie, cale, nume in [('', RUTA, 'Comparație'), *((s['id'], ruta(s), s['nume']) for s in statiuni)])
    # datele de care are nevoie browserul; restul paginii e deja scris
    config = [{k: s[k] for k in ('id', 'nume', 'sus', 'jos', 'statie')} for s in statiuni]
    config = json.dumps(config, ensure_ascii=False).replace('<', '\\u003c')
    return (
        f'<div class="ghid schi" data-schi="{h(date)}" data-statiune="{h(id_)}">'
        f'<div class="event-hero"><h1>{h(titlu)}</h1></div>' + file_locale +
        f'<nav class="schi-file" aria-label="Stațiuni">{alte}</nav>'
        '<p class="schi-citire" role="status">Se încarcă datele de azi.</p>'
        '<noscript><p>Datele de azi au nevoie de JavaScript.</p></noscript>'
        '<div class="schi-alerte"></div>' + corp +
        '<aside class="ghid-despre"><h2>De unde vin datele</h2>'
        '<p>Citim sursele de mai multe ori pe zi, de dimineață până seara, din noiembrie până în aprilie. '
        'Lângă fiecare informație scrie când a fost citită sau publicată. Ce nu mai putem confirma dispare de pe pagină.</p>'
        '<p>Pârtiile și prețurile vin de la operatori: <a href="https://transalpinaski.ro/" rel="nofollow noopener">transalpinaski.ro</a> și '
        '<a href="https://skiranca.ro/" rel="nofollow noopener">skiranca.ro</a>. Temperaturile măsurate, zăpada, avertizările și riscul de avalanșă vin de la '
        '<a href="https://www.meteoromania.ro/" rel="noopener">Administrația Națională de Meteorologie</a>. Prognoza e de la '
        '<a href="https://api.met.no/" rel="noopener">MET Norway</a> (licența CC BY 4.0). Drumurile vin de la '
        '<a href="https://dispecerat.andnet.ro/" rel="noopener">dispeceratul CNAIR</a>.</p>'
        f'<p>Ai văzut altceva pe pârtie? Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Ghidul de schi")}">{CORECTURI}</a>.</p></aside>'
        f'<script type="application/json" class="schi-config">{config}</script>'
        f'<script src="{u("/assets/schi.js")}" defer></script></div>'
    )


def caseta_acasa(u, date=DATE):
    """Prima pagină: starea de azi la Transalpina, din aceleași date și cu aceleași limite ca ghidul."""
    transalpina = u(f'{RUTA}transalpina/')
    return (
        f'<section class="schi-acasa" data-schi="{h(date)}" data-acasa aria-labelledby="schi-acasa-titlu">'
        f'<div class="section-head"><h2 id="schi-acasa-titlu"><a href="{transalpina}">Transalpina azi</a></h2>'
        f'<a href="{transalpina}">Tot ghidul →</a></div>'
        '<div class="schi-alerte"></div><dl></dl>'
        '<p class="schi-citire" role="status">Se încarcă datele de azi.</p>'
        f'<div class="schi-acasa-linkuri"><a href="{transalpina}#camere">Camere live</a>'
        f'<a href="{transalpina}#drum">Drumul</a><a href="{transalpina}#mancare">Unde mâncăm</a><a href="{u(RUTA)}">Compară cu Rânca</a></div>'
        f'<script src="{u("/assets/schi.js")}" defer></script></section>'
    )


def pagina_comparatie(ghid, u, file_locale, stiri_html, date=DATE):
    statiuni = ghid['statiuni']
    corp = (
        '<div class="schi-tabel"><table class="schi-comparatie"><caption class="ghid-ascuns">Transalpina și Rânca azi</caption><thead><tr><td></td>'
        + ''.join(f'<th scope="col"><a href="{u(ruta(s))}">{h(s["nume"])}</a><small>{h(s["loc"])}</small></th>' for s in statiuni)
        + '</tr></thead><tbody></tbody></table></div>'
        '<p class="schi-nota-cost ghid-mic" hidden></p>'
        '<section><h2>Drumurile</h2><div data-parte="drumuri"></div></section>'
        '<section><h2>Zăpada</h2><div data-parte="zapada"></div></section>' + stiri_html)
    return pagina(corp, statiuni, u, file_locale, 'Schi la Transalpina și Rânca', date)


def firme(randuri):
    """Telefonul apare abia după ce browserul vede că a fost regăsit recent pe site-ul firmei."""
    return ''.join(
        f'<article class="schi-firma"><h3>{h(f["nume"])}</h3><p>{h(f["unde"])}</p><div class="ghid-actiuni">'
        f'<a class="ghid-suna" href="tel:+4{f["telefon"]}" data-telefon="{f["telefon"]}" hidden>Sună {telefon_citibil(f["telefon"])}</a>'
        f'<a href="{h(f["site"])}" rel="nofollow noopener">Site</a></div></article>' for f in randuri)


def pagina_statiune(statiune, ghid, u, file_locale, stiri_html, date=DATE):
    s = statiune
    destinatie = f'{s["jos"]["lat"]},{s["jos"]["lon"]}'
    camere = ''.join(
        f'<button type="button" data-camera="{h(c["url"])}" data-titlu="{h(s["nume"])}: {h(c["nume"])}" aria-expanded="false" data-verificata="camere" hidden>{h(c["nume"])}</button>'
        for c in s['camere'])
    # camerele care se pot vedea doar pe site-ul lor
    linkuri = ''.join(f'<a href="{h(c["url"])}" data-verificata="camere_linkuri" rel="nofollow noopener" hidden>{h(c["nume"])}</a>' for c in s['camere_linkuri'])
    if linkuri:
        linkuri = f'<div class="schi-camere-linkuri" hidden><p>Se deschid pe camere-live.ro:</p><div class="ghid-actiuni">{linkuri}</div></div>'
    corp = (
        '<section><h2>Azi pe pârtie</h2><div data-parte="partie"></div></section>'
        f'<section id="camere"><h2>Camere live</h2><div class="ghid-actiuni">{camere}</div><div class="schi-cadru"></div>{linkuri}<p class="schi-camere-stare"></p>'
        f'<p class="ghid-mic">Imaginea se încarcă de la WebcamRomania sau YouTube abia după ce apeși. Mai multe camere sunt pe '
        f'<a href="{h(s["camere_sursa"]["url"])}" rel="nofollow noopener">{h(s["camere_sursa"]["nume"])}</a>.</p></section>'
        '<section><h2>Vremea</h2><div data-parte="vreme"></div></section>'
        '<section><h2>Zăpada</h2><div data-parte="zapada"></div></section>'
        '<section id="drum"><h2>Drumul</h2><ul>' + ''.join(f'<li>{h(a)}</li>' for a in s['acces']) + '</ul><div data-parte="drumuri"></div>'
        f'<div class="ghid-actiuni"><a href="https://www.google.com/maps/dir/?api=1&amp;destination={destinatie}" rel="noopener">Traseu pe hartă</a></div></section>'
        '<section><h2>Skipass</h2><div data-parte="skipass"></div></section>'
        '<section><h2>Închirieri și școală de schi</h2><div data-parte="echipament"></div>'
        f'<div class="schi-firme">{firme(s["inchirieri"])}</div></section>'
        f'<section id="mancare"><h2>Unde mâncăm</h2><div class="schi-firme" data-parte="mancare">{firme(s["mancare"])}</div>'
        f'<p>Pentru restul județului vezi <a href="{u("/unde-iesim/restaurante/")}">ghidul de restaurante</a>.</p></section>'
        '<section><h2>La nevoie</h2><p>Sună la 112 sau la Salvamont, <a href="tel:0725826668">0725 826 668</a> (0SALVAMONT).</p></section>' + stiri_html)
    return pagina(corp, ghid['statiuni'], u, file_locale, f'Schi la {s["nume"]}', date, s['id'])
