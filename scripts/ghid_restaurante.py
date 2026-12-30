#!/usr/bin/env python3
"""Ghidul de restaurante din „Unde ieșim”: lista cu filtre și pagina fiecărui local.

Datele vin din content/restaurante.json. Notele și comentariile se încarcă în browser din serviciul
din recenzii/; cât timp adresa lui lipsește din content/site.json, paginile nu pomenesc de stele.
"""
import html
import json
import math
import re
import unicodedata
from urllib.parse import quote

from scrie_ne import sau_pe_whatsapp

RUTA = '/unde-iesim/restaurante/'
PAGINA_PROPRIE = 8  # localuri; sub atât, un oraș are doar filtru, fiindcă pagina lui ar fi prea săracă
RUTA_MENIU = '/unde-iesim/meniul-zilei/'
TIPURI = {'restaurant': 'Restaurant', 'pizza': 'Pizza', 'fast-food': 'Fast-food', 'pub': 'Pub'}
ZILE = {'Mo': 'luni', 'Tu': 'marți', 'We': 'miercuri', 'Th': 'joi', 'Fr': 'vineri', 'Sa': 'sâmbătă', 'Su': 'duminică'}
CORECTURI = 'redactie@valceaclar.ro'
OSM = 'https://www.openstreetmap.org/copyright'
# scris de scripts/meniuri.py; citit de browser, ca un meniu nou să apară fără republicarea site-ului
MENIURI = '/date/meniuri.json'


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
    telefoane = local.get('telefoane') or []
    alte = local.get('alte_puncte') or []
    pozitie = f' data-lat="{local["lat"]}" data-lon="{local["lon"]}"' if 'lat' in local else ''
    suna = (f'<a class="ghid-suna" href="tel:+4{telefoane[0]["numar"]}" aria-label="Sună la {h(local["nume"])}, '
            f'{telefon_citibil(telefoane[0]["numar"])}">Sună<span> {telefon_citibil(telefoane[0]["numar"])}</span></a>'
            if telefoane else '')
    return (
        f'<article class="ghid-card" data-id="{h(local["id"])}" data-localitate="{h(local["localitate"])}" '
        f'data-tipuri="{h(" ".join(local["tipuri"]))}" data-nume="{h(local["nume"])}"{pozitie}>'
        f'<div><h2><a href="{u(RUTA + local["id"] + "/")}">{h(local["nume"])}</a></h2>'
        f'<p class="ghid-tip">{h(tipuri(local))}</p>'
        f'<p class="ghid-adresa">{h(adresa(local))}'
        + (f' și în încă {len(alte)} {"loc" if len(alte) == 1 else "locuri"}' if alte else '')
        + f'</p><p class="ghid-nota" hidden></p></div>{suna}</article>'
    )


def ruta_localitate(localitate):
    text = unicodedata.normalize('NFD', localitate.lower()).encode('ascii', 'ignore').decode()
    return f'{RUTA}localitate/{re.sub(r"[^a-z0-9]+", "-", text).strip("-")}/'


def numar_localuri(n):
    return '1 local' if n == 1 else f'{n} {"" if 1 <= n % 100 <= 19 else "de "}localuri'


def localitati_principale(localuri, prag=3):
    """Localitățile cu cel puțin `prag` localuri, cele mai multe întâi."""
    numar = {}
    for local in localuri:
        numar[local['localitate']] = numar.get(local['localitate'], 0) + 1
    return {loc: n for loc, n in sorted(numar.items(), key=lambda p: -p[1]) if n >= prag}


