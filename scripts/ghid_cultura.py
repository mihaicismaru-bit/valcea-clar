#!/usr/bin/env python3
"""Ghidul cultural din „Unde ieșim”: agenda, teatru, concerte, cinema, pagina fiecărui eveniment și a fiecărei săli.

Programul îl adună zilnic scripts/cultura.py. Aici se leagă de evenimentele anunțate în știri (content/events.json)
și se scoate ce nu mai e verificat la zi. „Azi”, „mâine”, filtrele și ascunderea celor trecute le face browserul
(content/cultura.js), ca pagina să nu rămână greșită între două construiri.
"""
import re
from datetime import date, datetime, timedelta
from urllib.parse import quote

from cultura import cheie, gaseste_loc
from ghid_restaurante import CORECTURI, h, json_ld, telefon_citibil, zi
from prospetime import proaspat, zile
from scrie_ne import sau_pe_whatsapp

RUTA = '/unde-iesim/'
RUTA_TEATRU = RUTA + 'teatru/'
RUTA_CONCERTE = RUTA + 'concerte/'
RUTA_CINEMA = RUTA + 'cinema/'
RUTA_EVENIMENT = RUTA + 'eveniment/'
RUTA_LOC = RUTA + 'loc/'
TERMEN_PRET = 14  # zile; casele de bilete schimbă des prețurile
FELURI = {
    'teatru': 'Teatru', 'concert': 'Concert', 'comedie': 'Comedie și stand-up', 'copii': 'Pentru copii', 'film': 'Film',
    'petrecere': 'Petrecere', 'festival': 'Festival', 'expozitie': 'Expoziție', 'sport': 'Sport', 'altele': 'Alte evenimente'}
FILTRE = {**FELURI, 'concert': 'Concerte', 'film': 'Filme', 'petrecere': 'Petreceri', 'festival': 'Festivaluri', 'expozitie': 'Expoziții'}
CATEGORII = {'spectacol': 'altele', 'concert': 'concert', 'teatru': 'teatru', 'film': 'film', 'sport': 'sport',
             'festival': 'festival', 'expoziție': 'expozitie', 'expozitie': 'expozitie'}
LUNI_SCURT = ['ian', 'feb', 'mar', 'apr', 'mai', 'iun', 'iul', 'aug', 'sep', 'oct', 'noi', 'dec']
LUNI = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()
SAPTAMANA = ['luni', 'marți', 'miercuri', 'joi', 'vineri', 'sâmbătă', 'duminică']


def numar(n, unu, multe):
    return f'1 {unu}' if n == 1 else f'{n} {"" if n == 0 or 1 <= n % 100 <= 19 else "de "}{multe}'


def lei(suma):
    if suma != int(suma):
        return f'{suma:.2f}'.replace('.', ',') + ' lei'
    return numar(int(suma), 'leu', 'lei')


def ziua_lunga(data):
    d = date.fromisoformat(data[:10])
    return f'{SAPTAMANA[d.weekday()]}, {d.day} {LUNI[d.month - 1]}'


def ora(e):
    return e['start'][11:16]


def pana(e):
    """Până când mai are rost să apară: o oră de la început, ultima zi la festivaluri, toată ziua când ora lipsește."""
    sfarsit = e.get('sfarsit') or ''
    if sfarsit[:10] > e['start'][:10]:
        return sfarsit[:10] + 'T23:59'
    if not ora(e):
        return e['start'][:10] + 'T23:59'
    return (datetime.fromisoformat(e['start']) + timedelta(hours=1)).isoformat(timespec='minutes')


def din_stiri(eveniment, locuri):
    """Un rând din content/events.json, adus la forma programului cultural."""
    start = str(eveniment.get('event_start') or eveniment.get('start') or '')[:10]
    if eveniment.get('start_time'):
        start += 'T' + eveniment['start_time']
    pret = str(eveniment.get('price') or '').strip()
    sfarsit = str(eveniment.get('event_end') or '')[:10]
    return {
        'titlu': str(eveniment.get('title') or 'Eveniment'), 'fel': CATEGORII.get(str(eveniment.get('category') or '').lower(), 'altele'),
        'start': start, **({'sfarsit': sfarsit} if sfarsit > start[:10] else {}),
        'loc': gaseste_loc(str(eveniment.get('venue') or ''), locuri), 'loc_nume': str(eveniment.get('venue') or ''),
        'localitate': str(eveniment.get('locality') or ''),
        'intrare': pret[:1].upper() + pret[1:] if pret else 'Intrare liberă' if eveniment.get('price_status') == 'free' else '',
        'bilete': [{'vanzator': 'Bilete', 'url': eveniment['ticket_url'], 'preturi': []}] if eveniment.get('ticket_url') else [],
        'stire': eveniment.get('story_id'), 'sursa': {'nume': 'sursa', 'url': eveniment.get('source_url') or ''},
        'verificat': str(eveniment.get('checked_at') or '')[:10]}


