#!/usr/bin/env python3
"""Ghidul de restaurante din „Unde ieșim”: lista cu filtre și pagina fiecărui local.

Datele vin din content/restaurante.json. Notele și comentariile se încarcă în browser din serviciul
din recenzii/; cât timp adresa lui lipsește din content/site.json, paginile nu pomenesc de stele.
"""
import html
import json
import re
from urllib.parse import quote

RUTA = '/unde-iesim/restaurante/'
TIPURI = {'restaurant': 'Restaurant', 'pizza': 'Pizza', 'fast-food': 'Fast-food', 'pub': 'Pub'}
ZILE = {'Mo': 'luni', 'Tu': 'marți', 'We': 'miercuri', 'Th': 'joi', 'Fr': 'vineri', 'Sa': 'sâmbătă', 'Su': 'duminică'}
CORECTURI = 'redactie@valceaclar.ro'
OSM = 'https://www.openstreetmap.org/copyright'


def h(value):
    return html.escape(str(value), quote=True)


def telefon_citibil(numar):
    """0741242347 → 0741 242 347; 0250717956 → 0250 717 956."""
    return f'{numar[:4]} {numar[4:7]} {numar[7:]}'


def program_citibil(regula):
    """Traduce programul din formatul OpenStreetMap; ce nu înțelege întoarce gol, nu ghicește."""
    randuri = []
    for parte in re.split(r'\s*;\s*|,\s+(?=[A-Z][a-z])', str(regula or '').strip()):
        potrivire = re.fullmatch(
            r'(?:((?:Mo|Tu|We|Th|Fr|Sa|Su)(?:[-,](?:Mo|Tu|We|Th|Fr|Sa|Su))*)\s+)?'
            r'(off|closed|\d\d:\d\d-\d\d:\d\d(?:,\d\d:\d\d-\d\d:\d\d)*)', parte)
        if not potrivire:
            return []
        zile, ore = potrivire.groups()
        zile = 'zilnic' if zile in (None, 'Mo-Su') else re.sub(
            r'[A-Z][a-z]', lambda m: ZILE[m[0]], zile).replace('-', '–').replace(',', ', ')
        ore = 'închis' if ore in ('off', 'closed') else ore.replace('-', '–').replace(',', ', ')
        randuri.append((zile, ore))
    return randuri


def harta(local):
    """Căutare după nume și adresă; punctul de pe hartă, când strada nu e sigură."""
    if 'lat' not in local or (local.get('adresa') and not local.get('adresa_aproximativa')):
        cautare = f'{local["nume"]}, {local["adresa"]}, {local["localitate"]}'
    else:
        cautare = f'{local["lat"]},{local["lon"]}'
    return 'https://www.google.com/maps/search/?api=1&query=' + quote(cautare)


def adresa(local):
    strada = local.get('adresa')
    if not strada:
        return local['localitate']
    return f'{"Lângă " if local.get("adresa_aproximativa") else ""}{strada}, {local["localitate"]}'


def tipuri(local):
    return ' · '.join(TIPURI[t] for t in local['tipuri'])


def corectura(local, u_ruta):
    corp = (f'Localul: {local["nume"]} ({u_ruta})\n\nCe trebuie corectat sau completat '
            '(telefon, adresă, program):\n\nSunt clientul / reprezentantul localului: ')
    return f'mailto:{CORECTURI}?subject={quote("Corectură în ghid: " + local["nume"])}&body={quote(corp)}'


def ordonate(localuri):
    """Întâi localurile cu cele mai complete date, apoi alfabetic. Locul nu se cumpără."""
    def cheie(local):
        completat = local['confirmat'] + bool(local.get('telefoane')) + bool(local.get('adresa') and not local.get('adresa_aproximativa'))
        return -completat, re.sub(r'^restaurant(ul)? ', '', local['nume'].lower())
    return sorted(localuri, key=cheie)


def pastile(nume, eticheta, optiuni):
    return (
        f'<div class="ghid-pastile" role="group" aria-label="{h(eticheta)}">'
        + ''.join(
            f'<button type="button" data-filtru="{nume}" data-valoare="{h(valoare)}" '
            f'aria-pressed="{"false" if valoare else "true"}">{h(text)}</button>'
            for valoare, text in optiuni)
        + '</div>'
    )


