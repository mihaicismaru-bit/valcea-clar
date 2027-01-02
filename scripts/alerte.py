"""Alertele oficiale care stau direct în pagină, nu în spatele unui link: avertizări ANM și cutremure INFP.

colectare.py compară linkuri, deci pe acestea nu le vedea. Funcțiile de aici le transformă în
elemente pentru coadă, cu textul oficial inclus și cu ora la care expiră. Nu folosesc AI.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from html import unescape
from zoneinfo import ZoneInfo

RO = ZoneInfo('Europe/Bucharest')
CULORI = {'1': 'galben', '2': 'portocaliu', '3': 'roșu'}  # judet/@culoare în avertizările generale
VALCEA = re.compile(r'(?i)\bv[aâ]lcea\b')
MAGNITUDINE_VALCEA = 3.0
MAGNITUDINE_ROMANIA = 4.0
ORE_CUTREMUR = 12
LOC_ROMANIA = re.compile(r'(?i)^(zona seismica|moldova,|muntenia,|oltenia,|banat|transilvania|crisana|maramures|dobrogea|bucovina)')


def _curat(text: str) -> str:
    return ' '.join(re.sub(r'<[^>]+>', ' ', unescape(text or '')).split())


def _ora(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text).replace(tzinfo=RO)
    except ValueError:
        return None


def _alerta(sursa: dict, cheie: str, titlu: str, text: str, expira: datetime | None) -> dict:
    pagina = sursa.get('pagina_publica', sursa['url'])
    rezultat = {'url': f'{pagina}#{cheie}', 'text': titlu[:300], 'text_sursa': text}
    if expira:
        rezultat['expira'] = expira.isoformat()
    return rezultat


MUNTE = re.compile(r'(?i)\bmunte\b|\bmun[tțţ]i|\bmontan|\bcarpa[tțţ]i|\bcreste')
ALTI_MUNTI = re.compile(r'(?i)apuseni|oriental|occidental|banat|curbur')
SECTIUNE = re.compile(r'(?i)(?=\bCOD\s+(?:GALBEN|PORTOCALIU|RO[SȘŞ]U)\s+Fenomene vizate|(?<!GALBEN )(?<!PORTOCALIU )(?<!RO[SȘŞ]U )\bFenomene vizate)')


def mesaj_munte(mesaj: str) -> str:
    """Din mesajul ANM, doar ce privește munții noștri: secțiunile despre munte, fără propozițiile despre alți munți și fără note."""
    alese = []
    for sectiune in SECTIUNE.split(_curat(mesaj))[1:]:
        propozitii = re.split(r'(?<=[.!])\s+(?=[A-ZĂÂÎȘŞȚŢ])', sectiune)
        bune = []
        for p in propozitii:
            if re.match(r'(?i)not[aă]\s*:', p):
                break
            if MUNTE.search(p) and (re.search(r'(?i)meridional', p) or not ALTI_MUNTI.search(p)):
                bune.append(p)
        if bune:
            alese.append(' '.join(bune))
    return ' '.join(alese)


def avertizari_anm(xml: str, sursa: dict, acum: datetime) -> list[dict]:
    """Avertizările în vigoare pentru județul Vâlcea.

    Generale: orice cod, dacă e colorat județul VL sau doar zona lui de munte (elementele `zona`, cod
    VL_munte). Nowcasting: doar portocaliu și roșu, altfel ceața de dimineață ar face câte o știre pe zi.
    """
    radacina = ET.fromstring(xml)
    nowcasting = 'nowcasting' in radacina.tag.lower()
    rezultat = []
    for a in radacina.iter('avertizare'):
        date = {k: _curat(v) for k, v in a.attrib.items() if v.strip()}
        unde = 'județul Vâlcea'
        if nowcasting:
            zona = [z for z in re.split(r'(?i)<br\s*/?>|(?=jude[tțţ]ul )', unescape(a.get('zona', ''))) if VALCEA.search(z)]
            culoare = date.get('numeCuloare', '').lower()
            if not zona or not re.search(r'portocaliu|ro[sșş]u', culoare):
                continue
            date['zona'] = _curat(' '.join(zona))
        else:
            coduri = [j.get('culoare', '') for j in a.iter('judet') if j.get('cod', '').upper() == 'VL']
            culoare = next((CULORI[c] for c in coduri if c in CULORI), None)
            munte = [z.get('culoare', '') for z in a.iter('zona') if re.match(r'(?i)VL_munte', z.get('cod', ''))]
            munte = CULORI.get(max((c for c in munte if c in CULORI), default=''))
            if not culoare and not munte:
                continue
            date['cod pentru județul Vâlcea'] = culoare or 'niciunul, doar pentru zona de munte'
            if munte:
                date['cod pentru zona de munte a județului Vâlcea'] = munte
            if not culoare:
                culoare, unde = munte, 'zona de munte a județului Vâlcea'
            if unde != 'județul Vâlcea':
                date['mesaj'] = mesaj_munte(a.get('mesaj', '')) or date.get('mesaj', '')
            date['de reținut'] = (f'mesajul poate descrie și alte regiuni. Scrie doar fenomenele anunțate pentru {unde}; cantitățile și rafalele '
                                  'date pentru alte județe sau alți munți nu se atribuie Vâlcii. Dacă nu e clar, trimite cititorul la harta ANM.')
        for k in ('culoare', 'tipMesaj', 'catre'):  # numere fără înțeles pentru cititor, contrazic numele culorii; lista destinatarilor
            date.pop(k, None)
        # „conform textelor și hărții” nu spune nimic; fenomenele sunt în mesaj
        date = {k: v for k, v in date.items() if v and not v.lower().startswith('conform text')}
        sfarsit = _ora(a.get('dataSfarsit') or a.get('dataExpirarii') or '')
        if sfarsit and sfarsit <= acum:
            continue
        inceput = a.get('dataInceput') or a.get('dataAparitiei') or ''
        cheie = re.sub(r'[^0-9a-z]+', '-', f'{"now" if nowcasting else "gen"}-{inceput}-{a.get("dataSfarsit") or a.get("dataExpirarii") or ""}-{culoare}'.lower())
        text = '\n'.join([f'ALERTĂ OFICIALĂ. Administrația Națională de Meteorologie, avertizare în vigoare pentru {unde}.',
                          *(f'{k}: {v}' for k, v in date.items())])
        rezultat.append(_alerta(sursa, cheie, f'ANM: cod {culoare} în {unde}, de la {inceput}', text, sfarsit))
    return rezultat


RAND_INFP = re.compile(
    r'(?is)<td[^>]*>\s*(\d\d\.\d\d\.\d{4}),\s*(\d\d:\d\d:\d\d)\s*</td>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>')


def cutremure_infp(html: str, sursa: dict, acum: datetime) -> list[dict]:
    """Cutremurele din ultimele ore: din județ, de la 3,0 în sus; din restul țării, de la 4,0 în sus."""
    randuri = RAND_INFP.findall(html)
    if not randuri:
        raise RuntimeError('lista INFP nu are niciun rând recunoscut')
    rezultat = []
    for zi, ora, mag, loc, adancime in randuri:
        cand = datetime.strptime(f'{zi} {ora}', '%d.%m.%Y %H:%M:%S').replace(tzinfo=RO)
        numar = re.search(r'\d+(?:\.\d+)?', _curat(mag))
        loc = _curat(loc)
        if not numar or not timedelta(0) <= acum - cand <= timedelta(hours=ORE_CUTREMUR):
            continue
        prag = MAGNITUDINE_VALCEA if VALCEA.search(loc) else MAGNITUDINE_ROMANIA if LOC_ROMANIA.search(loc) else None
        if prag is None or float(numar[0]) < prag:
            continue
        text = ('ALERTĂ OFICIALĂ. Institutul Național pentru Fizica Pământului (INFP), lista cutremurelor recente.\n'
                f'Data: {zi}, ora României: {ora}\nMagnitudine: {_curat(mag)}\nZona: {loc}\nAdâncime: {_curat(adancime)}\n'
                'Lista nu spune dacă au fost pagube sau răniți și nici unde s-a simțit cutremurul.')
        rezultat.append(_alerta(sursa, f'{cand:%Y%m%d%H%M%S}', f'Cutremur de {numar[0]}: {loc}, {zi}, {ora[:5]}', text,
                                cand + timedelta(hours=ORE_CUTREMUR)))
    return rezultat


CANALE = {'anm': avertizari_anm, 'infp': cutremure_infp}