def trecut(e, azi):
    return max(e['start'], e.get('sfarsit') or '')[:10] < azi.isoformat()


def agenda(program, ghid, stiri, azi):
    """Toate evenimentele de azi încolo, verificate la zi, fiecare o singură dată."""
    toate = {}
    for e in (program.get('evenimente') or []) + ghid['evenimente']:
        if trecut(e, azi) or not proaspat(e.get('verificat'), azi):
            continue
        e = {**e, 'id': e.get('id') or re.sub(r'[^a-z0-9]+', '-', e['titlu'].lower()).strip('-') + '-' + e['start'][:10]}
        vechi = zile(e['verificat'], azi) > TERMEN_PRET
        if vechi:
            e.pop('preturi', None)
        e['bilete'] = [{**b, 'preturi': [] if vechi else b.get('preturi') or []} for b in e.get('bilete') or []]
        toate.setdefault(cheie(e), e)
    for rand in stiri:
        e = din_stiri(rand, ghid['locuri'])
        # events.json se curăță doar când intră o știre nouă; până atunci cele trecute se opresc aici
        if trecut(e, azi):
            continue
        if e['loc'] and cheie(e) in toate:
            comun = toate[cheie(e)]
            toate[cheie(e)] = {**comun, 'stire': e['stire'], 'intrare': comun.get('intrare') or e['intrare']}
        else:
            toate[f'{cheie(e)}|{e["stire"]}'] = e
    return sorted(toate.values(), key=lambda e: (e['start'], e['titlu']))


def locuri_la_zi(ghid, program, azi):
    """Sălile; telefonul, casa și prețurile apar doar dacă au fost regăsite la sursă în termen."""
    rezultat = []
    for loc in ghid['locuri']:
        verificat = max(loc['verificat'], (program.get('locuri') or {}).get(loc['id'], ''))
        loc = {**loc, 'verificat': verificat}
        if not proaspat(verificat, azi):
            loc = {c: v for c, v in loc.items() if c not in ('telefoane', 'casa', 'preturi', 'nota_pret')}
        rezultat.append(loc)
    return rezultat


# --- Bucăți comune ---

def preturi(e):
    toate = [p for _, p in e.get('preturi') or []] or [p for b in e.get('bilete') or [] if not b.get('epuizat') for _, p in b['preturi']]
    return sorted(set(toate))


def pret_scurt(e):
    sume = preturi(e)
    if sume:
        return ('de la ' if len(sume) > 1 else '') + lei(sume[0])
    if e.get('intrare'):
        return e['intrare']
    bilete = e.get('bilete') or []
    return 'Bilete epuizate' if bilete and all(b.get('epuizat') for b in bilete) else 'Preț nepublicat'


def nume_loc(e, locuri):
    loc = next((l for l in locuri if l['id'] == e.get('loc')), None)
    return (loc.get('scurt') or loc['nume']) if loc else e.get('loc_nume') or ''


def legatura(e, u):
    if e.get('id'):
        return u(f'{RUTA_EVENIMENT}{e["id"]}/')
    return u(f'/stiri/{e["stire"]}/') if e.get('stire') else h((e.get('sursa') or {}).get('url') or RUTA)


def card(e, u, locuri):
    start = date.fromisoformat(e['start'][:10])
    ziua = str(start.day)
    if (e.get('sfarsit') or '')[:7] == e['start'][:7] and e['sfarsit'][:10] > e['start'][:10]:
        ziua = f'{start.day}–{int(e["sfarsit"][8:10])}'
    bilete = [b for b in e.get('bilete') or [] if not b.get('epuizat')]
    link = legatura(e, u)
    # la mai multe case de bilete, alegerea se face pe pagina evenimentului, unde sunt prețurile
    cta = (f'<a class="event-cta event-cta--ticket" href="{h(bilete[0]["url"])}" rel="nofollow noopener" aria-label="Bilete la {h(e["titlu"])}">Bilete</a>'
           if len(bilete) == 1 else f'<a class="event-cta{" event-cta--ticket" if bilete else ""}" href="{link}" '
           f'aria-label="{"Bilete" if bilete else "Detalii"}: {h(e["titlu"])}">{"Bilete" if bilete else "Detalii"}</a>')
    detalii = [ora(e) or 'Ora nu e publicată', nume_loc(e, locuri), e.get('localitate') if e.get('localitate') not in ('', None, 'Râmnicu Vâlcea') else '']
    return (
        f'<article class="event-card" data-start="{e["start"]}" data-pana="{pana(e)}" data-fel="{e.get("fel", "altele")}">'
        f'<div class="event-date"><small>{SAPTAMANA[start.weekday()][:3] if start.weekday() != 5 else "sâm"}</small><strong>{ziua}</strong><span>{LUNI_SCURT[start.month - 1].upper()}</span></div>'
        f'<div class="event-copy"><div class="event-category"><b class="event-cand" hidden></b>{h(FELURI[e.get("fel", "altele")])}</div>'
        f'<h2><a href="{link}">{h(e["titlu"])}</a></h2>'
        f'<div class="event-facts">{"".join(f"<span>{h(d)}</span>" for d in detalii if d)}</div>'
        f'<p class="event-pret">{h(pret_scurt(e))}</p></div>'
        f'<div class="event-action">{cta}</div></article>')