def card(local, u):
    ruta = u(f'{RUTA}{local["id"]}/')
    telefoane = local.get('telefoane') or []
    alte = local.get('alte_puncte') or []
    suna = (f'<a class="ghid-suna" href="tel:+4{telefoane[0]["numar"]}">Sună {telefon_citibil(telefoane[0]["numar"])}</a>'
            if telefoane else '')
    return (
        f'<article class="ghid-card" data-id="{h(local["id"])}" data-localitate="{h(local["localitate"])}" '
        f'data-tipuri="{h(" ".join(local["tipuri"]))}" data-nume="{h(local["nume"])}">'
        f'<p class="ghid-tip">{h(tipuri(local))}</p>'
        f'<h2><a href="{ruta}">{h(local["nume"])}</a></h2>'
        '<p class="ghid-nota" hidden></p>'
        f'<p class="ghid-adresa">{h(adresa(local))}'
        + (f' și în încă {len(alte)} {"loc" if len(alte) == 1 else "locuri"}' if alte else '')
        + '</p>'
        f'<div class="ghid-actiuni">{suna}<a href="{h(harta(local))}" rel="noopener">Hartă</a></div>'
        '</article>'
    )


def pagina_lista(date, api, u, file_locale):
    localuri = ordonate(date['localuri'])
    numar = {}
    for local in localuri:
        numar[local['localitate']] = numar.get(local['localitate'], 0) + 1
    principale = [loc for loc, n in sorted(numar.items(), key=lambda p: -p[1]) if n >= 3]
    localitati = [('', 'Tot județul')] + [(loc, loc) for loc in principale]
    if len(principale) < len(numar):
        localitati.append(('*', 'Alte localități'))
    folosite = {t for local in localuri for t in local['tipuri']}
    filtre = [('', 'Toate')] + [(t, text) for t, text in TIPURI.items() if t in folosite]
    return (
        f'<div class="ghid" data-ghid="lista" data-api="{h(api)}">'
        '<div class="event-hero"><div class="eyebrow">Unde ieșim</div><h1>RESTAURANTE</h1>'
        '<p>Unde mâncăm în Vâlcea: adresa, telefonul și programul, la un loc.</p></div>'
        + file_locale +
        '<form class="ghid-filtre" role="search" hidden>'
        '<label class="ghid-cauta"><span>Caută un local</span>'
        '<input type="search" name="nume" placeholder="Numele localului" autocomplete="off"></label>'
        + pastile('localitate', 'Localitate', localitati)
        + pastile('tip', 'Fel de local', filtre)
        + '</form>'
        f'<div class="ghid-antet"><p class="ghid-numar" role="status">{len(localuri)} localuri</p>'
        '<label class="ghid-ordine" hidden>Ordine <select><option value="">Date complete</option>'
        '<option value="nota">Nota cititorilor</option><option value="numar">Cele mai multe note</option>'
        '<option value="nume">Alfabetic</option></select></label></div>'
        '<div class="ghid-lista">' + ''.join(card(local, u) for local in localuri) + '</div>'
        '<p class="ghid-gol" hidden>Niciun local nu se potrivește. Încearcă altă localitate sau șterge căutarea.</p>'
        '<aside class="ghid-despre"><h2>Lipsește un local sau e ceva greșit?</h2>'
        f'<p>Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Ghidul de restaurante")}">{CORECTURI}</a>. '
        'Apariția în ghid e gratuită, iar locul în listă nu se cumpără: apar întâi localurile cu datele complete, apoi alfabetic.</p>'
        f'<p>Localurile și pozițiile lor provin din <a href="{OSM}" rel="noopener">OpenStreetMap</a> (licența ODbL), '
        'completate din site-urile localurilor și din ghiduri publice. Sursa fiecărui telefon e pe pagina localului. '
        'De sărbători programul se schimbă, așa că sună înainte.</p></aside>'
        f'<script src="{u("/assets/restaurante.js")}" defer></script></div>'
    )


def bloc_recenzii(local, api):
    if not api:
        return ''
    stele = ''.join(
        f'<label><input type="radio" name="stele" value="{n}" required>'
        f'<span aria-hidden="true">★</span><span class="ghid-ascuns">{n} {"stea" if n == 1 else "stele"}</span></label>'
        for n in range(1, 6))
    return (
        f'<section class="ghid-recenzii" data-ghid="local" data-api="{h(api)}" data-id="{h(local["id"])}" hidden>'
        '<h2>Ce spun cititorii</h2><div class="ghid-rezumat"></div><div class="ghid-comentarii"></div>'
        '<form class="ghid-formular"><h3>Ai mâncat aici?</h3>'
        f'<fieldset class="ghid-stele"><legend>Nota ta</legend>{stele}</fieldset>'
        '<label>Comentariu (opțional)<textarea name="text" rows="4" maxlength="1500" '
        'placeholder="Ce ai mâncat și cum a fost?"></textarea></label>'
        '<label>Numele sau porecla, dacă lași un comentariu<input name="nume" maxlength="40" autocomplete="nickname"></label>'
        '<div class="ghid-om"></div>'
        '<button type="submit">Trimite nota</button>'
        '<p class="ghid-raspuns" role="status"></p>'
        '<p class="ghid-mic">Nu cerem cont sau e-mail. Nota apare imediat, iar comentariul după ce îl citește redacția. '
        'Publicăm și notele proaste. Nu putem verifica dacă autorul a mâncat aici. '
        '<a href="/confidentialitate/">Ce date păstrăm</a></p></form></section>'
    )


