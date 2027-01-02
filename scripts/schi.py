#!/usr/bin/env python3
"""Citește zilnic sursele ghidului de schi (Transalpina și Rânca) și scrie schi.json.

Fiecare sursă are ora ultimei citiri reușite. Când o sursă nu răspunde sau nu mai arată cum o știm,
rămâne valoarea veche cu ora ei veche, iar pagina o ascunde când expiră. Nimic nu se ghicește.

    python3 scripts/schi.py --stare DIR   # rulare normală
    python3 scripts/schi.py               # probă, afișează rezultatul
"""
from __future__ import annotations

import argparse
import html
import io
import json
import math
import re
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

from colectare import TLS, USER_AGENT

ROOT = Path(__file__).resolve().parents[1]
GHID = ROOT / 'content' / 'schi.json'
ORA_ROMANIEI = ZoneInfo('Europe/Bucharest')

OPERATOR = 'https://transalpinaski.ro/data/resort-config.json'
RANCA_TARIFE = 'https://skiranca.ro/tarife/'
RANCA_ECHIPAMENT = 'https://skiranca.ro/inchiriere-echipamente/'
ROBERT_RENT = 'https://inchirieri-ski-transalpina.ro/preturi'
ANM = 'https://www.meteoromania.ro/wp-json/meteoapi/v2/'
BULETIN = 'https://www.meteoromania.ro/Upload-Produse/nivologie/nivologie.pdf'
CAMERE_LIVE = 'https://camere-live.ro/'
CNAIR = 'https://dispecerat.andnet.ro/index.php'
MET = 'https://api.met.no/weatherapi/locationforecast/2.0/complete?lat={lat}&lon={lon}&altitude={altitudine}'
# localitățile de pe drumul spre pârtii, așa cum apar în atenționările ANM
ZONE = re.compile(r'(?i)voineasa|m[aă]laia|brezoi|novaci|baia de fier|munte')


def citeste(url: str) -> bytes:
    cerere = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(cerere, timeout=40, context=TLS) as raspuns:
        return raspuns.read(12_000_000)


def citeste_text(url: str) -> str:
    return citeste(url).decode('utf-8', 'replace')


def citeste_json(url: str):
    return json.loads(citeste(url))


def text_simplu(pagina: str) -> str:
    fara = re.sub(r'(?is)<(script|style)\b.*?</\1>', ' ', pagina)
    return ' '.join(html.unescape(re.sub(r'<[^>]+>', ' ', fara)).split())


def telefon(numar) -> str:
    cifre = re.sub(r'\D', '', str(numar or ''))
    cifre = re.sub(r'^(?:0040|40)(?=[237])', '0', cifre)
    return cifre if re.fullmatch(r'0[237]\d{8}', cifre) else ''


def lei(valoare):
    """Un preț plauzibil sau None."""
    return valoare if isinstance(valoare, (int, float)) and not isinstance(valoare, bool) and 0 < valoare < 5000 else None


# --- Transalpina: datele publicate de operator ---

def restaurante(doc: dict) -> list[dict]:
    """Localurile din lista domeniului schiabil, de la cel mai apropiat de telegondolă."""
    baza = doc['coordinates']['base']
    randuri = []
    for p in doc.get('partners') or []:
        if not any('restaurant' in t.lower() for t in p.get('tags') or []):
            continue
        text = str(p.get('description') or '')
        unde = re.search(r'Obârșia[ -]Lotrului|Voineasa|Mălaia', text)
        km = re.search(r'(\d+(?:,\d)?) km de', text)
        punct = re.search(r'query=([\d.]+),([\d.]+)$', str(p.get('mapsUrl') or ''))
        departe = math.hypot(float(punct[1]) - baza['lat'], (float(punct[2]) - baza['lng']) * 0.7) if punct else 9
        randuri.append((departe, {
            'nume': p['name'], 'telefon': telefon(p.get('phone')),
            'unde': ', '.join(filter(None, [unde[0] if unde else '', f'la {km[1]} km de pârtie' if km else ''])),
            'harta': p['mapsUrl'] if punct and p['mapsUrl'].startswith('https://www.google.com/maps/') else '',
            'site': p['website'] if re.match(r'https?://', str(p.get('website') or '')) else ''}))
    return [r for _, r in sorted(randuri, key=lambda r: r[0])]