def pe_luni(evenimente, u, locuri):
    grupe = {}
    for e in evenimente:
        grupe.setdefault(e['start'][:7], []).append(e)
    return ''.join(
        f'<section class="event-month" id="{LUNI[int(luna[5:]) - 1]}-{luna[:4]}"><div class="event-month-head"><h2>{LUNI[int(luna[5:]) - 1]} {luna[:4]}</h2></div>'
        + ''.join(card(e, u, locuri) for e in randuri) + '</section>' for luna, randuri in grupe.items())


def pastile(nume, eticheta, optiuni):
    return (f'<div class="ghid-pastile" role="group" aria-label="{h(eticheta)}">' + ''.join(
        f'<button type="button" data-filtru="{nume}" data-valoare="{h(v)}" aria-pressed="{"false" if v else "true"}">{h(t)}</button>'
        for v, t in optiuni) + '</div>')


def script(u):
    return f'<script src="{u("/assets/cultura.js")}" defer></script>'


def invitatie(u_trimite):
    return ('<aside class="event-tip"><strong>Știi un eveniment care lipsește?</strong>'
            '<span>Apariția în agendă e gratuită. Ne trebuie data, locul și un link public.</span>'
            f'<a class="buton" href="{u_trimite}">Trimite evenimentul</a></aside>')


def despre():
    return ('<aside class="ghid-despre"><h2>De unde vin datele</h2><p>De la teatre, Filarmonică, cinematografe și casele de bilete, citite din nou în fiecare zi. '
            'Dacă un spectacol se anulează sau își schimbă data la sursă, se schimbă și aici. Unde scrie „nepublicat”, organizatorul nu a anunțat încă. '
            f'Ai găsit o greșeală? Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Agenda culturală")}">{CORECTURI}</a>.</p></aside>')


# --- Listele ---

def cinema_azi(program, u):
    """Trimiterea spre cinema; orele de azi le alege browserul."""
    seanse = sorted((s['start'], f['film']) for z in (program.get('cinema') or {}).get('zile') or [] for f in z['filme'] for s in f['seanse'])
    if not seanse:
        return ''
    filme = program['cinema']['filme']
    titluri = list(dict.fromkeys(filme[f]['titlu'] for _, f in seanse))
    return (f'<a class="sala-comparatie cinema-azi" href="{u(RUTA_CINEMA)}" data-seanse="{h(" ".join(s for s, _ in seanse))}">'
            f'<strong>La cinema: {h(", ".join(titluri[:3]))}</strong><span>Vezi {numar(len(titluri), "film", "filme")}, cu ore și bilete</span></a>')


def pagina_agenda(evenimente, program, locuri, u, file_locale, trimite, urmareste=''):
    feluri = [f for f in FELURI if any(e.get('fel', 'altele') == f for e in evenimente)]
    return (
        f'<div class="event-hub ghid" data-cultura="agenda" data-unu="eveniment" data-multe="evenimente">'
        '<div class="event-hero"><h1>UNDE IEȘIM</h1><p>Teatru, concerte, comedie și filme în Vâlcea, cu ora, prețul și locul de unde iei bilet.</p></div>'
        + file_locale + cinema_azi(program, u) +
        '<form class="ghid-filtre" hidden>'
        + pastile('cand', 'Când', [('', 'Oricând'), ('azi', 'Azi'), ('maine', 'Mâine'), ('weekend', 'În weekend'), ('30', 'În 30 de zile')])
        + pastile('fel', 'Fel de eveniment', [('', 'Toate')] + [(f, FILTRE[f]) for f in feluri]) + '</form>'
        '<section class="event-agenda" id="agenda"><div class="event-agenda-title"><h2>Agenda verificată</h2>'
        f'<span class="ghid-numar" role="status">{numar(len(evenimente), "eveniment", "evenimente")}</span></div>'
        + pe_luni(evenimente, u, locuri) +
        '<div class="ghid-gol" hidden><p>Nimic în agendă pentru alegerea asta.</p><button type="button" class="ghid-sterge">Arată toate evenimentele</button></div></section>'
        + invitatie(trimite) + despre() + urmareste + script(u) + '</div>')


