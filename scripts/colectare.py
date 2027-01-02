#!/usr/bin/env python3
"""Colectorul VÂLCEA CLAR: urmărește paginile din editorial/surse.json.

Pentru fiecare sursă descarcă pagina, extrage linkurile și le compară cu cele
văzute deja. Un link nou devine un element în coada redacției (coada.json).
Prima rulare pe o sursă doar memorează linkurile existente, fără să le pună în
coadă, ca să nu inunde redacția cu arhiva.

Nu folosește AI și nu publică nimic. Fluxul de scriere citește coada.

    python3 scripts/colectare.py --stare DIR          # rulare normală
    python3 scripts/colectare.py --proba               # raport, nu scrie nimic
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, urldefrag, urljoin, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alerte  # noqa: E402
import autorizatii  # noqa: E402
import restrictii  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SURSE = ROOT / 'editorial' / 'surse.json'
PAUZA = ROOT / 'sync' / 'pauza'
USER_AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/despre/)'
CERTIFICATE = ROOT / 'editorial' / 'certificate'
TIMEOUT = 25
SITEURI_IN_PARALEL = 8
MAX_VAZUTE_PE_SURSA = 5000
MAX_COADA = 400

EXCLUDE_IMPLICIT = re.compile(
    r'(?i)(^mailto:|^tel:|^javascript:|facebook\.com|instagram\.com|twitter\.com|x\.com/|'
    r'youtube\.com|linkedin\.com|tiktok\.com|whatsapp|/wp-login|/login|/cont/?$|/cart|'
    r'\.(jpe?g|png|gif|webp|svg|css|js|ico)(\?|$)|/feed/?$|/tag/|/author/|/page/\d+)'
)


def context_tls() -> ssl.SSLContext:
    """Verificarea obișnuită, plus intermediarele pe care unele instituții uită să le trimită (Poliția)."""
    context = ssl.create_default_context()
    for pem in sorted(CERTIFICATE.glob('*.pem')):
        context.load_verify_locations(cafile=pem)
    return context


TLS = context_tls()


# Butoane fără titlu: „Vizualizare” la hotărârile CJ. Titlul e în rândul din tabel sau din listă.
TEXT_BUTON = re.compile(r'(?i)\W*(vizualiz\w*|vezi( \w+){0,2}|deschide\w*|desc[aă]rc\w*( \w+)?|download|detalii|pdf|aici|'
                        r'cite[sș][tț]e( \w+){0,3}|afl[aă] mai mult\w*)?\W*')


class _Linkuri(HTMLParser):
    RANDURI = ('tr', 'li', 'article')

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.linkuri: list[tuple[str, str]] = []
        self.context: dict[int, str] = {}  # poziția linkului-buton -> textul rândului
        self._href: str | None = None
        self._text: list[str] = []
        self._randuri: list[tuple[str, list[str], list[int]]] = []

    def _inchide_rand(self) -> None:
        _tag, text, butoane = self._randuri.pop()
        intreg = ' '.join(' '.join(text).split())
        if 15 <= len(intreg) <= 800:  # mai lung = meniul întreg al site-ului
            self.context.update(dict.fromkeys(butoane, intreg))
            butoane = []
        if self._randuri:  # un <li> doar cu butonul: titlul e în rândul de deasupra
            self._randuri[-1][1].extend(text)
            self._randuri[-1][2].extend(butoane)

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            href = dict(attrs).get('href')
            if href:
                self._href, self._text = href, []
        elif tag in self.RANDURI:
            self._randuri.append((tag, [], []))

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)
        elif self._randuri:
            self._randuri[-1][1].append(data)

    def handle_endtag(self, tag):
        if tag == 'a' and self._href is not None:
            text = ' '.join(' '.join(self._text).split())
            if self._randuri:
                if TEXT_BUTON.fullmatch(text):
                    self._randuri[-1][2].append(len(self.linkuri))
                else:
                    self._randuri[-1][1].append(text)
            self.linkuri.append((self._href, text))
            self._href = None
        elif tag in self.RANDURI and any(r[0] == tag for r in self._randuri):
            while self._randuri[-1][0] != tag:
                self._inchide_rand()
            self._inchide_rand()


def _acelasi_site(gazda: str, baza: str) -> bool:
    """dm.primariavl.ro și www.primariavl.ro sunt același site; alt domeniu nu e."""
    g, b = gazda.lower().removeprefix('www.'), baza.lower().removeprefix('www.')
    return bool(g) and (g == b or g.endswith('.' + b) or b.endswith('.' + g))


def extrage_linkuri(html: str, baza: str, include: str | None = None,
                    exclude: str | None = None) -> list[dict]:
    """Linkurile unice de pe pagină, absolute, fără fragment, filtrate."""
    parser = _Linkuri()
    parser.feed(html)
    inc = re.compile(include) if include else None
    exc = re.compile(exclude) if exclude else None
    gazda_baza = urlparse(baza).hostname or ''
    rezultat: dict[str, dict] = {}
    context: dict[str, str] = {}
    for i, (href, text) in enumerate(parser.linkuri):
        href = href.strip()
        if not href or href.startswith('#') or EXCLUDE_IMPLICIT.search(href):
            continue
        url = urldefrag(urljoin(baza, href))[0]
        parsed = urlparse(url)
        if parsed.scheme not in ('http', 'https'):
            continue
        if not _acelasi_site(parsed.hostname or '', gazda_baza):
            continue
        if url.rstrip('/') == baza.rstrip('/'):
            continue
        if inc and not inc.search(url) and not inc.search(text):
            continue
        if exc and exc.search(url):
            continue
        # titlul bate butonul, chiar dacă „Citește mai mult” e mai lung; apoi textul mai lung
        rang = (not TEXT_BUTON.fullmatch(text), len(text))
        if url not in rezultat or rang > (not TEXT_BUTON.fullmatch(rezultat[url]['text']), len(rezultat[url]['text'])):
            rezultat[url] = {'url': url, 'text': text[:300]}
        if i in parser.context:
            context.setdefault(url, parser.context[i])
    for url, rand in context.items():
        if TEXT_BUTON.fullmatch(rezultat[url]['text']):
            rezultat[url].update(text=rand[:300], din_rand=True)
    return list(rezultat.values())


def linkuri_domino(raspuns: str, baza: str) -> list[dict]:
    """Hotărârile dintr-un registru Domino (?ReadViewEntries&OutputFormat=JSON), ca linkuri.

    Lista publică de pe dm.primariavl.ro se încarcă din JavaScript; varianta JSON a
    aceleiași liste dă titlul și adresa documentului (în butonul „Deschide”).
    """
    rezultat = []
    for intrare in json.loads(raspuns, strict=False).get('viewentry', []):
        celule = {c.get('@name'): c for c in intrare.get('entrydata', [])}
        titlu = ' '.join(celule.get('TitluText', {}).get('text', {}).get('0', '').split())
        cale = None
        for c in celule.values():
            cale = cale or re.search(r"window\.open\('([^']+)'", c.get('text', {}).get('0', ''))
        if titlu and cale:
            rezultat.append({'url': urljoin(baza, quote(cale.group(1), safe='/$%')), 'text': titlu[:300]})
    return rezultat


ANUNT_CURENT = re.compile(r"(?is)<a\b[^>]*\bid=['\"]treizeci['\"][^>]*>(.*?)</a>")


def anunt_curent(html: str, baza: str) -> list[dict]:
    """Anunțul de pe prima pagină a primăriilor cu același site-șablon (read_nou.php?ID=N).

    Linkul spune doar „mai mult...”; titlul, data și începutul textului sunt deasupra lui.
    """
    def curat(bucata: str) -> str:
        return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', bucata)).split())

    titluri, rezultat = list(ANUNT_CURENT.finditer(html)), []
    for m, urmator in zip(titluri, [*titluri[1:], None]):
        bloc = html[m.end():urmator.start() if urmator else len(html)]
        link = re.search(r"(?i)href=['\"]([^'\"]*read_nou\.php\?ID=\d+)['\"]", bloc)
        if not link:
            continue
        inainte = bloc[:link.start()]
        data = re.search(r"(?is)id=['\"]data_anunt['\"][^>]*>(.*?)</", inainte)
        text = re.search(r'(?is)<p\b[^>]*>(.*?)</(?:p|font|td)>', inainte)
        bucati = [curat(m[1]), curat(data[1]) if data else '', curat(text[1]) if text else '']
        rezultat.append({'url': urljoin(baza, link[1]), 'text': ' · '.join(b for b in bucati if b)[:300]})
    return rezultat


def pe_ani(sursa: dict, azi: datetime) -> list[dict]:
    """Sursa cu {an} în adresă, pentru anul curent. În ianuarie și februarie și pentru anul trecut.

    Registrul noului an apare abia la prima hotărâre, iar cele din decembrie se urcă și în ianuarie.
    """
    if '{an}' not in sursa['url']:
        return [sursa]
    ani = [azi.year, azi.year - 1] if azi.month <= 2 else [azi.year]
    return [{**sursa, 'pagina': f"{sursa['id']}@{an}", 'url': sursa['url'].replace('{an}', str(an))} for an in ani]


def taie_pagina(html: str, titlu: str | None) -> str:
    """Pagina până la primul titlu (h1–h4) care conține `titlu`; întreagă dacă titlul lipsește."""
    if titlu:
        for m in re.finditer(r'(?is)<(h[1-4])\b[^>]*>(.*?)</\1>', html):
            if titlu.lower() in ' '.join(re.sub(r'<[^>]+>', ' ', m[2]).split()).lower():
                return html[:m.start()]
    return html


def id_element(url: str) -> str:
    return hashlib.sha1(url.encode('utf-8')).hexdigest()[:12]


def _robots_permite(url: str, cache: dict) -> bool:
    parsed = urlparse(url)
    radacina = f'{parsed.scheme}://{parsed.netloc}'
    if radacina not in cache:
        rp = urllib.robotparser.RobotFileParser()
        try:
            req = urllib.request.Request(radacina + '/robots.txt', headers={'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=TIMEOUT, context=TLS) as resp:
                rp.parse(resp.read().decode('utf-8', 'replace').splitlines())
        except urllib.error.HTTPError as err:
            # 401/403: site-ul refuză roboții; alt cod (404, 5xx): fără reguli, totul e permis.
            rp.parse(['User-agent: *', 'Disallow: /'] if err.code in (401, 403) else [])
        except Exception:
            rp.parse([])
        cache[radacina] = rp
    return cache[radacina].can_fetch(USER_AGENT, url)


def descarca(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT, 'Accept-Language': 'ro'})
    with urllib.request.urlopen(req, timeout=TIMEOUT, context=TLS) as resp:
        brut = resp.read(3_000_000)
        charset = resp.headers.get_content_charset() or 'utf-8'
        return resp.status, brut.decode(charset, 'replace')


def descarca_cu_pauza(url: str) -> str:
    time.sleep(1)
    return descarca(url)[1]


def descarca_toate(surse: list[dict]) -> dict[str, tuple[int, str] | Exception]:
    """Paginile surselor, pe „pagina” sau id. Site-uri diferite merg în paralel; același site, pe rând, cu pauză."""
    pe_site: dict[str, list[dict]] = {}
    for sursa in surse:
        pe_site.setdefault(urlparse(sursa['url']).netloc, []).append(sursa)

    def un_site(grup: list[dict]) -> dict:
        robots: dict = {}
        pagini = {}
        for i, sursa in enumerate(grup):
            cheie = sursa.get('pagina', sursa['id'])
            if i:
                time.sleep(1)
            try:
                if not _robots_permite(sursa['url'], robots):
                    raise RuntimeError('robots.txt nu permite')
                pagini[cheie] = descarca(sursa['url'])
            except Exception as err:  # o sursă căzută nu oprește restul
                pagini[cheie] = err
        return pagini

    toate: dict = {}
    with ThreadPoolExecutor(SITEURI_IN_PARALEL) as executor:
        for pagini in executor.map(un_site, pe_site.values()):
            toate.update(pagini)
    return toate


def descrie_pagina(html: str) -> str:
    """Pe scurt, ce pagină am primit când n-are linkuri (de ex. o verificare anti-robot)."""
    titlu = re.search(r'(?is)<title[^>]*>(.*?)</title>', html)
    text = ' '.join(re.sub(r'(?is)<(script|style)\b.*?</\1>|<[^>]+>', ' ', html).split())
    return f'{len(html)} caractere, titlu „{" ".join(titlu.group(1).split())[:60] if titlu else ""}”, text „{text[:80]}”'


def _citeste_json(path: Path, implicit):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        return implicit


def element(sursa: dict, link: dict, acum: str) -> dict:
    if link.get('periodic'):  # din registrul autorizațiilor (scripts/autorizatii.py): textul e deja aici și nu se mai triază
        return {**element(sursa, {'url': link['url'], 'text': link['text']}, acum),
                'text_sursa': link.get('text_sursa', ''), 'periodic': True, 'stare': 'de_scris',
                'triere': {'e_stire': True, 'din_valcea': True, 'risc': 'serviciu', 'fapt_divers': False,
                           'imagine_politica': False, 'prioritate': '2', 'motiv': 'registrul autorizațiilor'}}
    if link.get('din_tabel'):  # rând dintr-un tabel oficial (scripts/restrictii.py): textul e deja aici, dar trece prin triere
        return {**element(sursa, {'url': link['url'], 'text': link['text']}, acum),
                'url': urldefrag(link['url'])[0], 'text_sursa': link['text_sursa'], 'din_tabel': True,
                **({'expira': link['expira']} if link.get('expira') else {})}
    if link.get('text_sursa'):  # alertă citită chiar din pagină (scripts/alerte.py): e deja filtrată, nu se mai triază
        return {**element(sursa, {'url': link['url'], 'text': link['text']}, acum),
                'url': urldefrag(link['url'])[0], 'text_sursa': link['text_sursa'], 'alerta': True, 'stare': 'de_scris',
                'triere': {'e_stire': True, 'din_valcea': True, 'risc': 'serviciu', 'fapt_divers': False,
                           'imagine_politica': False, 'prioritate': '1', 'motiv': 'alertă oficială'},
                **({'expira': link['expira']} if link.get('expira') else {})}
    return {
        'id': id_element(link['url']),
        'sursa': sursa['id'],
        'sursa_nume': sursa['name'],
        'url': link['url'],
        'text': link['text'],
        'tier': sursa['tier'],
        'whitelist': bool(sursa.get('whitelist')),
        'zona': sursa.get('area', ''),
        'gasit': acum,
        'stare': 'nou',
    }


def amorseaza(sursa: dict, linkuri: list[dict], ids_coada: set, acum: str, cate: int) -> list[dict]:
    """Primele `cate` linkuri cu titlu de articol (nu de meniu) din pagină, chiar dacă sunt deja văzute.

    Folosit la pornire, ca redacția să aibă ce trage până apar știri noi. Trierea
    și redactorul decid dacă sunt încă actuale.
    """
    alese = []
    for link in linkuri:
        if len(alese) >= cate:
            break
        if len(link['text'].strip()) < 25:
            continue
        el = element(sursa, link, acum)
        if el['id'] in ids_coada:
            continue
        el['amorsare'] = True
        alese.append(el)
    return alese


def proceseaza_sursa(sursa: dict, linkuri: list[dict], vazute: dict, acum: str, descarca_fisa=None) -> list[dict]:
    """Actualizează `vazute` și întoarce elementele noi pentru coadă."""
    sid = sursa['id']
    prima_data = sid not in vazute
    cunoscute = vazute.setdefault(sid, [])
    set_cunoscute = set(cunoscute)
    noi = []
    for link in linkuri:
        if link['url'] in set_cunoscute:
            continue
        if link.get('periodic') and descarca_fisa:  # fișele se deschid o singură dată, la elementele noi
            try:
                link = {**link, **(autorizatii.completeaza(link, descarca_fisa) or {'sarit': True})}
            except autorizatii.FisaNecitita:
                continue
        cunoscute.append(link['url'])
        set_cunoscute.add(link['url'])
        if link.get('sarit') or prima_data and (link.get('din_tabel') or not (link.get('text_sursa') or link.get('periodic'))):
            continue
        noi.append(element(sursa, link, acum))
    if len(cunoscute) > MAX_VAZUTE_PE_SURSA:
        del cunoscute[:-MAX_VAZUTE_PE_SURSA]
    return noi


def ruleaza(stare: Path | None, proba: bool, doar: set[str] | None = None, amorsare: int = 0,
            doar_alerte: bool = False) -> int:
    if PAUZA.exists() and not proba:
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    config = json.loads(SURSE.read_text(encoding='utf-8'))
    acum = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    vazute = _citeste_json(stare / 'vazute.json', {}) if stare else {}
    coada = _citeste_json(stare / 'coada.json', []) if stare else []
    ids_coada = {e['id'] for e in coada}
    raport, exemple = [], []
    total_noi = 0
    # Paginile de Facebook ale altora nu se citesc automat (fără aprobare Meta, fără scraping).
    surse = [s for s in config['sources'] if s.get('canal') != 'facebook'
             and (s['id'] in doar if doar else s.get('activ', True) is not False)]
    if doar_alerte:
        surse = [s for s in surse if s.get('alerta')]
    azi = datetime.now(timezone.utc)
    variante = [pe_ani(s, azi) for s in surse]
    pagini = descarca_toate([v for grup in variante for v in grup])
    for grup in variante:
        sursa = grup[0]
        linie = {'sursa': sursa['id'], 'http': '-', 'linkuri': 0, 'noi': 0, 'eroare': ''}
        try:
            citite = [(v, pagini[v.get('pagina', v['id'])]) for v in grup]
            bune = [(v, p) for v, p in citite if not isinstance(p, Exception)]
            if not bune:
                raise citite[0][1]
            linie['http'] = bune[0][1][0]
            linkuri, html = [], ''
            for v, (_status, brut) in bune:
                html = taie_pagina(brut, v.get('pana_la'))
                if v.get('canal') == 'domino':
                    linkuri += linkuri_domino(html, v['url'])
                elif v.get('canal') == 'autorizatii':
                    linkuri += autorizatii.elemente(html, v, azi)
                elif v.get('canal') == 'restrictii':
                    linkuri += restrictii.elemente(html, v, azi)
                elif v.get('canal') == 'anunt_curent':
                    linkuri += anunt_curent(html, v['url'])
                elif v.get('canal') in alerte.CANALE:
                    linkuri += alerte.CANALE[v['canal']](html, v, azi)
                else:
                    linkuri += extrage_linkuri(html, v['url'], v.get('include'), v.get('exclude'))
            linie['linkuri'] = len(linkuri)
            exemple += [(sursa['id'], l['text']) for l in linkuri if l.get('din_rand')][:3]
            # Cu filtru, o pagină care merge poate să nu aibă azi nimic despre Vâlcea; asta nu e o defecțiune.
            # La fel paginile de alerte: de obicei nu e niciuna în vigoare.
            if not linkuri and sursa.get('canal') not in {*alerte.CANALE, 'autorizatii', 'restrictii'} and not ((sursa.get('include') or sursa.get('canal') == 'anunt_curent') and extrage_linkuri(html, sursa['url'])):
                raise RuntimeError(f'niciun link găsit: {descrie_pagina(html)}')
            noi = proceseaza_sursa(sursa, linkuri, vazute, acum, None if proba else descarca_cu_pauza)
            noi = [e for e in noi if e['id'] not in ids_coada]
            ids_coada.update(e['id'] for e in noi)
            if amorsare:
                extra = amorseaza(sursa, linkuri, ids_coada, acum, amorsare)
                ids_coada.update(e['id'] for e in extra)
                noi.extend(extra)
            coada.extend(noi)
            linie['noi'] = len(noi)
            total_noi += len(noi)
        except urllib.error.HTTPError as err:
            linie['http'] = err.code
            linie['eroare'] = f'HTTP {err.code}'
        except Exception as err:  # o sursă căzută nu oprește restul
            linie['eroare'] = f'{type(err).__name__}: {err}'[:300]
        raport.append(linie)

    if proba:  # titlurile luate din rând, la linkurile care sunt doar butoane
        for sursa, titlu in exemple:
            print(f'exemplu {sursa}: {titlu[:160]}')
    print(f"{'sursa':28} {'http':>5} {'linkuri':>8} {'noi':>5}  eroare")
    for r in raport:
        print(f"{r['sursa']:28} {str(r['http']):>5} {r['linkuri']:>8} {r['noi']:>5}  {r['eroare']}")
    cazute = [r for r in raport if r['eroare']]
    print(f'\nSurse: {len(raport)}, căzute: {len(cazute)}, elemente noi: {total_noi}')

    if stare and not proba:
        stare.mkdir(parents=True, exist_ok=True)
        coada = coada[-MAX_COADA:]
        (stare / 'vazute.json').write_text(json.dumps(vazute, ensure_ascii=False, indent=0, sort_keys=True), encoding='utf-8')
        (stare / 'coada.json').write_text(json.dumps(coada, ensure_ascii=False, indent=1), encoding='utf-8')
        (stare / ('ultimele_alerte.json' if doar_alerte else 'ultima_rulare.json')).write_text(json.dumps({'cand': acum, 'raport': raport}, ensure_ascii=False, indent=1), encoding='utf-8')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--stare', type=Path, help='directorul cu vazute.json și coada.json')
    ap.add_argument('--proba', action='store_true', help='doar raport, nu scrie nimic')
    ap.add_argument('--sursa', action='append', help='rulează doar sursa cu acest id (se poate repeta)')
    ap.add_argument('--amorsare', type=int, default=0, metavar='N',
                    help='pune în coadă și primele N articole din fiecare sursă, chiar dacă sunt deja văzute')
    ap.add_argument('--alerte', action='store_true', help='doar sursele de urgență (alerta: true în surse.json)')
    args = ap.parse_args(argv)
    if not args.proba and not args.stare:
        ap.error('dă --stare DIR sau --proba')
    return ruleaza(args.stare, args.proba, set(args.sursa) if args.sursa else None, args.amorsare,
                   args.alerte)


if __name__ == '__main__':
    sys.exit(main())
