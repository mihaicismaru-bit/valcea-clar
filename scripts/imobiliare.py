#!/usr/bin/env python3
"""Pagina „Imobiliare”: câte proprietăți se vând în Vâlcea și ce prețuri se cer.

Datele vin din content/imobiliare.json. Pagina arată numai cifre agregate, cu sursa lor; nu preia
anunțuri individuale. Regula de prospețime e cea din ghidul „Unde ieșim”: ce e prea vechi nu se arată.
"""
import html
from datetime import date

RUTA = '/imobiliare/'
SECTIUNE = 'IMOBILIARE'  # știrile care apar doar aici, nu și în fluxul principal
TERMEN_LUNAR = 75  # zile de la publicarea unei statistici lunare; după două luni ratate dispare
TERMEN_GHID = 120  # zile de la ultima verificare a pașilor pentru extrasul de carte funciară
CUVINTE = ('cadastru', 'imobiliar', 'autorizatii-construire', 'impozite-locale', 'carte-funciara')
LUNI = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()


def h(value):
    return html.escape(str(value), quote=True)


def luna(cod):
    an, numar = cod.split('-')
    return f'{LUNI[int(numar) - 1]} {an}'


def zi(data):
    d = date.fromisoformat(data)
    return f'{d.day} {LUNI[d.month - 1]} {d.year}'


def cifra(numar):
    return f'{numar:,}'.replace(',', '.')


def procent(nou, vechi):
    return round((nou - vechi) / vechi * 100, 1)


def cu_virgula(valoare):
    return f'{abs(valoare):.1f}'.replace('.', ',').removesuffix(',0')


def sens(valoare):
    if valoare == 0:
        return 'la fel ca'
    return f'cu {cu_virgula(valoare)}% mai {"multe" if valoare > 0 else "puține"} decât'


def proaspat(data, termen, azi):
    return 0 <= (azi - date.fromisoformat(data)).days <= termen


def curat(date_, azi):
    """Doar seturile de cifre încă valabile."""
    termene = {'tranzactii': ('publicat', TERMEN_LUNAR), 'preturi_cerute': ('publicat', TERMEN_LUNAR),
               'extras': ('verificat', TERMEN_GHID)}
    return {cheie: date_[cheie] for cheie, (camp, termen) in termene.items()
            if date_.get(cheie) and proaspat(date_[cheie][camp], termen, azi)}


def sursa(bloc, eticheta, data):
    s = bloc['sursa']
    return f'<p class="imob-sursa">Sursa: <a href="{h(s["url"])}" rel="noopener">{h(s["nume"])}</a>. {eticheta} {zi(data)}.</p>'


def bloc_tranzactii(t):
    an = int(t['luna'][:4]) - 1
    luna_nume = LUNI[int(t['luna'][5:]) - 1]
    fata_luna = procent(t['unitati_individuale'], t['unitati_luna_trecuta'])
    fata_an = procent(t['unitati_individuale'], t['unitati_an_trecut'])
    return (
        f'<section class="imob-bloc"><h2>Câte proprietăți s-au vândut în {luna(t["luna"])}</h2>'
        '<div class="imob-cifre">'
        f'<div><strong>{cifra(t["total"])}</strong><span>vânzări în tot județul, {sens(t["total_fata_de_an_procente"])} în {luna_nume} {an}</span></div>'
        f'<div><strong>{cifra(t["unitati_individuale"])}</strong><span>unități din clădiri împărțite, mai ales apartamente, '
        f'{sens(fata_luna)} în luna precedentă și {sens(fata_an)} în {luna_nume} {an}</span></div>'
        f'<div><strong>{cifra(t["terenuri_si_altele"])}</strong><span>restul: terenuri și alte proprietăți</span></div>'
        '</div>' + sursa(t, 'Publicat la', t['publicat']) + '</section>'
    )


def grafic(serie):
    """Bare de la zero, ca diferențele mici să nu pară mari."""
    maxim = max(valoare for _, valoare in serie)
    return '<div class="imob-grafic" role="table" aria-label="Prețul median cerut, pe luni">' + ''.join(
        f'<div role="row"><span role="rowheader">{h(luna(cod))}</span>'
        f'<i aria-hidden="true"><b style="width:{valoare / maxim * 100:.1f}%"></b></i>'
        f'<span role="cell">{cifra(valoare)} €</span></div>' for cod, valoare in serie) + '</div>'