def card_loc(loc, u):
    telefoane = loc.get('telefoane') or []
    return (
        f'<article class="loc-card"><h3><a href="{u(RUTA_LOC + loc["id"] + "/")}">{h(loc["nume"])}</a></h3>'
        f'<p>{h(loc["ce"])}</p><p class="ghid-adresa">{h(loc["adresa"])}</p>'
        + (f'<p>Casa de bilete: {h(loc["casa"])}</p>' if loc.get('casa') else '')
        + (f'<p class="sala-pret">{h(loc["preturi"][0][0])}: <b>{h(loc["preturi"][0][1])}</b></p>' if loc.get('preturi') else '')
        + (f'<a class="ghid-suna" href="tel:+4{telefoane[0]["numar"]}">Sună {telefon_citibil(telefoane[0]["numar"])}</a>' if telefoane else '')
        + '</article>')


def pagina_fel(titlu, text, feluri, tip_loc, evenimente, locuri, u, file_locale, trimite, urmareste=''):
    """Pagina de teatru, respectiv de concerte: ce urmează, apoi sălile, cu telefon, casă și prețuri."""
    alese = [e for e in evenimente if e.get('fel') in feluri]
    sali = [l for l in locuri if tip_loc in l['se_vede'].split()]
    folosite = [f for f in feluri if any(e['fel'] == f for e in alese)]
    return (
        f'<div class="event-hub ghid" data-cultura="agenda" data-unu="eveniment" data-multe="evenimente"><div class="event-hero"><h1>{h(titlu)}</h1><p>{h(text)}</p></div>'
        + file_locale + ('<form class="ghid-filtre" hidden>' + pastile('fel', 'Fel', [('', 'Toate')] + [(f, FILTRE[f]) for f in folosite]) + '</form>' if len(folosite) > 1 else '')
        + '<section class="event-agenda" id="agenda"><div class="event-agenda-title"><h2>Ce urmează</h2>'
        f'<span class="ghid-numar" role="status">{numar(len(alese), "eveniment", "evenimente")}</span></div>' + pe_luni(alese, u, locuri)
        + f'<div class="ghid-gol"{" hidden" if alese else ""}><p>Nu e nimic anunțat acum. Verificăm în fiecare zi.</p></div></section>'
        '<section class="loc-lista"><h2>Sălile, pe scurt</h2><div class="loc-grila">' + ''.join(card_loc(l, u) for l in sali) + '</div></section>'
        + invitatie(trimite) + despre() + urmareste + script(u) + '</div>')


# --- Cinema ---

def rand_film(film, seanse):
    detalii = [', '.join(film['genuri'][:3]), f'{film["durata"] // 60} h {film["durata"] % 60:02d} min' if film.get('durata') else '', film.get('varsta')]
    grupe = {}
    for s in seanse:
        grupe.setdefault((s['format'], s['limba']), []).append(s)
    ore = ''.join(
        f'<div class="film-ore"><span>{h(" ".join(filter(None, grup)))}</span>' + ''.join(
            (f'<a href="{h(s["link"])}" rel="nofollow noopener" data-pana="{s["start"]}" aria-label="Bilete la {h(film["titlu"])}, ora {s["start"][11:]}">{s["start"][11:]}</a>'
             if s.get('link') and not s.get('epuizat') else f'<span class="film-plin" data-pana="{s["start"]}">{s["start"][11:]}{" epuizat" if s.get("epuizat") else ""}</span>')
            for s in rand) + '</div>' for grup, rand in grupe.items())
    limbi = ' '.join(sorted({s['limba'] for s in seanse if s['limba']}))
    return (f'<article class="film" data-limba="{limbi}"><div><h3><a href="{h(film["link"])}" rel="nofollow noopener">{h(film["titlu"])}</a></h3>'
            f'<p>{h(" · ".join(d for d in detalii if d))}</p></div><div>{ore}</div></article>')


def tabel(randuri):
    return ('<div class="sala-tabel"><table><tbody>' + ''.join(
        f'<tr><th scope="row">{h(n)}</th><td>{h(p)}</td></tr>' for n, p in randuri) + '</tbody></table></div>')


