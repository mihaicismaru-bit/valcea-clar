#!/usr/bin/env python3
"""Ghidul sălilor de fitness din „Unde ieșim”: lista cu filtre, comparația de prețuri și fișa fiecărei săli.

Datele vin din content/sali.json. Fiecare informație (telefon, program, preț, dotări) are sursa ei și ziua
în care a fost regăsită acolo; `curat` scoate ce a depășit termenul din scripts/prospetime.py.
„Deschis acum” îl calculează browserul (content/sali.js), ca pagina să nu rămână greșită între două construiri.
"""
import json
from urllib.parse import quote

from ghid_restaurante import (
    CORECTURI, OSM, adresa, corectura, distanta, ferestre, h, harta, json_ld, pastile, program_citibil,
    telefon_citibil, zi)
from prospetime import proaspat
from scrie_ne import sau_pe_whatsapp

RUTA = '/unde-iesim/fitness/'
RUTA_PRETURI = RUTA + 'preturi/'
TIPURI = {
    'sala': 'Sală de forță și cardio', 'clase': 'Clase de grup', 'pilates': 'Pilates și yoga',
    'lupte': 'Box, kickboxing, MMA', 'femei': 'Doar pentru femei', 'recuperare': 'Kinetoterapie',
}
FAPTE = ('program', 'preturi', 'dotari', 'clase', 'sarbatori')


def numar_sali(n):
    return '1 sală' if n == 1 else f'{n} {"" if 1 <= n % 100 <= 19 else "de "}săli'


def lei(suma):
    return f'{suma:,}'.replace(',', '.') + (' de lei' if suma % 100 == 0 or suma % 100 > 19 else ' lei')


def curat(sala, azi):
    """Sala fără informațiile care nu mai sunt verificate la zi și fără zilele de sărbătoare trecute."""
    rezultat = {**sala, 'telefoane': [t for t in sala.get('telefoane') or [] if proaspat(t['verificat'], azi)]}
    for cheie in FAPTE:
        if cheie in sala and not proaspat(sala[cheie]['verificat'], azi):
            del rezultat[cheie]
    if 'sarbatori' in rezultat:
        zile = {z: ore for z, ore in sala['sarbatori']['zile'].items() if z >= azi.isoformat()}
        if zile:
            rezultat['sarbatori'] = {**sala['sarbatori'], 'zile': zile}
        else:
            del rezultat['sarbatori']
    if 'preturi' in rezultat and rezultat['preturi'].get('nota_pana', '9') < azi.isoformat():
        rezultat['preturi'] = {k: v for k, v in rezultat['preturi'].items() if k != 'nota'}
    return rezultat


def ordonate(sali):
    """Întâi cele cu datele complete, sălile de forță înaintea studiourilor, apoi alfabetic. Locul nu se cumpără."""
    return sorted(sali, key=lambda s: (
        -sum(bool(s.get(c)) for c in ('telefoane', 'program', 'preturi')), 'sala' not in s['tipuri'], s['nume'].lower()))


def ore(text):
    return 'închis' if text == 'off' else text.replace('-', '–')


def ziua_scurta(data):
    return ' '.join(zi(data).split()[:2])


def tipuri(sala):
    return ' · '.join(TIPURI[t] for t in sala['tipuri'])


def pret_scurt(sala):
    preturi = sala.get('preturi') or {}
    parti = []
    if preturi.get('luna'):
        parti.append(f'<b>{lei(preturi["luna"])}</b> pe lună')
    if preturi.get('sedinta'):
        parti.append(f'{"ședința " if parti else ""}{"" if parti else "<b>"}{lei(preturi["sedinta"])}{"" if parti else "</b> ședința"}')
    return ', '.join(parti)


def date_program(sala):
    """Programul pentru content/sali.js; fără program publicat, starea nu apare."""
    program = (sala.get('program') or {}).get('ore')
    if not program:
        return ''
    zile = (sala.get('sarbatori') or {}).get('zile') or {}
    return f' data-program="{h(program)}" data-sarbatori="{h(json.dumps(zile))}"'