def transalpina(doc: dict) -> dict:
    """Starea pârtiilor, programul și tarifele din fișierul din care își face operatorul pagina."""
    stari = {'open': True, 'closed': False}
    partii = [{'nume': p['name'], 'deschisa': stari[p['status']], 'lungime': p['lengthM'], 'dificultate': p['difficultyLabel']}
              for p in doc['slopes']]
    instalatii = [{'nume': i['name'].replace(' — ', ', '), 'deschisa': stari[i['status']]} for i in doc['lifts']]
    if not partii or not instalatii:
        raise ValueError('lista de pârtii e goală')
    tarife = doc['tariffs']
    abonamente = [{'nume': t['label'], 'adult': lei(t['adult']), 'elev': lei(t.get('student')), 'copil': lei(t.get('child3_12'))}
                  for t in tarife['timePasses']]
    if not abonamente or not all(t['adult'] for t in abonamente):
        raise ValueError('tarifele nu mai au forma știută')
    plimbare = tarife.get('gondolaTourist') or {}
    ore = doc.get('operatingHours') or {}
    return {
        'actualizat': datetime.strptime(doc['lastUpdated'], '%Y-%m-%d').date().isoformat(),
        'sezon': str(doc.get('season') or ''),
        'partii': partii,
        'instalatii': instalatii,
        'program': {'instalatii': str(ore.get('lifts') or ''), 'casa': str(ore.get('ticketOffice') or '')},
        'abonamente': abonamente,
        'puncte': [{'nume': p['label'], 'adult': lei(p['price'])} for p in tarife.get('pointPasses') or []],
        'plimbare': {'adult': lei(plimbare.get('adult')), 'copil': lei(plimbare.get('child3_12'))},
        'parcare': lei(tarife.get('parkingPerDay')),
        'restaurante': restaurante(doc),
    }


# --- Prețuri din pagini obișnuite ---

def preturi(text: str, etichete: dict[str, str]) -> list[dict]:
    """Prețul de după fiecare etichetă. Dacă lipsește unul, pagina s-a schimbat și nu mai avem încredere în ea."""
    randuri = []
    for nume, sablon in etichete.items():
        gasit = re.search(sablon + r'\s*:?\s*(\d{1,4})\s*lei', text, re.I)
        if not gasit or not lei(int(gasit[1])):
            raise ValueError(f'nu mai găsesc prețul pentru „{nume}”')
        randuri.append({'nume': nume, 'adult': int(gasit[1])})
    return randuri


def modificat(pagina: str) -> str:
    gasit = re.search(r'article:modified_time" content="(\d{4}-\d\d-\d\d)', pagina)
    return gasit[1] if gasit else ''


def ranca_tarife(pagina: str) -> dict:
    text = text_simplu(pagina)
    return {
        'modificat': modificat(pagina),
        'abonamente': preturi(text, {f'{n} {"zi" if n == 1 else "zile"}': rf'SKIPASS, valabil {n} (?:zi|zile)' for n in range(1, 5)}),
        'puncte': preturi(text, {f'{n} puncte': rf'Cartel[ăa] {n} puncte' for n in (2, 10, 20)}),
    }


def ranca_echipament(pagina: str) -> dict:
    text = text_simplu(pagina)
    return {'modificat': modificat(pagina), 'preturi': preturi(text, {
        'Schiuri, clăpari, bețe și cască': r'Clasa A: Schi \+ cl[ăa]pari \+ casc[ăa] \+ be[țt]e',
        'Schiuri, clăpari și bețe': r'Clasa B: Schi \+ cl[ăa]pari \+ be[țt]e',
        'Snowboard, boots și cască': r'Clasa C: Snowboard \+ boots ?\+ casc[ăa]',
        'Săniuță': r'S[ăa]niu[țt]e',
    })}