def pagina_cinema(program, evenimente, locuri, u, file_locale, azi):
    cinema = program.get('cinema') or {}
    zile_cinema = [z for z in cinema.get('zile') or [] if z['zi'] >= azi.isoformat() and z['filme']]
    filme = cinema.get('filme') or {}
    mall = next(l for l in locuri if l['id'] == 'cinema-city')
    geo = next(l for l in locuri if l['id'] == 'cinema-geo-saizescu')
    dublate = any(s['limba'] == 'dublat' for z in zile_cinema for f in z['filme'] for s in f['seanse'])
    sectiuni = ''.join(
        f'<section class="cinema-day" data-zi="{z["zi"]}"><h2>{ziua_lunga(z["zi"])}</h2>'
        + ''.join(rand_film(filme[f['film']], f['seanse']) for f in sorted(z['filme'], key=lambda f: f['seanse'][0]['start']))
        + '</section>' for z in zile_cinema)
    if zile_cinema:
        program_mall = (
            '<form class="ghid-filtre" hidden>' + pastile('zi', 'Ziua', [(z['zi'], ziua_lunga(z['zi'])) for z in zile_cinema])
            + (pastile('limba', 'Limba', [('', 'Toate filmele'), ('dublat', 'Dublate în română')]) if dublate else '') + '</form>'
            + sectiuni + '<div class="ghid-gol" hidden><p>Niciun film pentru alegerea asta. Încearcă altă zi.</p></div>'
            f'<p class="ghid-mic">Program Cinema City, citit la {zi(cinema["la"][:10])}, ora {cinema["la"][11:16]}. Apasă pe oră ca să alegi locul.</p>')
    else:
        program_mall = f'<p>Programul nu a putut fi citit azi. <a href="{h(mall["site"])}" rel="noopener">Vezi-l la Cinema City</a>.</p>'
    curand = ''.join(f'<li><a href="{h(filme[c["film"]]["link"])}" rel="nofollow noopener">{h(filme[c["film"]]["titlu"])}</a><span>din {ziua_lunga(c["zi"]).split(", ")[1]}</span></li>'
                     for c in cinema.get('in_curand') or [] if c['zi'] > azi.isoformat())
    speciale = [e for e in evenimente if e.get('fel') == 'film']
    telefon = (geo.get('telefoane') or [None])[0]
    return (
        '<div class="ghid cinema" data-cultura="cinema"><div class="event-hero"><h1>CINEMA</h1></div>' + file_locale
        + f'<section><div class="utility-section-head"><h2>{h(mall["nume"])}</h2><span>Program verificat</span></div>'
        f'<p class="ghid-adresa">{h(mall["adresa"])}. {h(mall.get("nota_pret") or "")}</p>' + program_mall + '</section>'
        + (f'<section class="ghid-vecini"><h2>În curând, cu bilete în vânzare</h2><ul>{curand}</ul></section>' if curand else '')
        + f'<section class="cinema-geo"><div class="utility-section-head"><h2>{h(geo["nume"])}</h2></div><p class="ghid-adresa">{h(geo["adresa"])}. {h(geo["ce"])}</p>'
        + ''.join(card(e, u, locuri) for e in speciale)
        + ('<p' + (f' data-dupa="{max(pana(e) for e in speciale)}" hidden' if speciale else '') + '>Cinematograful nu are acum filme anunțate online.'
           + (' Pentru programul zilei, sună la casă.' if telefon else '') + '</p>')
        + (f'<div class="ghid-actiuni"><a class="ghid-suna" href="tel:+4{telefon["numar"]}">Sună {telefon_citibil(telefon["numar"])}</a>'
           f'<a href="{u(RUTA_LOC + geo["id"] + "/")}">Spectacole și detalii</a></div>' if telefon else '')
        + (f'<p>Casa de bilete: {h(geo["casa"])}.</p>' if geo.get('casa') else '')
        + (tabel(geo['preturi']) + f'<p>{h(geo["nota_pret"])}</p><p class="ghid-mic">Prețuri de pe <a href="{h(geo["sursa"]["url"])}" rel="nofollow noopener">site-ul cinematografului</a>, regăsite la {zi(geo["verificat"])}.</p>' if geo.get('preturi') else '')
        + '</section>' + script(u) + '</div>')


# --- Pagina unui eveniment și a unei săli ---

def harta(nume, adresa, localitate):
    return 'https://www.google.com/maps/search/?api=1&query=' + quote(', '.join(filter(None, (nume, adresa, localitate))))