def card(sala, u):
    telefoane = sala.get('telefoane') or []
    pozitie = f' data-lat="{sala["lat"]}" data-lon="{sala["lon"]}"' if 'lat' in sala else ''
    pret = pret_scurt(sala)
    dotari = (sala.get('dotari') or {}).get('lista') or []
    clase = (sala.get('clase') or {}).get('lista') or []
    suna = (f'<a class="ghid-suna" href="tel:+4{telefoane[0]["numar"]}" aria-label="Sună la {h(sala["nume"])}, '
            f'{telefon_citibil(telefoane[0]["numar"])}">Sună<span> {telefon_citibil(telefoane[0]["numar"])}</span></a>'
            if telefoane else '')
    return (
        f'<article class="ghid-card sala-card" data-id="{h(sala["id"])}" data-localitate="{h(sala["localitate"])}" '
        f'data-tipuri="{h(" ".join(sala["tipuri"]))}" data-nume="{h(sala["nume"])}" '
        f'data-pret="{(sala.get("preturi") or {}).get("luna", "")}"{pozitie}{date_program(sala)}>'
        f'<div><h2><a href="{u(RUTA + sala["id"] + "/")}">{h(sala["nume"])}</a></h2>'
        f'<p class="ghid-tip">{h(tipuri(sala))}</p>'
        f'<p class="ghid-adresa">{h(adresa(sala))}</p>'
        + (f'<p class="sala-pret">{pret}</p>' if pret else '')
        + '<p class="sala-stare" hidden></p>'
        + (f'<p class="ghid-ascuns">{h(", ".join(dotari + clase))}</p>' if dotari or clase else '')
        + f'</div>{suna}</article>')


def tabel_sarbatori(sali, u):
    """Programul de sărbători al tuturor sălilor care l-au publicat; zilele trecute au fost scoase de `curat`."""
    cu_program = [s for s in sali if s.get('sarbatori')]
    # o zi anunțată de o singură sală (de exemplu o duminică) e un program obișnuit la celelalte: rămâne pe pagina ei
    zile = sorted(z for z in {z for s in cu_program for z in s['sarbatori']['zile']}
                  if sum(z in s['sarbatori']['zile'] for s in cu_program) * 2 > len(cu_program))
    if not zile:
        return ''
    randuri = ''.join(
        f'<tr><th scope="row"><a href="{u(RUTA + s["id"] + "/")}">{h(s["nume"])}</a>'
        + (f'<small>{h(s["sarbatori"]["nota"])}</small>' if s['sarbatori'].get('nota') else '') + '</th>'
        + ''.join(f'<td>{h(ore(s["sarbatori"]["zile"][z])) if z in s["sarbatori"]["zile"] else "nepublicat"}</td>' for z in zile)
        + '</tr>' for s in cu_program)
    return (
        f'<details class="sala-sarbatori" data-pana="{zile[-1]}"><summary>Programul de sărbători la {numar_sali(len(cu_program))}</summary>'
        '<div class="sala-tabel"><table><thead><tr><td></td>'
        + ''.join(f'<th scope="col">{ziua_scurta(z)}</th>' for z in zile)
        + f'</tr></thead><tbody>{randuri}</tbody></table></div>'
        '<p class="ghid-mic">Program anunțat de săli pe site sau pe Instagram. Celelalte nu l-au publicat, așa că sună înainte.</p></details>')