def robert_rent(pagina: str) -> dict:
    """Pagina vine în română sau în engleză, după vizitator."""
    return {'modificat': modificat(pagina), 'preturi': preturi(text_simplu(pagina), {
        'Schiuri, clăpari și bețe': r'\((?:Skis \+ Boots \+ Poles|Ski \+ Cl[ăa]pari \+ Be[țt]e) ?\)',
        'Snowboard și boots': r'\(SnowBoard \+ Boots\)',
        'Cască': r'(?:Helmet|Casc[ăa])',
        'Ochelari': r'(?:Glasses|Ochelari)',
        'Sanie': r'Sanie',
    })}


# --- Vremea ---

def statii(doc: dict, nume: set[str]) -> dict:
    """Măsurătorile din ora asta ale stațiilor ANM."""
    rezultat = {}
    for f in doc['features']:
        p = f['properties']
        if p['nume'] not in nume:
            continue
        moment = re.search(r'(\d\d)-(\d\d)-(\d{4})\D+(\d\d):(\d\d)', html.unescape(p['actualizat']).replace('\xa0', ' '))
        zi, luna, an, ora, minut = map(int, moment.groups())
        vant = re.match(r'([\d.]+) m/s', str(p.get('vant')))
        zapada = str(p.get('zapada')).strip()
        rezultat[p['nume']] = {
            'la': datetime(an, luna, zi, ora, minut, tzinfo=ORA_ROMANIEI).isoformat(),
            'temperatura': float(p['tempe']) if re.fullmatch(r'-?[\d.]+', str(p.get('tempe'))) else None,
            'vant': round(float(vant[1]) * 3.6) if vant else None,
            'zapada': zapada if re.fullmatch(r'(?i)discontinuu|[\d.]+( ?cm)?', zapada) else '',
        }
    if not rezultat:
        raise ValueError('stațiile lipsesc din răspunsul ANM')
    return rezultat


def prognoza(doc: dict, zile: int = 5) -> list[dict]:
    """Pe zile, după ora României: minimă, maximă, vânt, precipitații și dacă vin ca ninsoare."""
    pe_zile = defaultdict(list)
    for punct in doc['properties']['timeseries']:
        moment = datetime.fromisoformat(punct['time'].replace('Z', '+00:00')).astimezone(ORA_ROMANIEI)
        pe_zile[moment.date().isoformat()].append((moment, punct['data']))
    rezultat = []
    acoperit = None  # orele de precipitații se suprapun; le numărăm o singură dată
    for zi, puncte in sorted(pe_zile.items()):
        temperaturi, vant, mm, feluri, simbol = [], [], 0.0, set(), None
        for moment, data in puncte:
            acum = data['instant']['details']
            temperaturi.append(acum['air_temperature'])
            vant.append(acum['wind_speed'])
            for cheie, ore in (('next_1_hours', 1), ('next_6_hours', 6)):
                urmeaza = data.get(cheie)
                if not urmeaza:
                    continue
                if acoperit is None or moment.timestamp() >= acoperit:
                    acoperit = moment.timestamp() + ore * 3600
                    cantitate = urmeaza['details'].get('precipitation_amount') or 0
                    mm += cantitate
                    cod = urmeaza['summary']['symbol_code']
                    if cantitate:
                        feluri.add('ninsoare' if 'snow' in cod else 'lapoviță' if 'sleet' in cod else 'ploaie')
                if simbol is None or moment.hour <= 12:
                    simbol = urmeaza['summary']['symbol_code'].split('_')[0]
                break
        if simbol is None:
            continue
        rezultat.append({'zi': zi, 'min': round(min(temperaturi)), 'max': round(max(temperaturi)),
                         'vant': round(max(vant) * 3.6), 'mm': round(mm, 1), 'cad': sorted(feluri), 'cer': simbol})
    if len(rezultat) < 3:
        raise ValueError('prognoza e prea scurtă')
    return rezultat[:zile]


def lista(valoare) -> list:
    return valoare if isinstance(valoare, list) else [valoare] if valoare else []


CULORI = {'1': 'galben', '2': 'portocaliu', '3': 'roșu'}