def bloc_bilete(e):
    randuri = []
    if e.get('preturi'):
        randuri.append(('La organizator', '', e['preturi'], False))
    for b in e.get('bilete') or []:
        if b['preturi'] and not b.get('epuizat'):
            randuri.append((b['vanzator'], b['url'], b['preturi'], b.get('comision')))
    if not randuri:
        return ''
    ieftin = ''
    minime = sorted((min(p for _, p in lista), nume) for nume, _, lista, _ in randuri)
    if len(minime) > 1 and minime[0][0] < minime[1][0]:
        ieftin = f'<p>Cel mai ieftin bilet e pe <b>{h(minime[0][1])}</b>: {lei(minime[0][0])}, față de {lei(minime[1][0])} pe {h(minime[1][1])}.</p>'
    return ('<section class="sala-bloc"><h2>Prețuri</h2>' + ieftin + ''.join(
        (f'<h3>{h(nume)}</h3>' if len(randuri) > 1 else '') + tabel([(n, lei(p)) for n, p in lista])
        + (f'<p class="ghid-mic">Comisionul {h(nume)} e inclus.</p>' if comision else '') for nume, _, lista, comision in randuri)
        + f'<p class="ghid-mic">Prețuri citite la {zi(e["verificat"])}. Ofertele cu număr limitat de bilete se pot termina.</p></section>')


def date_structurate(e, loc, url):
    adresa = {'@type': 'PostalAddress', 'addressLocality': (loc or {}).get('localitate') or e.get('localitate') or 'Râmnicu Vâlcea', 'addressRegion': 'Vâlcea', 'addressCountry': 'RO'}
    strada = (loc or {}).get('adresa') or e.get('adresa')
    if strada:
        adresa['streetAddress'] = strada
    tip = {'teatru': 'TheaterEvent', 'copii': 'ChildrensEvent', 'concert': 'MusicEvent', 'comedie': 'ComedyEvent', 'film': 'ScreeningEvent', 'festival': 'Festival'}
    rezultat = {'@context': 'https://schema.org', '@type': tip.get(e.get('fel'), 'Event'), 'name': e['titlu'], 'url': url, 'startDate': e['start'],
                'eventStatus': 'https://schema.org/EventScheduled', 'eventAttendanceMode': 'https://schema.org/OfflineEventAttendanceMode',
                'location': {'@type': 'Place', 'name': (loc or {}).get('nume') or e.get('loc_nume') or 'Râmnicu Vâlcea', 'address': adresa}}
    if e.get('sfarsit'):
        rezultat['endDate'] = e['sfarsit']
    if e.get('descriere'):
        rezultat['description'] = e['descriere']
    if e.get('organizator'):
        rezultat['organizer'] = {'@type': 'Organization', 'name': e['organizator']}
    oferte = [{'@type': 'Offer', 'url': b['url'], 'price': min(p for _, p in b['preturi'] or e['preturi']), 'priceCurrency': 'RON',
               'availability': 'https://schema.org/' + ('SoldOut' if b.get('epuizat') else 'InStock')}
              for b in e.get('bilete') or [] if b['preturi'] or e.get('preturi')]
    if oferte:
        rezultat['offers'] = oferte
    return json_ld(rezultat)


def calendar(e, loc, url):
    """Fișierul .ics; ora României, cu ora de vară calculată de calendar din TZID."""
    def curat(text):
        return re.sub(r'([,;\\])', r'\\\1', text)

    def moment(text):
        return re.sub(r'[-:]', '', text) + '00'
    if ora(e):
        final = e['sfarsit'] if 'T' in (e.get('sfarsit') or '') else (datetime.fromisoformat(e['start']) + timedelta(hours=2)).isoformat(timespec='minutes')
        cand = [f'DTSTART;TZID=Europe/Bucharest:{moment(e["start"])}', f'DTEND;TZID=Europe/Bucharest:{moment(final)}']
    else:
        ultima = date.fromisoformat((e.get('sfarsit') or e['start'])[:10]) + timedelta(days=1)
        cand = [f'DTSTART;VALUE=DATE:{e["start"][:10].replace("-", "")}', f'DTEND;VALUE=DATE:{ultima:%Y%m%d}']
    unde = ', '.join(filter(None, ((loc or {}).get('nume') or e.get('loc_nume'), (loc or e).get('adresa'), 'Râmnicu Vâlcea')))
    fus = ['BEGIN:VTIMEZONE', 'TZID:Europe/Bucharest', 'BEGIN:STANDARD', 'DTSTART:19701025T040000', 'RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU',
           'TZOFFSETFROM:+0300', 'TZOFFSETTO:+0200', 'END:STANDARD', 'BEGIN:DAYLIGHT', 'DTSTART:19700329T030000',
           'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU', 'TZOFFSETFROM:+0200', 'TZOFFSETTO:+0300', 'END:DAYLIGHT', 'END:VTIMEZONE']
    return '\r\n'.join(['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Valcea Clar//Agenda//RO', *fus, 'BEGIN:VEVENT', f'UID:{e["id"]}@valceaclar.ro',
                        f'DTSTAMP:{e["verificat"].replace("-", "")}T000000Z', *cand, f'SUMMARY:{curat(e["titlu"])}', f'LOCATION:{curat(unde)}',
                        f'URL:{url}', 'END:VEVENT', 'END:VCALENDAR', ''])