def json_ld(date):
    text = json.dumps(date, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c')
    return f'<script type="application/ld+json">{text}</script>'


def pagina_lista(date, api, u, file_locale, localitate='', baza='https://valceaclar.ro'):
    """Lista întregului județ sau, cu `localitate`, pagina unui singur oraș."""
    toate = ordonate(date['localuri'])
    localuri = [local for local in toate if not localitate or local['localitate'] == localitate]
    principale = localitati_principale(toate)
    localitati = [('', 'Tot județul')] + [(loc, loc) for loc in principale] + [('*', 'Alte localități')]
    folosite = {t for local in localuri for t in local['tipuri']}
    filtre = [('', 'Toate')] + [(t, text) for t, text in TIPURI.items() if t in folosite]
    titlu = f'<h1 class="ghid-oras">Restaurante în {h(localitate)}</h1>' if localitate else '<h1>RESTAURANTE</h1>'
    note = '<option value="nota">Nota cititorilor</option><option value="numar">Cele mai multe note</option>' if api else ''
    exemplu = 'Nume, stradă sau „pizza”' if localitate else 'Caută: „pizza Horezu”'
    return (
        f'<div class="ghid" data-ghid="lista" data-api="{h(api)}" data-leaflet="{u("/assets/leaflet/")}">'
        f'<div class="event-hero">{titlu}</div>'
        + file_locale +
        '<form class="ghid-filtre" role="search" hidden>'
        '<label class="ghid-cauta"><span class="ghid-ascuns">Caută după nume, stradă, localitate sau fel de local</span>'
        f'<input type="search" name="q" placeholder="{exemplu}" autocomplete="off"></label>'
        + ('' if localitate else pastile('loc', 'Localitate', localitati))
        + pastile('tip', 'Fel de local', filtre)
        + '</form>'
        f'<div class="ghid-antet"><p class="ghid-numar" role="status">{numar_localuri(len(localuri))}</p>'
        '<div class="ghid-unelte" hidden><button type="button" class="ghid-aproape" aria-pressed="false">Aproape de mine</button>'
        '<button type="button" class="ghid-comuta" aria-pressed="false">Hartă</button></div>'
        f'<label class="ghid-ordine" hidden>Ordine <select name="ord"><option value="">Date complete</option>{note}'
        '<option value="nume">Alfabetic</option></select></label></div>'
        '<p class="ghid-mesaj" role="status" hidden></p>'
        '<div class="ghid-harta" hidden></div>'
        '<div class="ghid-lista">' + ''.join(card(local, u) for local in localuri) + '</div>'
        '<div class="ghid-gol" hidden><p>Niciun local nu se potrivește.</p><button type="button" class="ghid-sterge">Șterge filtrele</button></div>'
        '<button type="button" class="ghid-inca" hidden></button>'
        '<nav class="ghid-orase" aria-label="Pe localități"><h2>Pe localități</h2>'
        + (f'<a href="{u(RUTA)}">Tot județul</a>' if localitate else '')
        + ''.join(f'<a href="{u(ruta_localitate(loc))}">{h(loc)} ({n})</a>' for loc, n in localitati_principale(toate, PAGINA_PROPRIE).items() if loc != localitate)
        + '</nav>'
        '<aside class="ghid-despre"><h2>Lipsește un local sau e ceva greșit?</h2>'
        f'<p>Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Ghidul de restaurante")}">{CORECTURI}</a>{sau_pe_whatsapp("Ghidul de restaurante: ")}. '
        'Apariția în ghid e gratuită, iar locul în listă nu se cumpără: apar întâi localurile cu datele complete, apoi alfabetic.</p>'
        f'<p>Localurile și pozițiile lor provin din <a href="{OSM}" rel="noopener">OpenStreetMap</a> (licența ODbL), '
        'completate din site-urile localurilor și din ghiduri publice. Sursa fiecărui telefon e pe pagina localului. '
        'Reverificăm telefoanele și programul în fiecare săptămână, iar ce nu mai regăsim la sursă în 45 de zile dispare. '
        'De sărbători programul se schimbă, așa că sună înainte.</p></aside>'
        + json_ld({'@context': 'https://schema.org', '@type': 'ItemList', 'numberOfItems': len(localuri),
                   'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': local['nume'],
                                        'url': f'{baza}{RUTA}{local["id"]}/'} for i, local in enumerate(localuri, 1)]})
        + f'<script src="{u("/assets/restaurante.js")}" defer></script></div>'
    )


def distanta(a, b):
    """Kilometri în linie dreaptă."""
    x = math.radians(b['lon'] - a['lon']) * math.cos(math.radians((a['lat'] + b['lat']) / 2))
    return 6371 * math.hypot(x, math.radians(b['lat'] - a['lat']))


def in_apropiere(local, localuri, cate=4, raza=5):
    if 'lat' not in local:
        return []
    alte = [(distanta(local, alt), alt) for alt in localuri if 'lat' in alt and alt['id'] != local['id']]
    return [(km, alt) for km, alt in sorted(alte, key=lambda p: p[0]) if km <= raza][:cate]


def bloc_apropiere(local, localuri, u):
    vecini = in_apropiere(local, localuri)
    if not vecini:
        return ''

    def cat(km):
        return f'{max(50, round(km * 1000, -1)):.0f} m' if km < 0.95 else f'{km:.1f} km'.replace('.', ',')

    return ('<section class="ghid-vecini"><h2>În apropiere</h2><ul>' + ''.join(
        f'<li><a href="{u(RUTA + alt["id"] + "/")}">{h(alt["nume"])}</a><span>{h(tipuri(alt))}, la {cat(km)}</span></li>'
        for km, alt in vecini) + '</ul></section>')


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