def bloc_preturi(p):
    judet, oras = p['judet'], p['oras']
    return (
        '<section class="imob-bloc"><h2>Ce prețuri se cer pe apartamente</h2>'
        '<p>Sunt prețurile din anunțuri, nu cele din contracte.</p>'
        '<div class="imob-cifre">'
        f'<div><strong>{cifra(oras["mediana"])} €/m²</strong><span>prețul median cerut în {h(oras["nume"])}, {h(oras["perioada"])}, din {cifra(oras["anunturi"])} de anunțuri</span></div>'
        f'<div><strong>{cifra(judet["mediana"])} €/m²</strong><span>prețul median cerut în județ, în {luna(p["luna"])}. Jumătate dintre anunțuri sunt între {cifra(judet["p25"])} și {cifra(judet["p75"])} €/m²</span></div>'
        f'<div><strong>circa {cifra(p["chirie_luna"])} €</strong><span>chiria lunară mediană cerută în județ ({str(p["chirie_mp"]).replace(".", ",")} €/m²)</span></div>'
        '</div>'
        f'<h3>Prețul median cerut în județ, pe luni (€/m²)</h3>{grafic(p["serie"])}'
        f'<p>În toată țara, prețul median cerut era de {cifra(p["romania"])} €/m² în {luna(p["luna"])}.</p>'
        + sursa(p, 'Actualizat la', p['publicat']) + '</section>'
    )


def bloc_extras(e):
    return (
        '<section class="imob-bloc"><h2>Cum obții extrasul de carte funciară</h2>'
        '<p>Extrasul arată cine e proprietarul și dacă pe imobil există o ipotecă sau alte sarcini.</p>'
        '<ul>'
        f'<li><b>Pentru proprietatea ta:</b> gratuit, online, pe <a href="{h(e["platforma"])}" rel="noopener">MyEterra</a>, dacă figurezi ca proprietar în cartea funciară.</li>'
        f'<li><b>Pentru o proprietate pe care vrei s-o cumperi:</b> {e["cost_altii_lei"]} de lei, sau {e["cost_urgenta_lei"]} de lei în regim de urgență.</li>'
        '<li>Conturile vechi trebuie să schimbe parola și să activeze autentificarea în doi pași.</li>'
        '</ul>' + sursa(e, 'Verificat la', e['verificat']) + '</section>'
    )


def articole_legate(articole, limita=12):
    return [a for a in articole if a.get('imobiliare') or a.get('section') == SECTIUNE or any(cuvant in a['id'] for cuvant in CUVINTE)][:limita]


def pagina(date_, articole, u, azi):
    valabile = curat(date_, azi)
    blocuri = ''
    if 'tranzactii' in valabile:
        blocuri += bloc_tranzactii(valabile['tranzactii'])
    if 'preturi_cerute' in valabile:
        blocuri += bloc_preturi(valabile['preturi_cerute'])
    if not blocuri:
        blocuri = '<p class="imob-gol">Cifrele din ultimele luni nu sunt disponibile acum. Nu arătăm date vechi.</p>'
    if 'extras' in valabile:
        blocuri += bloc_extras(valabile['extras'])
    legate = articole_legate(articole)
    stiri = ('<section class="imob-bloc"><h2>Știri despre case, terenuri și impozite</h2><ul class="imob-stiri">' + ''.join(
        f'<li><a href="{u("/stiri/" + a["id"] + "/")}">{h(a["headline"])}</a></li>' for a in legate) + '</ul></section>') if legate else ''
    return (
        '<div class="utility-page imob"><div class="event-hero"><h1>IMOBILIARE</h1>'
        '<p>Câte proprietăți se vând în Vâlcea și ce prețuri se cer, cu sursa fiecărei cifre.</p></div>'
        + blocuri + stiri +
        '<aside class="imob-bloc"><h2>Ce nu găsești aici</h2><p>Nu publicăm anunțuri și nu recomandăm proprietăți sau agenții. '
        'Cifrele descriu piața în general și nu înlocuiesc o evaluare. Ai văzut o greșeală? Scrie-ne la '
        '<a href="mailto:redactie@valceaclar.ro?subject=Imobiliare">redactie@valceaclar.ro</a>.</p></aside></div>'
    )