def pagina_eveniment(e, evenimente, locuri, u, url):
    loc = next((l for l in locuri if l['id'] == e.get('loc')), None)
    nume, adresa = (loc or {}).get('nume') or e.get('loc_nume') or '', (loc or e).get('adresa') or ''
    cand = f'{ziua_lunga(e["start"])} {e["start"][:4]}'
    if (e.get('sfarsit') or '')[:10] > e['start'][:10]:
        cand = f'{ziua_lunga(e["start"])} – {ziua_lunga(e["sfarsit"])} {e["sfarsit"][:4]}'
    cand += f', ora {ora(e)}' if ora(e) else '. Ora nu e publicată.'
    if e.get('acces'):
        cand += f' (acces de la {e["acces"]})'
    randuri = [('Când', h(cand[0].upper() + cand[1:])),
               ('Unde', (f'<a href="{u(RUTA_LOC + loc["id"] + "/")}">{h(nume)}</a>' if loc else h(nume)) + (f', {h(adresa)}' if adresa else ''))]
    if e.get('interpreti'):
        randuri.append(('Pe scenă', '<br>'.join(h(i) for i in e['interpreti'])))
    if e.get('program'):
        randuri.append(('Se cântă', '<br>'.join(h(p.replace(' – p. a.', '').replace('– p. a.', '')) for p in e['program'])))
    for camp, eticheta in (('durata', 'Durată'), ('varsta', 'Vârstă'), ('organizator', 'Organizator')):
        if e.get(camp):
            randuri.append((eticheta, h(e[camp][0].upper() + e[camp][1:])))
    if e.get('intrare') or not preturi(e):
        randuri.append(('Preț', h(pret_scurt(e))))
    if e.get('gratuit_dizabilitati'):
        randuri.append(('Gratuit', 'Persoanele cu dizabilități, în limita biletelor puse la dispoziție.'))
    bilete = [b for b in e.get('bilete') or [] if not b.get('epuizat')]
    actiuni = ''.join(f'<a class="ghid-suna" href="{h(b["url"])}" rel="nofollow noopener">Bilete pe {h(b["vanzator"])}</a>' for b in bilete)
    vecine = [x for x in evenimente if x.get('id') != e['id'] and (x.get('loc') and x.get('loc') == e.get('loc') or x.get('fel') == e.get('fel'))]
    vecine.sort(key=lambda x: abs((date.fromisoformat(x['start'][:10]) - date.fromisoformat(e['start'][:10])).days))
    vecine = sorted(vecine[:4], key=lambda x: x['start'])
    return (
        f'<div class="ghid ghid-local" data-cultura="eveniment"><a class="back top-back" href="{u(RUTA)}">← Toată agenda</a>'
        f'<p class="ghid-tip" data-start="{e["start"]}"><b class="event-cand" hidden></b>{h(FELURI[e.get("fel", "altele")])}</p><h1>{h(e["titlu"])}</h1>'
        f'<p class="event-trecut" data-dupa="{pana(e)}" hidden>Evenimentul a trecut. <a href="{u(RUTA)}">Vezi ce urmează</a>.</p>'
        + (f'<p class="event-descriere">{h(e["descriere"])}</p>' if e.get('descriere') else '')
        + (f'<p class="sala-pret"><b>{h(pret_scurt(e))}</b></p>' if preturi(e) else '')
        + f'<div class="ghid-actiuni"><span data-pana="{pana(e)}">{actiuni}</span><a href="calendar.ics" download>Pune în calendar</a>'
        f'<a href="{h(harta(nume, adresa, "Râmnicu Vâlcea"))}" rel="noopener">Hartă</a>'
        f'<a href="https://wa.me/?text={quote(e["titlu"] + ", " + ziua_lunga(e["start"]) + ". " + url)}" rel="nofollow noopener">Trimite pe WhatsApp</a></div>'
        '<dl class="ghid-fisa">' + ''.join(f'<div><dt>{t}</dt><dd>{v}</dd></div>' for t, v in randuri) + '</dl>' + bloc_bilete(e)
        + (f'<p><a href="{u("/stiri/" + e["stire"] + "/")}">Citește știrea</a></p>' if e.get('stire') else '')
        + ('<section class="ghid-vecini"><h2>Mai poți vedea</h2><ul>' + ''.join(
            f'<li data-pana="{pana(x)}"><a href="{legatura(x, u)}">{h(x["titlu"])}</a><span>{ziua_lunga(x["start"])}{", " + ora(x) if ora(x) else ""}, {h(nume_loc(x, locuri))}, {h(pret_scurt(x)[0].lower() + pret_scurt(x)[1:])}</span></li>'
            for x in vecine) + '</ul></section>' if vecine else '')
        + f'<p><a href="{u("/unde-iesim/restaurante/")}">Unde mănânci înainte sau după</a></p>'
        f'<p class="ghid-mic">Sursa: <a href="{h(e["sursa"]["url"])}" rel="nofollow noopener">{h(e["sursa"]["nume"])}</a>, verificată la {zi(e["verificat"])}. '
        f'Ai găsit o greșeală? <a href="mailto:{CORECTURI}?subject={quote("Corectură în agendă: " + e["titlu"])}&amp;body={quote(url)}">Trimite corectura</a>{sau_pe_whatsapp(e["titlu"] + " " + url + chr(10) + "Corectură: ", "scrie-ne pe WhatsApp")}.</p>'
        + date_structurate(e, loc, url) + script(u) + '</div>')