def ferestre(local, inainte=''):
    """Paginile localului în ferestrele oficiale Meta, încărcate doar când apasă cititorul."""
    butoane = []
    if local.get('facebook'):
        pagina = f'https://www.facebook.com/{local["facebook"]}'
        butoane.append((f'https://www.facebook.com/plugins/page.php?href={quote(pagina, safe="")}'
                        '&tabs=timeline&width=340&height=600&small_header=true', 'Facebook'))
    if local.get('instagram'):
        butoane.append((f'https://www.instagram.com/{local["instagram"]}/embed/', 'Instagram'))
    if not butoane and not inainte:
        return ''
    return (
        f'<div class="ghid-ferestre"><div class="ghid-actiuni">{inainte}'
        + ''.join(
            f'<button type="button" data-fereastra="{h(adresa_)}" data-titlu="{h(local["nume"])} pe {retea}" '
            f'aria-expanded="false">Vezi pe {retea}</button>' for adresa_, retea in butoane)
        + '</div><div class="ghid-fereastra"></div></div>'
    )


def fotografii(local, u):
    """Fotografia dată de local, dacă avem acordul lui, și pozele din paginile lui oficiale."""
    foto = local.get('foto')
    figura = (f'<figure class="ghid-foto"><img src="{h(foto["url"])}" alt="{h(foto["descriere"])}" loading="lazy">'
              f'<figcaption>Foto: {h(foto["credit"])}</figcaption></figure>' if foto else '')
    pagini = ferestre(local)
    if pagini:
        pagini = ('<section class="ghid-poze"><h2>Fotografii și noutăți de la local</h2>' + pagini +
                  '<p class="ghid-mic">Se deschide pagina localului, încărcată direct de la Meta, care primește atunci '
                  'date despre vizita ta. <a href="/confidentialitate/">Detalii</a></p>'
                  f'<script src="{u("/assets/meniuri.js")}" defer></script></section>')
    return figura, pagini