def pagina_lista(sali, u, file_locale, baza='https://valceaclar.ro'):
    sali = ordonate(sali)
    localitati = {}
    for sala in sali:
        localitati[sala['localitate']] = localitati.get(sala['localitate'], 0) + 1
    principale = [loc for loc, n in sorted(localitati.items(), key=lambda p: -p[1]) if n >= 2]
    folosite = {t for sala in sali for t in sala['tipuri']}
    preturi = sorted(s['preturi']['luna'] for s in sali if (s.get('preturi') or {}).get('luna'))
    comparatie = (
        f'<a class="sala-comparatie" href="{u(RUTA_PRETURI)}"><strong>O lună de sală: între {preturi[0]} și {lei(preturi[-1])}</strong>'
        f'<span>Compară prețurile publicate de {numar_sali(len(preturi))}</span></a>' if len(preturi) > 1 else '')
    return (
        f'<div class="ghid" data-ghid="lista" data-api="" data-unu="sală" data-multe="săli" data-leaflet="{u("/assets/leaflet/")}">'
        '<div class="event-hero"><h1>SĂLI DE FITNESS</h1></div>'
        + file_locale + comparatie + tabel_sarbatori(sali, u) +
        '<form class="ghid-filtre" role="search" hidden>'
        '<label class="ghid-cauta"><span class="ghid-ascuns">Caută după nume, stradă, localitate sau dotări</span>'
        '<input type="search" name="q" placeholder="Caută: „saună” sau „zumba”" autocomplete="off"></label>'
        + pastile('loc', 'Localitate', [('', 'Tot județul')] + [(loc, loc) for loc in principale] + [('*', 'Alte localități')])
        + pastile('tip', 'Fel de sală', [('', 'Toate')] + [(t, text) for t, text in TIPURI.items() if t in folosite])
        + '</form>'
        f'<div class="ghid-antet"><p class="ghid-numar" role="status">{numar_sali(len(sali))}</p>'
        '<div class="ghid-unelte" hidden><button type="button" class="ghid-deschis" aria-pressed="false">Deschis acum</button>'
        '<button type="button" class="ghid-aproape" aria-pressed="false">Aproape de mine</button>'
        '<button type="button" class="ghid-comuta" aria-pressed="false">Hartă</button></div>'
        '<label class="ghid-ordine" hidden>Ordine <select name="ord"><option value="">Date complete</option>'
        '<option value="pret">Preț pe lună</option><option value="nume">Alfabetic</option></select></label></div>'
        '<p class="ghid-mesaj" role="status" hidden></p>'
        '<div class="ghid-harta" hidden></div>'
        '<div class="ghid-lista">' + ''.join(card(sala, u) for sala in sali) + '</div>'
        '<div class="ghid-gol" hidden><p>Nicio sală nu se potrivește.</p><button type="button" class="ghid-sterge">Șterge filtrele</button></div>'
        '<button type="button" class="ghid-inca" hidden></button>'
        '<aside class="ghid-despre"><h2>Lipsește o sală sau e ceva greșit?</h2>'
        f'<p>Scrie-ne la <a href="mailto:{CORECTURI}?subject={quote("Ghidul sălilor de fitness")}">{CORECTURI}</a>{sau_pe_whatsapp("Ghidul sălilor: ")}. '
        'Apariția în ghid e gratuită, iar locul în listă nu se cumpără: apar întâi sălile cu datele complete, apoi studiourile și restul, alfabetic.</p>'
        '<p>Prețurile și programul vin de la săli: de pe site sau de pe Instagram. Unde nu apar, sala nu le-a publicat. '
        'Le căutăm din nou la sursă în fiecare săptămână, iar ce nu mai regăsim în 45 de zile dispare. „Deschis acum” '
        'se calculează din programul publicat. '
        f'O parte din poziții provin din <a href="{OSM}" rel="noopener">OpenStreetMap</a> (licența ODbL).</p></aside>'
        + json_ld({'@context': 'https://schema.org', '@type': 'ItemList', 'numberOfItems': len(sali),
                   'itemListElement': [{'@type': 'ListItem', 'position': i, 'name': s['nume'],
                                        'url': f'{baza}{RUTA}{s["id"]}/'} for i, s in enumerate(sali, 1)]})
        + f'<script src="{u("/assets/sali.js")}" defer></script><script src="{u("/assets/restaurante.js")}" defer></script></div>')