def pagina_loc(loc, evenimente, locuri, u, url):
    # o trupă fără sală proprie își arată spectacolele după organizator
    ale_ei = [e for e in evenimente if (e.get('organizator') == loc['nume'] if loc.get('joaca_la') else e.get('loc') == loc['id'])]
    randuri = [('Adresă', f'{h(loc["adresa"])}, {h(loc["localitate"])}')]
    if loc.get('casa'):
        randuri.append(('Casa de bilete', h(loc['casa'][0].upper() + loc['casa'][1:])))
    if loc.get('telefoane'):
        randuri.append(('Telefon', '<br>'.join(f'<a href="tel:+4{t["numar"]}">{telefon_citibil(t["numar"])}</a> {h(t["pentru"])}' for t in loc['telefoane'])))
    if loc.get('site'):
        randuri.append(('Site', f'<a href="{h(loc["site"])}" rel="nofollow noopener">{h(loc["site"].split("//")[1].split("/")[0].removeprefix("www."))}</a>'))
    telefon = (loc.get('telefoane') or [None])[0]
    pretul = ''
    if loc.get('preturi') or loc.get('nota_pret'):
        pretul = ('<section class="sala-bloc"><h2>Prețuri</h2>' + (tabel(loc['preturi']) if loc.get('preturi') else '')
                  + (f'<p>{h(loc["nota_pret"])}</p>' if loc.get('nota_pret') else '') + '</section>')
    if loc['id'] == 'cinema-city':
        continut = f'<p><a class="buton" href="{u(RUTA_CINEMA)}">Vezi filmele și orele</a></p>'
    else:
        continut = ('<section class="event-agenda"><div class="event-agenda-title"><h2>Ce urmează aici</h2></div>'
                    + (''.join(card(e, u, locuri) for e in ale_ei) or '<p>Nu e nimic anunțat acum. Verificăm în fiecare zi.</p>') + '</section>')
    return (
        f'<div class="ghid ghid-local" data-cultura="loc"><a class="back top-back" href="{u(RUTA)}">← Toată agenda</a>'
        f'<p class="ghid-tip">{h(loc["fel"])}</p><h1>{h(loc["nume"])}</h1><p class="event-descriere">{h(loc["ce"])}</p>'
        '<div class="ghid-actiuni">' + (f'<a class="ghid-suna" href="tel:+4{telefon["numar"]}">Sună {telefon_citibil(telefon["numar"])}</a>' if telefon else '')
        + f'<a href="{h(harta(loc["nume"], loc["adresa"].split(",")[0], loc["localitate"]))}" rel="noopener">Hartă</a></div>'
        + continut + '<dl class="ghid-fisa">' + ''.join(f'<div><dt>{t}</dt><dd>{v}</dd></div>' for t, v in randuri) + '</dl>' + pretul
        + f'<p class="ghid-mic">Sursa: <a href="{h(loc["sursa"]["url"])}" rel="nofollow noopener">{h(loc["sursa"]["nume"])}</a>, verificată la {zi(loc["verificat"])}.</p>'
        + json_ld({'@context': 'https://schema.org', '@type': 'MovieTheater' if loc['id'].startswith('cinema') else 'PerformingArtsTheater' if 'club' not in loc['fel'].lower() else 'BarOrPub',
                   'name': loc['nume'], 'url': url, 'address': {'@type': 'PostalAddress', 'streetAddress': loc['adresa'].split(',')[0], 'addressLocality': loc['localitate'],
                                                                'addressRegion': 'Vâlcea', 'addressCountry': 'RO'},
                   **({'telephone': '+4' + telefon['numar']} if telefon else {})})
        + script(u) + '</div>')