def fenomene(date: dict, munte: bool) -> str:
    """Fenomenele din avertizare. Când ANM scrie doar „conform textelor”, le ia din mesaj: la un cod numai pentru munte,
    din secțiunile despre munte; la un cod pe județ, doar dacă mesajul are o singură secțiune, altfel nu ghicim."""
    text = text_simplu(str(date.get('fenomeneVizate') or '')).rstrip('; ')
    if text and not text.lower().startswith('conform'):
        return text
    blocuri = [text_simplu(p) for p in re.findall(r'(?is)<p\b.*?</p>', str(date.get('mesaj') or ''))]
    sectiuni = [b.split(':', 1)[1].strip().rstrip('.;') for b in blocuri if re.match(r'(?i)fenomene vizate[^:]*:', b)]
    if munte:
        sectiuni = [s for s in sectiuni if re.search(r'(?i)\bmunte\b|\bmunți|\bmontan', s)]
    return '; '.join(sectiuni) if munte or len(sectiuni) == 1 else ''


def avertizari(generale, imediate, zone_nowcasting=ZONE) -> list[dict]:
    """Avertizările ANM pentru Vâlcea și Gorj. Ce nu înțelegem trimite cititorul la ANM, nu dispare.

    ANM colorează separat județul (`judet`, cod VL) și zona lui de munte (`zona`, cod VL_munte); „munte” e adevărat când
    e colorată doar aceasta din urmă. `zone_nowcasting` = None păstrează avertizările imediate pentru orice loc din județ.
    """
    rezultat = []
    for a in lista(generale.get('avertizare')) if isinstance(generale, dict) else []:
        date = a.get('@attributes') or {}
        judete = {j.get('@attributes', {}).get('cod'): str(j.get('@attributes', {}).get('culoare')) for j in lista(a.get('judet'))}
        atinse = {c: v for c, v in judete.items() if c in ('VL', 'GJ') and v not in ('0', 'None', '')}
        la_munte = {}
        for zona in lista(a.get('zona')):
            z = zona.get('@attributes', {})
            if (m := re.match(r'(VL|GJ)_munte', str(z.get('cod')))) and z.get('culoare') not in ('0', None, ''):
                la_munte[m[1]] = max(la_munte.get(m[1], ''), str(z['culoare']))
        if judete and not atinse and not la_munte:
            continue
        culoare = CULORI.get(max([*atinse.values(), *la_munte.values()], default=''), '')
        munte = bool(la_munte) and not atinse
        rezultat.append({'fel': 'avertizare', 'culoare': culoare, 'judete': sorted({*atinse, *la_munte}), 'munte': munte,
                         'coduri': {**{c: CULORI.get(v, '') for c, v in atinse.items()}, **{f'{c}_munte': CULORI.get(v, '') for c, v in la_munte.items()}},
                         'text': fenomene(date, munte),
                         'interval': text_simplu(str(date.get('intervalul') or '')),
                         'pana': str(date.get('dataExpirarii') or '')[:16]})
    for a in lista(imediate.get('avertizare')) if isinstance(imediate, dict) else []:
        date = a.get('@attributes') or {}
        zone = [z for z in html.unescape(str(date.get('zona') or '')).split('<br>') if re.search(r'V[âa]lcea|Gorj', z.split(':')[0]) and (not zone_nowcasting or zone_nowcasting.search(z))]
        if not zone:
            continue
        rezultat.append({'fel': 'atenționare imediată', 'culoare': str(date.get('numeCuloare') or '').lower(),
                         'judete': sorted({'VL' if re.search('V[âa]lcea', z.split(':')[0]) else 'GJ' for z in zone}),
                         'text': text_simplu(str(date.get('semnalare') or '')), 'interval': '',
                         'pana': str(date.get('dataSfarsit') or '')[:16]})
    return rezultat


# --- Riscul de avalanșă ---

def text_pdf(continut: bytes) -> str:
    from pypdf import PdfReader
    return '\n'.join(pagina.extract_text() or '' for pagina in PdfReader(io.BytesIO(continut)).pages)