def bare(randuri, u):
    """Prețuri de la mic la mare: (sala, lei, explicație)."""
    maxim = max(suma for _, suma, _ in randuri)
    return '<ol class="sala-bare">' + ''.join(
        f'<li><a href="{u(RUTA + s["id"] + "/")}">{h(s["nume"])}</a><b>{lei(suma)}</b>'
        f'<i style="--plin:{suma / maxim * 100:.0f}%"></i><small>{h(nota)}</small></li>'
        for s, suma, nota in randuri) + '</ol>'


def pagina_preturi(sali, u):
    def randuri(cheie, nota, suma=lambda s, valoare: valoare):
        gasite = [(s, suma(s, s['preturi'][cheie]), nota(s)) for s in sali if (s.get('preturi') or {}).get(cheie) and 'sala' in s['tipuri']]
        return sorted(gasite, key=lambda r: (r[1], r[0]['nume']))

    luna = randuri('luna', lambda s: s['localitate'])
    ani = randuri('an', lambda s: f'{lei(s["preturi"]["an"])} plătiți o dată', lambda s, valoare: round(valoare / 12))
    sedinte = randuri('sedinta', lambda s: (
        f'abonamentul iese mai ieftin de la {s["preturi"]["luna"] // s["preturi"]["sedinta"] + 1} ședințe pe lună'
        if s['preturi'].get('luna') else s['localitate']))
    elevi = randuri('elev', lambda s: s['preturi']['elev_cine'])
    fara = [s for s in sali if 'sala' in s['tipuri'] and not s.get('preturi')]
    legaturi = ', '.join(f'<a href="{u(RUTA + s["id"] + "/")}">{h(s["nume"])}</a>' for s in ordonate(fara))
    zile = [s['preturi']['verificat'] for s, _, _ in luna]
    note = [(s, s['preturi']['nota']) for s, _, _ in luna if s['preturi'].get('nota')]
    sectiuni = [
        ('O lună, acces nelimitat', 'Fără contract pe un an.', luna),
        ('Pe lună, dacă plătești anul întreg', 'Banii se dau de la început. Întreabă dacă îi primești înapoi când renunți.', ani),
        ('Elevi, studenți și tineri, o lună', '', elevi),
        ('O singură ședință', '', sedinte),
    ]
    return (
        '<div class="ghid sala-preturi">'
        f'<a class="back top-back" href="{u(RUTA)}">← Toate sălile</a>'
        '<h1>Cât costă sala de fitness în Vâlcea</h1>'
        f'<p class="ghid-mic">Prețuri publicate de săli, regăsite la sursă la {zi(min(zile))}. Sursa e pe pagina fiecărei săli.</p>'
        + ''.join(
            f'<section><h2>{titlu}</h2>' + (f'<p>{text}</p>' if text else '') + bare(lista, u) + '</section>'
            for titlu, text, lista in sectiuni if len(lista) > 1)
        + ('<section><h2>De știut înainte să semnezi</h2><ul>' + ''.join(
            f'<li><b>{h(s["nume"])}</b>: {h(nota[0].lower() + nota[1:])}</li>' for s, nota in note) + '</ul></section>' if note else '')
        + (f'<section><h2>Nu și-au publicat prețul</h2><p>{legaturi}. '
           f'Dacă ai o sală, scrie-ne prețul la <a href="mailto:{CORECTURI}?subject={quote("Prețuri sală de fitness")}">{CORECTURI}</a>, e gratuit.</p></section>' if fara else '')
        + '</div>')


def sursa(fapt, eticheta='sursa'):
    s = fapt['sursa']
    return (f'<small>{eticheta}: <a href="{h(s["url"])}" rel="nofollow noopener">{h(s["nume"])}</a>, '
            f'regăsit la {zi(fapt["verificat"])}</small>')