def date_structurate(local, url):
    date = {
        '@context': 'https://schema.org', '@type': 'Restaurant' if 'pub' not in local['tipuri'] else 'BarOrPub',
        'name': local['nume'], 'url': url,
        'address': {'@type': 'PostalAddress', 'addressLocality': local['localitate'],
                    'addressRegion': 'Vâlcea', 'addressCountry': 'RO'},
    }
    if 'lat' in local:
        date['geo'] = {'@type': 'GeoCoordinates', 'latitude': local['lat'], 'longitude': local['lon']}
    if local.get('adresa') and not local.get('adresa_aproximativa'):
        date['address']['streetAddress'] = local['adresa']
    if local.get('telefoane'):
        date['telephone'] = '+4' + local['telefoane'][0]['numar']
    text = json.dumps(date, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return f'<script type="application/ld+json">{text}</script>'


def zi(data):
    an, luna, ziua = data.split('-')
    luni = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()
    return f'{int(ziua)} {luni[int(luna) - 1]} {an}'


def provenienta(local):
    osm = f'<a href="{OSM}" rel="noopener">OpenStreetMap</a>'
    if local['confirmat']:
        return (f'Telefon verificat la {zi(local["verificat"])}.' + (f' Poziția pe hartă: {osm}.' if 'lat' in local else ''))
    if 'osm' in local:
        return f'Date preluate din {osm} la {zi(local["verificat"])}, neconfirmate încă de local.'
    return f'Date preluate la {zi(local["verificat"])}, neconfirmate încă de local.'


def pagina_local(local, api, u, url):
    randuri = [('Adresă', f'{h(adresa(local))} <a href="{h(harta(local))}" rel="noopener">Vezi pe hartă</a>')]
    if local.get('alte_puncte'):
        randuri.append(('Și la', '<br>'.join(
            f'{h(adresa({**local, **punct}))} <a href="{h(harta({**local, **punct}))}" rel="noopener">Hartă</a>'
            for punct in local['alte_puncte'])))
    if local.get('telefoane'):
        randuri.append(('Telefon', '<br>'.join(
            f'<a href="tel:+4{t["numar"]}">{telefon_citibil(t["numar"])}</a> '
            f'<small>sursa: <a href="{h(t["url"])}" rel="nofollow noopener">{h(t["sursa"])}</a></small>'
            for t in local['telefoane'])))
    else:
        randuri.append(('Telefon', 'Nu avem încă un număr verificat.'))
    program = program_citibil(local.get('program'))
    if program:
        randuri.append(('Program', '<br>'.join(f'{h(z)}: {h(o)}' for z, o in program)
                        + ' <small>De sărbători poate fi altul, sună înainte.</small>'))
    if local.get('site'):
        eticheta = re.sub(r'^https?://(www\.)?|/$', '', local['site']).split('/')[0]
        randuri.append(('Site', f'<a href="{h(local["site"])}" rel="nofollow noopener">{h(eticheta)}</a>'))
    suna = (f'<a class="ghid-suna" href="tel:+4{local["telefoane"][0]["numar"]}">Sună '
            f'{telefon_citibil(local["telefoane"][0]["numar"])}</a>' if local.get('telefoane') else '')
    return (
        '<div class="ghid ghid-local">'
        f'<a class="back top-back" href="{u(RUTA)}">← Toate restaurantele</a>'
        f'<p class="ghid-tip">{h(tipuri(local))}</p><h1>{h(local["nume"])}</h1>'
        f'<div class="ghid-actiuni">{suna}<a href="{h(harta(local))}" rel="noopener">Hartă</a>'
        f'<a href="https://wa.me/?text={quote(local["nume"] + " " + url)}" rel="nofollow noopener">Trimite pe WhatsApp</a></div>'
        '<dl class="ghid-fisa">' + ''.join(f'<div><dt>{t}</dt><dd>{v}</dd></div>' for t, v in randuri) + '</dl>'
        + bloc_recenzii(local, api) +
        f'<p class="ghid-mic">{provenienta(local)} E localul tău sau ai găsit o greșeală? '
        f'<a href="{h(corectura(local, url))}">Trimite corectura</a>, e gratuit.</p>'
        + date_structurate(local, url)
        + (f'<script src="{u("/assets/restaurante.js")}" defer></script>' if api else '')
        + '</div>'
    )
