"""Autorizațiile de construire din registrul public al Primăriei Râmnicu Vâlcea.

Registrul e o listă, nu o pagină cu știri: colectorul vedea în el doar planșele PDF. De aici ies
două feluri de elemente pentru coadă, cu textul oficial inclus:
- lista lunii trecute, o dată pe lună, în primele zile ale lunii;
- o lucrare mare, imediat ce apare: de la PRAG_MARE lei în sus.

Coada stă pe o ramură publică, deci numele persoanelor fizice se scot aici, înainte de a ajunge în ea.
Firmele și instituțiile rămân. Nu folosește AI.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from datetime import date, datetime, timedelta
from html import unescape

LUNI = 'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split()
ZILE_LISTA = 10       # lista lunii trecute se face în primele 10 zile ale lunii
MINIM_LISTA = 5       # sub atâtea autorizații nu e o știre
ZILE_MARE = 14        # o lucrare mare mai veche de atât nu mai e o noutate
PRAG_MARE = 5_000_000  # lei, valoarea din autorizație
MAX_FISE = 60         # câte fișe se deschid cel mult pentru o listă

UTILITATI = re.compile(r'(?i)^\W*(bran[sșş]ament|racord|alimentare cu|[iî]nt[aă]rire re[tțţ]ea|extindere (re[tțţ]e|conduct)|'
                       r'eliberare amplasament|reabilitare re[tțţ]ea|amplasare sta[tțţ]i)')
AVARIE = re.compile(r'(?i)remediere avarie')
RECLAMA = re.compile(r'(?i)^\W*(amplasare (firm|reclam|mijloac|caset)|montare panou)')
LEGALITATE = re.compile(r'(?i)intrar\w* [iî]n legalitate')
POATE_FI_MARE = re.compile(r'(?i)locuin[tțţ]e colective|ansamblu|hotel|\bhal[aă]\b|spital|ambulator|[sșş]coal|gr[aă]dini[tțţ]|'
                           r'comercial|magazin|re[tțţ]ele|\bpod\b|\bparc|stadion|\bsal[aă]\b|centru|sediu')
FIRMA = re.compile(r'(?i)\b(s\.?\s?r\.?\s?l\.?|s\.?\s?a\.?|s\.?\s?c\.?|p\.?f\.?a\.?|soci?etate\w*|municipiul|jude[tțţ]ul|consiliul|tribunalul|'
                   r'prim[aă]ria|asocia[tțţ]ia|funda[tțţ]ia|parohia|episcopia|regia|ministerul|spitalul|universitatea|[sșş]coala|liceul|distrigaz)(?=\W|$)')
REPREZENTANT = re.compile(r'(?i)[\s,]+(prin|reprezentat\w*)\b.*$')
DUPA_IMOBIL = re.compile(r'(?i)(pentru (im[oi]bil(ul)?|utilizatorul(ui)?)|racordarea utilizatorului)\s.*$')
DUPA_GHILIMELE = re.compile(r'(?<=[”"“])\s*[-–]\s*(?P<cine>[^”"“]+)$')


class FisaNecitita(RuntimeError):
    """Fișa unei lucrări mari nu s-a putut citi acum. Se încearcă la rularea următoare."""


def _curat(text: str) -> str:
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', unescape(text or ''))).split())


def _suma(valoare: float) -> str:
    return f'{valoare:,.0f}'.replace(',', '.') + ' lei'


def e_firma(nume: str) -> bool:
    return bool(FIRMA.search(nume or ''))


def fara_persoane(lucrare: str) -> str:
    """Descrierea lucrării fără numele proprietarului, dacă acesta nu e o firmă."""
    m = DUPA_IMOBIL.search(lucrare)
    if m and not e_firma(m[0]):
        return f'{lucrare[:m.start()]}pentru un imobil'
    m = DUPA_GHILIMELE.search(lucrare)
    if m and not e_firma(m['cine']):
        return lucrare[:m.start()].strip()
    return lucrare


def randuri(raspuns: str, sursa: dict) -> list[dict]:
    """Autorizațiile din lista registrului (?ReadViewEntries&OutputFormat=JSON)."""
    baza = sursa['url'].split('?')[0]
    rezultat = []
    for intrare in json.loads(raspuns, strict=False).get('viewentry', []):
        celule: dict[str, str] = {}
        for c in intrare.get('entrydata', []):
            celule.setdefault(c.get('@name'), (c.get('text') or c.get('datetime') or c.get('number') or {}).get('0', ''))
        try:
            zi = datetime.strptime(celule.get('DataC', '')[:8], '%Y%m%d').date()
            numar = int(celule.get('$24', ''))
        except ValueError:
            continue
        rezultat.append({
            'numar': numar, 'zi': zi, 'lucrare': _curat(celule.get('$29', '')),
            'adresa': re.sub(r'( (Bl|Sc|Et|Ap)\. -)+', '', _curat(celule.get('$23', ''))).strip(' -'),
            'durata': _curat(celule.get('$31', '')).lower(),
            'fisa': f'{baza}/{intrare["@unid"]}?OpenDocument',
        })
    if not rezultat:
        raise RuntimeError('registrul autorizațiilor nu are niciun rând recunoscut')
    return rezultat


def fel(rand: dict) -> str:
    text = rand['lucrare']
    return ('avarii' if AVARIE.search(text) else 'utilități' if UTILITATI.search(text)
            else 'reclame' if RECLAMA.search(text) else 'construcții')


def citeste_fisa(html: str) -> dict:
    """Solicitantul (numai dacă e firmă sau instituție) și valoarea lucrărilor, din pagina autorizației."""
    text = _curat(re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', html))
    cine = re.search(r'cererii adresate de\s*:\s*(.*?)\s+cu (?:sediul|domiciliul)\b', text)
    cat = re.search(r'lucr[aă]ri [iî]n valoare de\s*([\d.,]+)', text)
    nume = REPREZENTANT.sub('', cine[1]) if cine else ''
    try:  # „7513270”, „6895822,1”
        valoare = float(cat[1].strip('.,').replace('.', '').replace(',', '.')) if cat else 0.0
    except ValueError:
        valoare = 0.0
    return {'solicitant': nume if e_firma(nume) else 'persoană fizică' if nume else '', 'valoare': valoare}


def _linie(rand: dict) -> str:
    parti = [f'AC {rand["numar"]} din {rand["zi"]:%d.%m.%Y}', rand['adresa'], fara_persoane(rand['lucrare'])]
    if rand.get('solicitant'):
        parti.append(f'solicitant: {rand["solicitant"]}')
    if rand.get('valoare'):
        parti.append(f'valoarea lucrărilor: {_suma(rand["valoare"])}')
    if rand['durata']:
        parti.append(f'durata de execuție: {rand["durata"]}')
    return ' | '.join(parti + [f'fișa: {rand["fisa"]}'])


def text_lista(lista: list[dict], inceput: date, sfarsit: date) -> str:
    feluri = Counter(fel(r) for r in lista)
    return '\n'.join([
        'REGISTRUL OFICIAL al autorizațiilor de construire, Primăria Municipiului Râmnicu Vâlcea.',
        f'Perioada: {inceput:%d.%m.%Y} – {sfarsit:%d.%m.%Y}. Total: {len(lista)} autorizații, dintre care '
        + ', '.join(f'{n} {f}' for f, n in feluri.most_common()) + '. '
        f'Intrări în legalitate: {sum(bool(LEGALITATE.search(r["lucrare"])) for r in lista)}.',
        'Autorizația nu arată că lucrarea a început. Valoarea e cea scrisă în autorizație.',
        'Persoanele fizice nu se numesc. La branșamente, solicitantul e firma care face lucrarea, nu proprietarul.',
        'Articolul începe cu lucrările care schimbă ceva pentru oameni: rețele publice, blocuri, hale, spații comerciale. '
        'Branșamentele, reclamele și avariile se dau doar ca număr.', '',
        *(_linie(r) for r in lista if fel(r) == 'construcții' or r.get('valoare', 0) >= 100_000)])


def elemente(raspuns: str, sursa: dict, acum: datetime) -> list[dict]:
    """Lista lunii trecute și lucrările care pot fi mari. Fișele se citesc abia dacă elementul e nou (completeaza)."""
    toate = randuri(raspuns, sursa)
    azi = acum.date()
    de_la = date.fromisoformat(sursa['de_la']) if sursa.get('de_la') else date.min
    pagina = sursa['pagina_publica'].replace('{an}', str(toate[0]['zi'].year))
    rezultat = []
    sfarsit = azi.replace(day=1) - timedelta(days=1)
    inceput = max(sfarsit.replace(day=1), de_la)
    luna = [r for r in toate if inceput <= r['zi'] <= sfarsit]
    if azi.day <= ZILE_LISTA and len(luna) >= MINIM_LISTA:
        rezultat.append({
            'url': f'{pagina}#lista-{sfarsit:%Y-%m}', 'periodic': True, 'randuri': luna, 'perioada': (inceput, sfarsit),
            'text': f'Râmnicu Vâlcea: {len(luna)} autorizații de construire în {LUNI[sfarsit.month - 1]} {sfarsit.year}'})
    for r in toate:
        if (max(de_la, azi - timedelta(days=ZILE_MARE)) <= r['zi'] <= azi and POATE_FI_MARE.search(r['lucrare'])
                and not re.match(r'(?i)\W*(bran|racord|alimentare)', r['lucrare']) and fel(r) not in ('avarii', 'reclame')):
            rezultat.append({
                'url': f'{pagina}#ac-{r["numar"]}-{r["zi"].year}', 'periodic': True, 'randuri': [r],
                'text': f'Autorizație de construire, {r["adresa"]}: {fara_persoane(r["lucrare"])}'[:300]})
    return rezultat


def completeaza(link: dict, descarca) -> dict | None:
    """Adaugă din fișe solicitantul și valoarea. None dacă lucrarea nu e, de fapt, una mare.

    FisaNecitita dacă lucrarea nu se poate judeca acum: nu o trecem la „văzute”."""
    lista = link['randuri']
    # la branșamente fișa nu spune nimic în plus, deci nu încărcăm serverul Primăriei degeaba
    de_citit = [r for r in lista if fel(r) == 'construcții' or POATE_FI_MARE.search(r['lucrare'])][:MAX_FISE]
    for r in de_citit:
        try:
            r.update(citeste_fisa(descarca(r['fisa'])))
        except Exception as err:  # o fișă lipsă nu oprește lista
            if 'perioada' not in link:
                raise FisaNecitita(str(err)) from err
            print(f'autorizația {r["numar"]}: fișa nu s-a citit ({type(err).__name__})')
    if 'perioada' in link:
        text = text_lista(lista, *link['perioada'])
    else:
        if lista[0].get('valoare', 0) < PRAG_MARE:
            return None
        text = ('AUTORIZAȚIE DE CONSTRUIRE din registrul oficial al Primăriei Municipiului Râmnicu Vâlcea.\n'
                'Autorizația nu arată că lucrarea a început. Valoarea e cea scrisă în autorizație.\n' + _linie(lista[0]))
    return {'url': link['url'], 'text': link['text'], 'text_sursa': text, 'periodic': True}