def avalanse(text: str) -> dict:
    """Riscul pentru masivul Parâng din buletinul nivometeorologic ANM."""
    valabil = re.search(r'(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)\s*[—–-]\s*(\d\d)\.(\d\d)\.(\d{4}) (\d\d):(\d\d)', text)
    for raport in text.split('RAPORT REGIONAL #')[1:]:
        if not re.search(r'Par[âa]ng', raport.split('RISC DE AVALAN')[0]):
            continue
        riscuri = re.findall(r'Risc (REDUS|MODERAT|[ÎI]NSEMNAT|MARE|FOARTE MARE) - (peste|sub) (\d+)\s*m', raport)
        if valabil and riscuri:
            zi, luna, an, ora, minut = map(int, valabil.groups()[5:])
            return {'riscuri': [{'risc': r.lower(), 'unde': f'{u} {m} m'} for r, u, m in riscuri],
                    'pana': datetime(an, luna, zi, ora, minut, tzinfo=ORA_ROMANIEI).isoformat()}
    raise ValueError('buletinul nu are riscul pentru Parâng')


# --- Drumurile, din dispeceratul CNAIR ---

class _Randuri(HTMLParser):
    """Rândurile tabelelor, cu numele coloanei din atributul placeholder."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.randuri: list[dict] = []
        self._rand = self._coloana = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'tr':
            self._rand, self._coloana = {}, None
        elif tag == 'td' and self._rand is not None:
            self._coloana = attrs.get('placeholder')
            if self._coloana:
                self._rand[self._coloana] = ''
        elif tag == 'br' and self._rand and self._coloana:
            self._rand[self._coloana] += ' '

    def handle_data(self, data):
        if self._rand is not None and self._coloana:
            self._rand[self._coloana] += data

    def handle_endtag(self, tag):
        if tag == 'td':
            self._coloana = None
        elif tag == 'tr' and self._rand is not None:
            if self._rand:
                self.randuri.append({k: ' '.join(v.split()) for k, v in self._rand.items()})
            self._rand = None


SECTIUNI = {'2': 'închis', '3': 'îngreunat', '4': 'închis', '5': 'îngreunat', '6': 'lucrări', '1': 'eveniment'}


def drumuri(pagina: str) -> list[dict]:
    """Evenimentele de pe DN7A și DN67C, plus cele din Vâlcea și Gorj de pe DN7 și DN67."""
    if 'Dispecerat' not in pagina:
        raise ValueError('nu e pagina dispeceratului')
    parser = _Randuri()
    parser.feed(pagina)
    toate = [r for r in parser.randuri if r.get('INDICATIV DRUM') and r.get('DE LA KM')]
    if not toate:
        raise ValueError('tabelele dispeceratului nu mai au forma știută')
    rezultat = []
    for r in toate:
        drum = r['INDICATIV DRUM'].replace(' ', '')
        intre = r.get('ÎNTRE LOCALITĂȚILE') or r.get('INTRE LOCALITATILE') or ''
        if drum not in ('DN7A', 'DN67C') and not (drum in ('DN7', 'DN67') and re.search(r'\((VL|GJ)\)', intre)):
            continue
        rezultat.append({
            'drum': drum, 'stare': SECTIUNI.get(r.get('NR. CRT.', '').split('.')[0], 'eveniment'),
            'de_la': r['DE LA KM'], 'pana_la': r.get('PÂNĂ LA KM') or r.get('PANA LA KM') or '',
            'intre': intre.strip(' -'), 'cauza': r.get('CAUZA', '')[:400],
            'pana': (r.get('PÂNĂ LA DATA') or r.get('PANA LA DATA') or '')[:16]})
    return rezultat


# --- Camerele: arătăm doar ce transmite acum, nu imagini înghețate ---

def transmite(pagina: str) -> bool:
    """WebcamRomania lasă ultima imagine când transmisia cade, uneori veche de săptămâni, cu o notă mică."""
    if 'class="wcr' not in pagina:
        raise ValueError('pagina camerei nu mai are forma știută')
    return 'transmisiune întreruptă' not in pagina and ('WRPlayer.mount' in pagina or '<iframe' in pagina)


def camere_live(pagina: str, adrese: list[str]) -> dict:
    """camere-live.ro scrie pe fiecare cameră LIVE sau OFFLINE."""
    stari = dict(re.findall(r'<a class="card" href="([^"]+)".*?class="badge (\w+)"', pagina, re.S))
    if not stari:
        raise ValueError('lista de camere nu mai are forma știută')
    return {a: stari.get(a) == 'live' for a in adrese}


# --- Totul la un loc ---

def surse(ghid: dict) -> dict:
    """Numele fiecărei părți și funcția care o citește."""
    parti = {
        'transalpina': lambda: transalpina(citeste_json(OPERATOR)),
        'ranca_tarife': lambda: ranca_tarife(citeste_text(RANCA_TARIFE)),
        'ranca_echipament': lambda: ranca_echipament(citeste_text(RANCA_ECHIPAMENT)),
        'transalpina_echipament': lambda: robert_rent(citeste_text(ROBERT_RENT)),
        'statii': lambda: statii(citeste_json(ANM + 'starea-vremii'), {'PARANG', *(s['statie'] for s in ghid['statiuni'])}),
        'avertizari': lambda: avertizari(citeste_json(ANM + 'avertizari-generale'), citeste_json(ANM + 'avertizari-nowcasting')),
        'avalanse': lambda: avalanse(text_pdf(citeste(BULETIN))),
        'drumuri': lambda: drumuri(citeste_text(CNAIR)),
        'camere': lambda: {c['url']: transmite(citeste_text(c['url'])) for s in ghid['statiuni'] for c in s['camere']},
        'camere_linkuri': lambda: camere_live(citeste_text(CAMERE_LIVE), [c['url'] for s in ghid['statiuni'] for c in s['camere_linkuri']]),
    }
    for s in ghid['statiuni']:
        for loc in ('sus', 'jos'):
            parti[f'prognoza_{s["id"]}_{loc}'] = lambda punct=s[loc]: prognoza(citeste_json(MET.format(**punct)))
    return parti


def telefoane(ghid: dict) -> dict:
    """Numerele care se mai regăsesc azi pe pagina firmei."""
    def regasit(firma):
        try:
            return firma['telefon'] in {telefon(n) for n in re.findall(r'\+?\d[\d .()/-]{8,16}\d', html.unescape(citeste_text(firma['url'])))}
        except Exception as eroare:
            print(f'{firma["url"]}: {eroare}', file=sys.stderr)
            return False
    firme = [f for s in ghid['statiuni'] for f in s['inchirieri'] + s['mancare']]
    with ThreadPoolExecutor(4) as grup:
        return {f['telefon']: ok for f, ok in zip(firme, grup.map(regasit, firme))}


def aduna(vechi: dict, parti: dict, numere: dict, acum: str) -> tuple[dict, list[str]]:
    nou, cazute = {**vechi, 'telefoane': dict(vechi.get('telefoane') or {})}, []

    def una(citire):
        try:
            return citire(), None
        except Exception as eroare:
            return None, f'{type(eroare).__name__}: {eroare}'

    with ThreadPoolExecutor(4) as grup:
        for (nume, _), (date, eroare) in zip(parti.items(), grup.map(una, parti.values())):
            if eroare:
                cazute.append(f'{nume}: {eroare}')
            else:
                nou[nume] = {'la': acum, 'date': date}
    nou['telefoane'].update({n: acum for n, ok in numere.items() if ok})
    cazute += [f'telefonul {n} nu se regăsește' for n, ok in numere.items() if not ok]
    if len(parti) > sum(not c.startswith('telefonul') for c in cazute):
        nou['actualizat'] = acum
    return nou, cazute


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stare', type=Path)
    args = parser.parse_args()
    ghid = json.loads(GHID.read_text(encoding='utf-8'))
    fisier = args.stare / 'schi.json' if args.stare else None
    vechi = json.loads(fisier.read_text(encoding='utf-8')) if fisier and fisier.exists() else {}
    acum = datetime.now(timezone.utc).isoformat(timespec='seconds')
    nou, cazute = aduna(vechi, surse(ghid), telefoane(ghid), acum)
    for rand in cazute:
        print('::warning::' + rand)
    text = json.dumps(nou, ensure_ascii=False, indent=1) + '\n'
    if fisier:
        fisier.write_text(text, encoding='utf-8')
    else:
        print(text)
    return 0 if nou.get('actualizat') == acum else 1


if __name__ == '__main__':
    sys.exit(main())