def pagina_meniul_zilei(date, u, file_locale, meniuri=MENIURI):
    cu_meniu = ordonate([local for local in date['localuri'] if local.get('meniul_zilei') or local.get('instagram')])

    def rand(local):
        telefoane = local.get('telefoane') or []
        suna = (f'<a class="ghid-suna" href="tel:+4{telefoane[0]["numar"]}">Sună {telefon_citibil(telefoane[0]["numar"])}</a>'
                if telefoane else '')
        return (
            f'<article class="meniu-card" data-local="{h(local["id"])}" hidden><h3><a href="{u(RUTA + local["id"] + "/")}">{h(local["nume"])}</a></h3>'
            f'<p class="ghid-adresa">{h(adresa(local))}</p>'
            f'<p class="ghid-mic" data-platforma="{"PapaDream" if (local.get("meniul_zilei") or {}).get("papadream") else ""}"></p>'
            + ferestre(local, suna) + '</article>')

    return (
        f'<div class="ghid" data-meniuri="{h(meniuri)}" data-localuri="{u(RUTA)}">'
        '<div class="event-hero"><h1>MENIUL ZILEI</h1></div>'
        + file_locale +
        '<section><h2 class="meniu-titlu">Meniul de azi</h2>'
        '<p class="meniu-sarbatoare" hidden>Azi e sărbătoare legală. Multe restaurante sunt închise sau nu au meniul zilei, așa că sună înainte.</p>'
        '<p class="meniu-stare" role="status">Se încarcă publicările de azi.</p>'
        '<noscript><p>Lista de azi are nevoie de JavaScript.</p></noscript>'
        '<div class="ghid-lista meniu-azi"></div></section>'
        '<section class="meniu-obicei" hidden><h2 class="meniu-titlu">Au de obicei meniul zilei</h2>'
        '<p>Prețul și felurile de azi le vezi pe pagina lor sau la telefon.</p>'
        '<div class="ghid-lista">' + ''.join(rand(local) for local in cu_meniu) + '</div></section>'
        '<section class="meniu-noutati-bloc" hidden><h2 class="meniu-titlu">Ce au mai publicat azi restaurantele</h2>'
        '<div class="ghid-lista meniu-noutati"></div></section>'
        '<aside class="ghid-despre"><h2>Fără informații vechi</h2>'
        '<p>Meniurile și prețurile apar doar în ziua în care au fost publicate. Un restaurant rămâne în lista '
        '„Au de obicei meniul zilei” doar dacă i-am găsit meniul în ultimele 7 zile, publicat de el sau pe PapaDream.</p>'
        '<h2>Ai un restaurant cu meniul zilei?</h2>'
        f'<p>Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Meniul zilei")}">{CORECTURI}</a> cum se numește '
        'și contul de Instagram pe care îl publici. Apariția e gratuită. '
        'Dacă scrii „meniul zilei” în postare, apare aici singur.</p>'
        '<p>Butoanele Facebook și Instagram încarcă pagina localului direct de la Meta, care primește atunci date despre '
        'vizita ta. <a href="/confidentialitate/">Detalii</a></p></aside>'
        f'<script src="{u("/assets/meniuri.js")}" defer></script></div>'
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
    return json_ld(date)


def zi(data):
    an, luna, ziua = data.split('-')
    luni = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()
    return f'{int(ziua)} {luni[int(luna) - 1]} {an}'


def provenienta(local):
    osm = f'<a href="{OSM}" rel="noopener">OpenStreetMap</a>'
    if local['confirmat']:
        return ('Telefonul e de la local sau dintr-un ghid public.' + (f' Poziția pe hartă: {osm}.' if 'lat' in local else ''))
    if 'osm' in local:
        return f'Date preluate din {osm} la {zi(local["verificat"])}, neconfirmate încă de local.'
    return f'Date preluate la {zi(local["verificat"])}, neconfirmate încă de local.'


def pagina_local(local, api, u, url, localuri=()):
    randuri = [('Adresă', f'{h(adresa(local))} <a href="{h(harta(local))}" rel="noopener">Vezi pe hartă</a>')]
    if local.get('alte_puncte'):
        randuri.append(('Și la', '<br>'.join(
            f'{h(adresa({**local, **punct}))} <a href="{h(harta({**local, **punct}))}" rel="noopener">Hartă</a>'
            for punct in local['alte_puncte'])))
    if local.get('telefoane'):
        randuri.append(('Telefon', '<br>'.join(
            f'<a href="tel:+4{t["numar"]}">{telefon_citibil(t["numar"])}</a> '
            f'<small>sursa: <a href="{h(t["url"])}" rel="nofollow noopener">{h(t["sursa"].split(",")[0])}</a>'
            f'{", regăsit la " + zi(t["verificat"]) if t.get("verificat") else ""}</small>'
            for t in local['telefoane'])))
    else:
        randuri.append(('Telefon', 'Nu avem un număr verificat recent.'))
    program = program_citibil(local.get('program'))
    if program:
        randuri.append(('Program', '<br>'.join(f'{h(z)}: {h(o)}' for z, o in program)
                        + f' <small>sursa: <a href="{h(local["program_sursa"]["url"])}" rel="nofollow noopener">site-ul localului</a>, regăsit la {zi(local["program_verificat"])}. '
                        'De sărbători poate fi altul, sună înainte.</small>'))
    if local.get('meniul_zilei'):
        randuri.append(('Meniul zilei', f'<a href="{u(RUTA_MENIU)}">Vezi ce s-a publicat azi</a>'))
    if local.get('site'):
        eticheta = re.sub(r'^https?://(www\.)?|/$', '', local['site']).split('/')[0]
        randuri.append(('Site', f'<a href="{h(local["site"])}" rel="nofollow noopener">{h(eticheta)}</a>'))
    suna = (f'<a class="ghid-suna" href="tel:+4{local["telefoane"][0]["numar"]}">Sună '
            f'{telefon_citibil(local["telefoane"][0]["numar"])}</a>' if local.get('telefoane') else '')
    figura, pagini = fotografii(local, u)
    return (
        '<div class="ghid ghid-local">'
        f'<a class="back top-back" href="{u(RUTA)}">← Toate restaurantele</a>'
        f'<p class="ghid-tip">{h(tipuri(local))}</p><h1>{h(local["nume"])}</h1>'
        f'<div class="ghid-actiuni">{suna}<a href="{h(harta(local))}" rel="noopener">Hartă</a>'
        f'<a href="https://wa.me/?text={quote(local["nume"] + " " + url)}" rel="nofollow noopener">Trimite pe WhatsApp</a></div>' + figura +
        '<dl class="ghid-fisa">' + ''.join(f'<div><dt>{t}</dt><dd>{v}</dd></div>' for t, v in randuri) + '</dl>'
        + pagini + bloc_recenzii(local, api) + bloc_apropiere(local, localuri, u) +
        f'<p class="ghid-mic">{provenienta(local)} E localul tău sau ai găsit o greșeală? '
        f'<a href="{h(corectura(local, url))}">Trimite corectura</a>{sau_pe_whatsapp(local["nume"] + " " + url + chr(10) + "Corectură: ", "scrie-ne pe WhatsApp")}, e gratuit.</p>'
        + date_structurate(local, url)
        + (f'<script src="{u("/assets/restaurante.js")}" defer></script>' if api else '')
        + '</div>'
    )