def bloc_preturi(sala):
    preturi = sala.get('preturi')
    if not preturi:
        return ''
    return (
        '<section class="sala-bloc"><h2>Prețuri</h2><div class="sala-tabel"><table><tbody>'
        + ''.join(f'<tr><th scope="row">{h(nume)}</th><td>{h(pret)}</td></tr>' for nume, pret in preturi['randuri'])
        + '</tbody></table></div>' + (f'<p>{h(preturi["nota"])}</p>' if preturi.get('nota') else '')
        + f'<p class="ghid-mic">{sursa(preturi)}</p></section>')


def bloc_apropiere(sala, sali, u):
    if 'lat' not in sala:
        return ''
    vecini = sorted(((distanta(sala, s), s) for s in sali if 'lat' in s and s['id'] != sala['id']), key=lambda p: p[0])
    vecini = [(km, s) for km, s in vecini if km <= 5][:4]
    if not vecini:
        return ''
    return ('<section class="ghid-vecini"><h2>Alte săli în apropiere</h2><ul>' + ''.join(
        f'<li><a href="{u(RUTA + s["id"] + "/")}">{h(s["nume"])}</a><span>{pret_scurt(s) or h(tipuri(s))}'
        f'{", la aproximativ " + (f"{km:.1f} km".replace(".", ",") if km >= 0.95 else f"{max(100, round(km * 1000, -2)):.0f} m")}</span></li>'
        for km, s in vecini) + '</ul></section>')


def date_structurate(sala, url):
    date_sala = {
        '@context': 'https://schema.org', '@type': 'ExerciseGym' if 'sala' in sala['tipuri'] else 'SportsActivityLocation',
        'name': sala['nume'], 'url': url,
        'address': {'@type': 'PostalAddress', 'addressLocality': sala['localitate'], 'addressRegion': 'Vâlcea', 'addressCountry': 'RO'},
    }
    if not sala.get('adresa_aproximativa'):
        date_sala['address']['streetAddress'] = sala['adresa']
    if 'lat' in sala and not sala.get('pozitie_aproximativa'):
        date_sala['geo'] = {'@type': 'GeoCoordinates', 'latitude': sala['lat'], 'longitude': sala['lon']}
    if sala.get('telefoane'):
        date_sala['telephone'] = '+4' + sala['telefoane'][0]['numar']
    program = (sala.get('program') or {}).get('ore')
    if program:
        date_sala['openingHours'] = [
            p if p[0] in 'MTWFS' else f'Mo-Su {p}' for p in program.split('; ') if not p.endswith('off')]
    if (sala.get('preturi') or {}).get('luna'):
        date_sala['priceRange'] = f'{sala["preturi"]["luna"]} lei pe lună'
    return json_ld(date_sala)


def provenienta(sala):
    s = sala.get('sursa')
    if not s:
        return ''
    nume = f'<a href="{h(s["url"])}" rel="nofollow noopener">{h(s["nume"])}</a>' if s.get('url') else h(s['nume'])
    return f'Adresa e din {nume}, citită la {zi(sala["verificat"])}, neconfirmată încă de sală. '


def pagina_sala(sala, u, url, sali=()):
    program = sala.get('program')
    sarbatori = sala.get('sarbatori')
    randuri = [('Adresă', f'{h(adresa(sala))} <a href="{h(harta(sala))}" rel="noopener">Vezi pe hartă</a>')]
    if program:
        linii = [f'{h(z)}: {h(o)}' for z, o in program_citibil(program.get('ore'))] if program.get('ore') else []
        if program.get('nota'):
            linii.append(h(program['nota']))
        randuri.append(('Program', '<br>'.join(linii) + ' ' + sursa(program)))
    else:
        randuri.append(('Program', 'Sala nu l-a publicat. Sună înainte.' if sala.get('telefoane') else 'Sala nu l-a publicat.'))
    if sarbatori:
        randuri.append(('De sărbători', '<br>'.join(
            f'<span data-ziua="{z}">{ziua_scurta(z)}: {h(ore(o))}'
            + (f', {h(sarbatori["nota"])}' if sarbatori.get('nota') else '') + '</span>' for z, o in sarbatori['zile'].items())
            + ' ' + sursa(sarbatori)))
    if not sala.get('preturi'):
        randuri.append(('Preț', 'Sala nu l-a publicat.'))
    for cheie, eticheta in (('clase', 'Clase'), ('dotari', 'Dotări')):
        fapt = sala.get(cheie)
        if fapt:
            text = ', '.join(fapt['lista'])
            randuri.append((eticheta, h(text[0].upper() + text[1:]) + '.' + (f' {h(fapt["nota"])}' if fapt.get('nota') else '') + ' ' + sursa(fapt)))
    if sala.get('telefoane'):
        randuri.append(('Telefon', '<br>'.join(
            f'<a href="tel:+4{t["numar"]}">{telefon_citibil(t["numar"])}</a> ' + sursa({'sursa': {'nume': t['sursa'], 'url': t['url']}, 'verificat': t['verificat']})
            for t in sala['telefoane'])))
    else:
        randuri.append(('Telefon', 'Nu avem un număr verificat recent.'))
    if sala.get('site'):
        randuri.append(('Site', f'<a href="{h(sala["site"])}" rel="nofollow noopener">{h(sala["site"].split("//")[1].split("/")[0].removeprefix("www."))}</a>'))
    actiuni = (f'<a class="ghid-suna" href="tel:+4{sala["telefoane"][0]["numar"]}">Sună {telefon_citibil(sala["telefoane"][0]["numar"])}</a>'
               if sala.get('telefoane') else '')
    if sala.get('rezervari'):
        actiuni += f'<a href="{h(sala["rezervari"])}" rel="nofollow noopener">Rezervă online</a>'
    pagini = ferestre(sala)
    if pagini:
        pagini = ('<section class="ghid-poze"><h2>Fotografii și noutăți de la sală</h2>' + pagini +
                  '<p class="ghid-mic">Se deschide pagina sălii, încărcată direct de la Meta, care primește atunci '
                  'date despre vizita ta. <a href="/confidentialitate/">Detalii</a></p>'
                  f'<script src="{u("/assets/meniuri.js")}" defer></script></section>')
    pret = pret_scurt(sala)
    return (
        f'<div class="ghid ghid-local"{date_program(sala)}>'
        f'<a class="back top-back" href="{u(RUTA)}">← Toate sălile</a>'
        f'<p class="ghid-tip">{h(tipuri(sala))}</p><h1>{h(sala["nume"])}</h1>'
        + (f'<p class="sala-pret">{pret}</p>' if pret else '') + '<p class="sala-stare" hidden></p>'
        f'<div class="ghid-actiuni">{actiuni}<a href="{h(harta(sala))}" rel="noopener">Hartă</a>'
        f'<a href="https://wa.me/?text={quote(sala["nume"] + " " + url)}" rel="nofollow noopener">Trimite pe WhatsApp</a></div>'
        '<dl class="ghid-fisa">' + ''.join(f'<div><dt>{t}</dt><dd>{v}</dd></div>' for t, v in randuri) + '</dl>'
        + bloc_preturi(sala)
        + (f'<p><a href="{u(RUTA_PRETURI)}">Compară cu prețurile altor săli</a></p>' if (sala.get('preturi') or {}).get('luna') else '')
        + pagini + bloc_apropiere(sala, sali, u) +
        f'<p class="ghid-mic">{provenienta(sala)}E sala ta sau ai găsit o greșeală? '
        f'<a href="{h(corectura(sala, url))}">Trimite corectura</a>{sau_pe_whatsapp(sala["nume"] + " " + url + chr(10) + "Corectură: ", "scrie-ne pe WhatsApp")}, e gratuit.</p>'
        + date_structurate(sala, url)
        + (f'<script src="{u("/assets/sali.js")}" defer></script>' if date_program(sala) else '') + '</div>')
