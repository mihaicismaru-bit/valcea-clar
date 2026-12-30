#!/usr/bin/env python3
"""Cardurile VÂLCEA CLAR pentru Facebook și Instagram, după canonul vizual.

Canonul (SOCIAL_PUBLICATION_ENGINE_CANON + VISUAL_FACTORY_CANON, moștenit din
CIVORA): fotografie reală sus, brief editorial pe hârtie jos, marca „VC.” cu
punct roșu, roșul #C41B23, titlu serif de cel mult 3 rânduri, fără badge-uri,
gradiente decorative sau umbre. Imaginile generate nu sunt folosite: o știre
fără fotografie reală potrivită primește un card tipografic.

Ordinea fotografiilor:
1. fotografia oficială din comunicatul sursei (og:image), doar pentru surse T1
   de pe lista albă, cu creditul instituției;
2. o fotografie reală de context din editorial/foto_context.json, doar când
   știrea e despre exact acel loc, cu mențiunea FOTO DE CONTEXT;
3. o ilustrație generată (Nano Banana, prin Gemini API), doar pentru secțiuni
   fără risc și doar dacă există secretul GEMINI_API_KEY: fără oameni, fără
   text, fără locuri reale recognoscibile, etichetată ILUSTRAȚIE pe card;
4. niciuna: card tipografic.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
FOTO_CONTEXT = ROOT / 'editorial' / 'foto_context.json'
USER_AGENT = 'ValceaClarBot/1.0 (+https://valceaclar.ro/despre/)'

ACCENT, HARTIE, CERNEALA, ALB = (196, 27, 35), (247, 246, 243), (20, 20, 20), (255, 255, 255)
GRI, GRI_DESCHIS, LINIE = (66, 66, 66), (92, 92, 92), (150, 146, 138)
SERIF_BOLD = ['/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf',
              '/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf']
SANS = ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
        '/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf']
SANS_BOLD = ['/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
             '/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf']
CHEMARE = 'Urmărește Vâlcea Clar pentru știrile din județ'
TAGLINE = 'Ce se întâmplă. Ce știm. Ce contează.'

# Cartoline variate, alese de Mihai pe 30 decembrie 2026: culoarea se schimbă zilnic, așezarea în fiecare luni.
# Urgențele rămân roșii și nu primesc fundal colorat; „VC.” nu se schimbă niciodată.
START_VARIAT = date(2027, 1, 4)
CULORI_ZILE = [(31, 58, 95), (30, 91, 58), (143, 86, 0), (122, 31, 61), (11, 94, 107), (168, 63, 14), (79, 59, 120)]
ASEZARI = ('clasic', 'banda', 'foto', 'titlu_sus')


def azi_ro() -> date:
    return datetime.now(ZoneInfo('Europe/Bucharest')).date()


def _urgenta(art: dict) -> bool:
    return (art.get('section') or '').upper() == 'URGENȚE'


def culoare_zi(art: dict, zi: date | None = None) -> tuple[int, int, int]:
    zi = zi or azi_ro()
    return ACCENT if zi < START_VARIAT or _urgenta(art) else CULORI_ZILE[zi.weekday()]


def asezare(art: dict, zi: date | None = None) -> str:
    zi = zi or azi_ro()
    if zi < START_VARIAT:
        return 'clasic'
    aleasa = ASEZARI[(zi - START_VARIAT).days // 7 % len(ASEZARI)]
    return 'clasic' if aleasa == 'banda' and _urgenta(art) else aleasa


# ---------------------------------------------------------------- fotografii

def _descarca(url: str, limita: int = 12_000_000) -> bytes:
    req = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read(limita)


def _imagine_buna(date: bytes) -> bool:
    """O fotografie, nu un logo: destul de mare, proporții normale, cu variație de culoare."""
    from PIL import Image, ImageStat
    try:
        img = Image.open(io.BytesIO(date))
        img.load()
    except Exception:
        return False
    w, h = img.size
    if w < 800 or h < 450 or not 0.6 <= w / h <= 2.2:
        return False
    stat = ImageStat.Stat(img.convert('L').resize((64, 64)))
    return stat.stddev[0] > 25


def og_image(html: str, baza: str) -> str | None:
    for prop in ('og:image', 'twitter:image'):
        m = re.search(r'<meta[^>]+(?:property|name)=["\']%s["\'][^>]*>' % re.escape(prop), html, re.I)
        if m:
            c = re.search(r'content=["\']([^"\']+)', m.group(0), re.I)
            if c and not re.search(r'logo|sigla|favicon|default|no-?im(g|age)|placeholder|/images/system/|_cat_', c.group(1), re.I):
                return urllib.parse.urljoin(baza, c.group(1).strip())
    return None


def _nume_sursa(art: dict) -> str:
    surse = art.get('surse') or []
    nume = (surse[0].get('name') if surse else '') or ''
    return re.split(r'\s+[—–-]\s+', nume)[0].strip() or 'sursa oficială'


def foto_oficiala(art: dict, descarca=_descarca) -> tuple[bytes, dict] | None:
    url = art.get('sursa_url') or ((art.get('surse') or [{}])[0].get('url'))
    if not url or not art.get('whitelist'):
        return None
    try:
        html = descarca(url, 3_000_000).decode('utf-8', 'replace')
    except Exception:
        return None
    # og:image întâi, apoi primele imagini mari din pagină (afișe, fotografii de eveniment).
    candidati = [c for c in [og_image(html, url)] if c]
    for src in re.findall(r'(?:src|data-src|data-lazy-src|data-orig-file|href)=["\']([^"\'\s]+?\.(?:jpe?g|png|webp))(?:\?[^"\']*)?["\']', html, re.I):
        if not re.search(r'logo|sigla|favicon|no-?im(g|age)|placeholder|icon|banner|flag|steag|preloader|sprite|/images/system/|_cat_', src, re.I):
            candidati.append(urllib.parse.urljoin(url, src))
    vazute = set()
    for img_url in candidati[:6]:
        if img_url in vazute:
            continue
        vazute.add(img_url)
        try:
            date = descarca(img_url)
        except Exception:
            continue
        if _imagine_buna(date):
            return date, {'tip': 'oficiala', 'credit': f'Foto: {_nume_sursa(art)}', 'sursa': img_url, 'url_imagine': img_url}
    return None


def foto_atasata(art: dict) -> tuple[bytes, dict] | None:
    """Poza pusă la dispoziție de sursă și salvată în repo (articol['foto']).

    Exemplu: pozele de meci ale CS Vâlcea 1924 de pe pagina de Facebook a clubului.
    {"fisier": "editorial/foto/x.jpg", "credit": "CS Vâlcea 1924", "sursa": "<postarea>", "legenda": "..."}
    """
    f = art.get('foto') or {}
    if not f.get('fisier') or not f.get('credit'):
        return None
    try:
        date = (ROOT / f['fisier']).read_bytes()
    except OSError:
        return None
    if not _imagine_buna(date):
        return None
    return date, {'tip': 'oficiala', 'credit': f'Foto: {f["credit"]}', 'sursa': f.get('sursa', ''),
                  'url_imagine': f['fisier'], 'legenda': f.get('legenda', ''), 'atasata': True}


def _in_sezon(f: dict, azi: date) -> bool:
    """Luna e printre cele din `luni` și, în ultima lună, nu a trecut ziua din `pana_la` (LL-ZZ)."""
    if f.get('luni') and azi.month not in f['luni']:
        return False
    luna, zi = map(int, f.get('pana_la', '0-0').split('-'))
    return azi.month != luna or azi.day <= zi


def _rotatie_oras(lista: list[dict], art: dict, azi: date) -> list[dict]:
    """Pozele generale ale orașului, în altă ordine pentru fiecare știre.

    Intră cele marcate `general` (vederea de bază) și `oras` (pozele de străzi și
    centru care merg pentru orice știre din Râmnicu Vâlcea), doar în lunile lor
    (`luni`: luminițele de Crăciun nu apar în iulie, copacii verzi nu apar iarna).
    Ordinea vine din id-ul știrii, deci site-ul, cardul și reel-ul aceleiași știri
    primesc aceeași poză, iar știri diferite primesc poze diferite.
    """
    pool = [f for f in lista if (f.get('general') or f.get('oras')) and _in_sezon(f, azi)]
    if not pool:
        return []
    cheie = art.get('id') or art.get('headline', '')
    start = int(hashlib.sha1(cheie.encode('utf-8')).hexdigest(), 16) % len(pool)
    return pool[start:] + pool[:start]


# Pozele cu biserici, mănăstiri și troițe merg doar la știrile despre biserică.
DESPRE_BISERICA = re.compile(r'biseric|mănăstir|manastir|\bschit|\bslujb|\bhram|parohi|\bpreot|episcop|troiț|pelerin', re.I)


def _se_potriveste_subiectul(f: dict, text: str) -> bool:
    return f.get('subiect') != 'biserica' or bool(DESPRE_BISERICA.search(text))


ZILE_FARA_REPETARE = 7


def _istoric_poze(articole: list[dict] | None = None) -> list[tuple[str, date, str]]:
    """(id-ul știrii, ziua publicării, poza) pentru pozele puse deja pe site."""
    if articole is None:
        try:
            articole = json.loads((ROOT / 'content' / 'articles.json').read_text(encoding='utf-8'))['articles']
        except (OSError, KeyError, json.JSONDecodeError):
            return []
    rezultat = []
    for a in articole:
        try:
            if a.get('image') and a.get('image_origin_url'):
                rezultat.append((a['id'], datetime.fromisoformat(a['published']).date(), a['image_origin_url']))
        except (KeyError, ValueError):
            continue
    return rezultat


def _adresa(f: dict) -> str:
    # Pozele proprii (fisier) se citesc din depozit la build, deci nu au un URL de sursă.
    return f.get('fisier') or f.get('url', '')


def _ordine_context(lista: list[dict], art: dict, azi: date, istoric: list[tuple[str, date, str]]) -> list[dict]:
    """Pozele potrivite știrii, de la prima alegere la ultima.

    Întâi locul exact, apoi subiectul (`tema`: pompieri, poliție, apă), apoi orașul prin rotație.
    În fiecare treaptă trec înainte pozele nefolosite în ultimele ZILE_FARA_REPETARE zile, iar o
    poză recentă se repetă doar dacă nu mai e alta potrivită.
    """
    text = f'{art.get("headline", "")} {art.get("dek", "")}'.lower()

    def in_text(f):
        return any(c.lower() in text for c in f.get('cuvinte', []))

    # Luminile de sărbători nu apar după ce se scot, nici la știrile despre acel loc.
    valabile = [f for f in lista if _se_potriveste_subiectul(f, text) and (not f.get('pana_la') or _in_sezon(f, azi))]
    folosite: dict[str, date] = {}
    for id_, zi, url in istoric:
        if id_ == art.get('id'):  # aceeași știre: site-ul, cardul și reel-ul au aceeași poză
            aleasa = [f for f in valabile if _adresa(f) == url]
            if aleasa:
                return aleasa + [f for f in _ordine_context(lista, art, azi, []) if f not in aleasa]
        elif zi <= azi:
            folosite[url] = max(zi, folosite.get(url, zi))

    exacte = [f for f in valabile if not f.get('general') and not f.get('tema') and in_text(f)]
    # La același loc: pozele proprii, apoi cele de sezon, apoi cele folosite cel mai demult.
    exacte.sort(key=lambda f: (not f.get('fisier'), not _in_sezon(f, azi), folosite.get(_adresa(f), date.min)))
    # Știrile de sport numesc orașul doar prin numele clubului: fără poze de subiect sau de oraș.
    sport = (art.get('section') or '').upper() == 'SPORT'
    teme = [] if sport else [f for f in valabile if f.get('tema') and in_text(f)]
    teme.sort(key=lambda f: folosite.get(_adresa(f), date.min))
    despre_oras = any(f.get('general') and in_text(f) for f in lista) or any(f.get('rezerva_oras') for f in exacte)
    oras = [] if sport or not despre_oras else [f for f in _rotatie_oras(lista, art, azi) if f not in exacte]

    def recenta(f):
        zi = folosite.get(_adresa(f))
        return zi is not None and (azi - zi).days < ZILE_FARA_REPETARE

    # O știre din alt loc (Brezoi) nu primește o poză din oraș doar ca să nu se repete a ei.
    if any(not f.get('rezerva_oras') and not f.get('oras') for f in exacte):
        trepte, rezerva = [exacte, teme], oras
    else:
        trepte, rezerva = [exacte, teme, oras], []
    toate = [f for t in trepte for f in t]
    noi = [f for f in toate if not recenta(f)]
    vechi = sorted((f for f in toate if recenta(f)), key=lambda f: folosite[_adresa(f)])
    return noi + vechi + rezerva


def foto_context(art: dict, descarca=_descarca, biblioteca: Path = FOTO_CONTEXT, azi: date | None = None,
                 istoric: list[tuple[str, date, str]] | None = None) -> tuple[bytes, dict] | None:
    if art.get('fara_foto_context'):
        return None
    try:
        lista = json.loads(biblioteca.read_text(encoding='utf-8'))['fotografii']
    except (FileNotFoundError, KeyError, json.JSONDecodeError):
        return None
    azi = azi or datetime.now(timezone.utc).date()
    for f in _ordine_context(lista, art, azi, _istoric_poze() if istoric is None else istoric):
        try:
            date_foto = (ROOT / f['fisier']).read_bytes() if f.get('fisier') else descarca(f['url'])
        except Exception:
            continue
        if _imagine_buna(date_foto):
            return date_foto, {'tip': 'context', 'credit': f['credit'], 'sursa': f.get('sursa') or f.get('url', ''),
                               'url_imagine': _adresa(f), 'marcaj': f'FOTO DE CONTEXT · {f["loc"]}, {f["an"]}'}
    return None


# Secțiunile în care o ilustrație nu poate fi confundată cu o fotografie a
# evenimentului și nu banalizează o tragedie. Urgențele și siguranța nu primesc.
SECTIUNI_ILUSTRATIE = {'UTIL', 'ADMINISTRAȚIE', 'ECONOMIE', 'BANI PUBLICI', 'ENERGIE', 'EDUCAȚIE', 'MEDIU',
                       'EVENIMENTE', 'CULTURĂ', 'MOBILITATE', 'LOCURI DE MUNCĂ', 'COMUNITATE', 'SPORT'}
MODEL_ILUSTRATIE = os.environ.get('GEMINI_IMAGE_MODEL', 'gemini-3.1-flash-image')


def prompt_ilustratie(art: dict) -> str:
    return (
        'Editorial illustration for a local news story. Topic, as context only: '
        f'"{art.get("dek") or art.get("headline")}". '
        'Style: calm conceptual still life of a few symbolic everyday objects, soft natural light, '
        'muted warm paper tones with a single deep red accent, generous empty space at the top. '
        'Strict rules: no people, no faces, no hands, no text, no letters, no numbers, no logos, '
        'no flags, no recognizable real buildings or landmarks, no emergency scenes, not photorealistic '
        'documentary style. It must read clearly as an illustration, not a photograph of the event.'
    )


def ilustratie(art: dict, cheie: str | None = None, trimite=None) -> tuple[bytes, dict] | None:
    cheie = cheie if cheie is not None else os.environ.get('GEMINI_API_KEY', '')
    if not cheie or (art.get('section') or '').upper() not in SECTIUNI_ILUSTRATIE:
        return None
    corp = {
        'contents': [{'parts': [{'text': prompt_ilustratie(art)}]}],
        'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': '4:5'}},
    }
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL_ILUSTRATIE}:generateContent'
    try:
        if trimite:
            raspuns = trimite(url, corp)
        else:
            req = urllib.request.Request(url, data=json.dumps(corp).encode(), method='POST', headers={
                'x-goog-api-key': cheie, 'Content-Type': 'application/json', 'User-Agent': USER_AGENT})
            with urllib.request.urlopen(req, timeout=120) as resp:
                raspuns = json.loads(resp.read().decode())
        for parte in raspuns['candidates'][0]['content']['parts']:
            date = (parte.get('inlineData') or parte.get('inline_data') or {}).get('data')
            if date:
                return base64.b64decode(date), {'tip': 'ilustratie', 'credit': 'Ilustrație generată cu AI',
                                                'marcaj': 'ILUSTRAȚIE', 'model': MODEL_ILUSTRATIE}
    except Exception as err:  # fără cheie în mesaj; doar tipul erorii
        print(f'Ilustrația nu s-a putut genera: {type(err).__name__}')
    return None


def alege_foto(art: dict, descarca=_descarca, genereaza=ilustratie) -> tuple[bytes, dict] | None:
    return foto_atasata(art) or foto_oficiala(art, descarca) or foto_context(art, descarca) or genereaza(art)


# ---------------------------------------------------------------- desen

def _font(candidati: list[str], marime: int):
    from PIL import ImageFont
    for cale in candidati:
        if Path(cale).is_file():
            return ImageFont.truetype(cale, marime)
    return ImageFont.load_default(size=marime)


def _rupe(d, text: str, font, latime: int, max_linii: int) -> list[str]:
    cuvinte, linii, linie = str(text).split(), [], ''
    for i, c in enumerate(cuvinte):
        proba = f'{linie} {c}'.strip()
        if d.textlength(proba, font=font) <= latime:
            linie = proba
            continue
        if linie:
            linii.append(linie)
        linie = c
        if len(linii) == max_linii:
            break
    if linie and len(linii) < max_linii:
        linii.append(linie)
    folosite = len(' '.join(linii).split())
    if folosite < len(cuvinte) and linii:
        ultima = linii[-1]
        while d.textlength(ultima + '…', font=font) > latime and ' ' in ultima:
            ultima = ultima.rsplit(' ', 1)[0]
        linii[-1] = ultima.rstrip(' ,.;:') + '…'
    return linii


def _potriveste(d, text: str, latime: int, max_linii: int, mare: int, mic: int):
    for marime in range(mare, mic - 1, -2):
        f = _font(SERIF_BOLD, marime)
        linii = _rupe(d, text, f, latime, max_linii)
        if not linii[-1].endswith('…'):
            return f, linii
    f = _font(SERIF_BOLD, mic)
    return f, _rupe(d, text, f, latime, max_linii)


def _marca(d, xy, marime: int, culoare, pe_foto: bool = False) -> int:
    """„VC.” cu punctul roșu pe aceeași linie de bază; alb pe fundal colorat, unde roșul nu s-ar vedea."""
    f = _font(SERIF_BOLD, marime)
    d.text(xy, 'VC', font=f, fill=culoare)
    d.text((xy[0] + d.textlength('VC', font=f), xy[1]), '.', font=f, fill=ALB if culoare == ALB and not pe_foto else ACCENT)
    return int(d.textlength('VC.', font=f))


def _decupeaza(img, marime):
    from PIL import Image
    img = img.convert('RGB')
    tinta, sursa = marime[0] / marime[1], img.width / img.height
    if sursa > tinta:
        w = int(img.height * tinta)
        img = img.crop(((img.width - w) // 2, 0, (img.width - w) // 2 + w, img.height))
    else:
        h = int(img.width / tinta)
        sus = int((img.height - h) * 0.4)  # păstrează mai mult din partea de sus a cadrului
        img = img.crop((0, sus, img.width, sus + h))
    return img.resize(marime, Image.Resampling.LANCZOS)


def _eticheta(d, text: str, x: int, y: int, marime: int = 21):
    f = _font(SANS_BOLD, marime)
    w = d.textlength(text, font=f)
    d.rectangle((x, y, x + w + 24, y + marime + 18), fill=ALB)
    d.text((x + 12, y + 8), text, font=f, fill=CERNEALA)


def _credit_pe_foto(d, text: str, dreapta: int, jos: int, marime: int = 19):
    f = _font(SANS, marime)
    w = d.textlength(text, font=f)
    d.rectangle((dreapta - w - 20, jos - marime - 14, dreapta, jos), fill=(20, 20, 20))
    d.text((dreapta - w - 10, jos - marime - 8), text, font=f, fill=(235, 235, 235))


def _card_tipografic(art: dict, W: int, H: int, M: int, culoare=ACCENT, stil: str = 'clasic'):
    """Fără fotografie reală: brief pe hârtie, aceeași gramatică a canonului."""
    from PIL import Image, ImageDraw
    plin = stil == 'banda'
    scris, slab, linie_c = (ALB, (240, 238, 232), (240, 238, 232)) if plin else (CERNEALA, GRI, LINIE)
    img = Image.new('RGB', (W, H), culoare if plin else HARTIE)
    d = ImageDraw.Draw(img)
    if stil == 'foto':
        d.rectangle((0, 0, 24, H), fill=culoare)
    elif stil == 'titlu_sus':
        d.rectangle((0, 0, W, 24), fill=culoare)
    sus = 84
    lat_marca = _marca(d, (M, sus), 34, scris)
    f_sec = _font(SANS_BOLD, 25)
    sectiune = (art.get('section') or 'ȘTIRI').upper()
    d.text((W - M - d.textlength(sectiune, font=f_sec), sus + 9), sectiune, font=f_sec, fill=scris)
    linie_y = sus + 66
    d.rectangle((M, linie_y, W - M, linie_y + 1), fill=linie_c)
    d.rectangle((M, linie_y - 2, M + min(80, lat_marca), linie_y + 4), fill=ALB if plin else culoare)
    f_t, linii = _potriveste(d, art['headline'], W - 2 * M, 5, int(W * 0.08), int(W * 0.058))
    y = linie_y + 96
    for linie in linii:
        d.text((M, y), linie, font=f_t, fill=scris)
        y += int(f_t.size * 1.14)
    y += 44
    f_dek = _font(SANS, int(W * 0.034))
    for linie in _rupe(d, art.get('dek', ''), f_dek, W - 2 * M, 5):
        if y > H - 190:
            break
        d.text((M, y), linie, font=f_dek, fill=slab)
        y += int(f_dek.size * 1.42)
    f_sub = _font(SANS, 23)
    d.rectangle((M, H - 128, W - M, H - 127), fill=linie_c)
    d.text((M, H - 98), 'valceaclar.ro', font=_font(SANS_BOLD, 25), fill=scris)
    d.text((W - M - d.textlength(TAGLINE, font=f_sub), H - 96), TAGLINE, font=f_sub, fill=slab if plin else GRI_DESCHIS)
    return img


def _card_clasic(art: dict, foto: tuple[bytes, dict], culoare):
    """Fotografie sus, brief editorial pe hârtie jos."""
    from PIL import Image, ImageDraw, ImageEnhance
    W, H, M = 1200, 1500, 76
    date, meta = foto
    h_foto = int(H * 0.55)
    img = Image.new('RGB', (W, H), HARTIE)
    img.paste(ImageEnhance.Contrast(_decupeaza(Image.open(io.BytesIO(date)), (W, h_foto))).enhance(1.03), (0, 0))
    d = ImageDraw.Draw(img)
    if meta.get('marcaj'):
        _eticheta(d, meta['marcaj'], M, h_foto - 66)
    _credit_pe_foto(d, meta['credit'], W, h_foto)
    loc_y = h_foto + 46
    d.rectangle((M, loc_y, M + 74, loc_y + 5), fill=culoare)
    rand_y = loc_y + 26
    lat = _marca(d, (M, rand_y), 31, CERNEALA)
    d.text((M + lat + 28, rand_y + 7), (art.get('section') or 'ȘTIRI').upper(), font=_font(SANS_BOLD, 24), fill=CERNEALA)
    f_dom = _font(SANS_BOLD, 22)
    d.text((W - M - d.textlength('valceaclar.ro', font=f_dom), rand_y + 9), 'valceaclar.ro', font=f_dom, fill=GRI_DESCHIS)
    linie_y = rand_y + 60
    d.rectangle((M, linie_y, W - M, linie_y + 1), fill=LINIE)
    f_t, linii = _potriveste(d, art['headline'], W - 2 * M, 3, 68, 46)
    y = linie_y + 40
    for linie in linii:
        d.text((M, y), linie, font=f_t, fill=CERNEALA)
        y += int(f_t.size * 1.12)
    f_dek = _font(SANS, 32)
    y += 18
    h_dek = int(f_dek.size * 1.32)
    # Cât încape deasupra subsolului: un termen sau o sumă tăiate cu „…” strică știrea.
    incap = max(2, (H - 96 - y) // h_dek)
    for linie in _rupe(d, art.get('dek', ''), f_dek, W - 2 * M, incap):
        d.text((M, y), linie, font=f_dek, fill=GRI)
        y += h_dek
    if y <= H - 84:  # chemarea se vede și când cardul e distribuit fără textul postării
        d.rectangle((M, H - 78, W - M, H - 77), fill=LINIE)
        d.text((M, H - 58), CHEMARE, font=_font(SANS_BOLD, 26), fill=culoare)
    return img


def _cap(d, art: dict, x: int, y: int, dreapta: int, culoare) -> None:
    lat = _marca(d, (x, y), 31, culoare)
    d.text((x + lat + 28, y + 7), (art.get('section') or 'ȘTIRI').upper(), font=_font(SANS_BOLD, 24), fill=culoare)
    f = _font(SANS_BOLD, 22)
    d.text((dreapta - d.textlength('valceaclar.ro', font=f), y + 9), 'valceaclar.ro', font=f, fill=culoare)


def _titlu_si_dek(d, art: dict, x: int, y: int, latime: int, jos: int, titlu, dek, mare: int = 68) -> int:
    """Titlul (cel mult 3 rânduri) și cât din dek încape până la `jos`."""
    f_t, linii = _potriveste(d, art['headline'], latime, 3, mare, 46)
    for linie in linii:
        d.text((x, y), linie, font=f_t, fill=titlu)
        y += int(f_t.size * 1.12)
    y += 18
    f_dek = _font(SANS, 32)
    h_dek = int(f_dek.size * 1.32)
    for linie in _rupe(d, art.get('dek', ''), f_dek, latime, max(1, (jos - y) // h_dek)):
        d.text((x, y), linie, font=f_dek, fill=dek)
        y += h_dek
    return y


def _card_variat(art: dict, foto: tuple[bytes, dict], culoare, stil: str):
    """Celelalte așezări: „banda” (text pe culoarea zilei), „foto” (fotografia pe tot cardul), „titlu_sus”."""
    from PIL import Image, ImageDraw, ImageEnhance
    W, H, M = 1200, 1500, 76
    date_foto, meta = foto
    y_foto, h_foto = {'banda': (0, 825), 'foto': (0, H), 'titlu_sus': (610, H - 610 - 84)}[stil]
    img = Image.new('RGB', (W, H), culoare if stil == 'banda' else HARTIE)
    poza = _decupeaza(Image.open(io.BytesIO(date_foto)), (W, h_foto))
    img.paste(ImageEnhance.Contrast(poza).enhance(1.03), (0, y_foto))
    d = ImageDraw.Draw(img)
    jos_foto = y_foto + h_foto
    f_chemare = _font(SANS_BOLD, 26)
    if stil == 'banda':
        slab = (240, 238, 232)
        _cap(d, art, M, 868, W - M, ALB)
        d.rectangle((M, 928, W - M, 929), fill=slab)
        _titlu_si_dek(d, art, M, 966, W - 2 * M, H - 92, ALB, slab)
        d.text((M, H - 60), CHEMARE, font=f_chemare, fill=ALB)
    elif stil == 'foto':
        x, sus, jos = 56, 900, H - 64
        d.rectangle((x, sus, W - x, jos), fill=HARTIE)
        d.rectangle((x, sus, x + 15, jos), fill=culoare)
        _cap(d, art, x + 56, sus + 36, W - x - 40, CERNEALA)
        _titlu_si_dek(d, art, x + 56, sus + 104, W - 2 * x - 96, jos - 72, CERNEALA, GRI, 62)
        d.text((x + 56, jos - 52), CHEMARE, font=f_chemare, fill=culoare)
        if meta.get('marcaj'):
            _eticheta(d, meta['marcaj'], x, sus - 58)
        _credit_pe_foto(d, meta['credit'], W, H)
        return img
    else:
        d.rectangle((0, 0, W, 20), fill=culoare)
        _cap(d, art, M, 60, W - M, CERNEALA)
        d.rectangle((M, 120, W - M, 121), fill=LINIE)
        _titlu_si_dek(d, art, M, 156, W - 2 * M, y_foto - 24, CERNEALA, GRI)
        d.rectangle((0, H - 84, W, H), fill=culoare)
        d.text((M, H - 60), CHEMARE, font=f_chemare, fill=ALB)
    if meta.get('marcaj'):
        _eticheta(d, meta['marcaj'], M, jos_foto - 66)
    _credit_pe_foto(d, meta['credit'], W, jos_foto)
    return img


def card_facebook(art: dict, foto: tuple[bytes, dict] | None, zi: date | None = None):
    """Facebook 1200x1500, în culoarea zilei și așezarea săptămânii."""
    culoare, stil = culoare_zi(art, zi), asezare(art, zi)
    if not foto:
        return _card_tipografic(art, 1200, 1500, 76, culoare, stil)
    if stil == 'clasic':
        return _card_clasic(art, foto, culoare)
    return _card_variat(art, foto, culoare, stil)


def card_instagram(art: dict, foto: tuple[bytes, dict] | None):
    """Instagram 1080x1350: copertă dominată de fotografie, cu marca discretă."""
    from PIL import Image, ImageDraw, ImageEnhance
    W, H, M = 1080, 1350, 72
    if not foto:
        return _card_tipografic(art, W, H, M)
    date, meta = foto
    baza = ImageEnhance.Contrast(_decupeaza(Image.open(io.BytesIO(date)), (W, H))).enhance(1.03).convert('RGBA')
    voal = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dv = ImageDraw.Draw(voal)
    start = int(H * 0.42)
    for y in range(start, H):  # gradient funcțional, doar ca textul să se citească
        p = (y - start) / (H - start)
        dv.line((0, y, W, y), fill=(0, 0, 0, int(10 + 220 * p ** 1.3)))
    for y in range(int(H * 0.14)):
        dv.line((0, y, W, y), fill=(0, 0, 0, int(80 * (1 - y / (H * 0.14)))))
    img = Image.alpha_composite(baza, voal)
    d = ImageDraw.Draw(img)
    sus = 64
    _marca(d, (M, sus), 30, ALB, pe_foto=True)
    f_sec = _font(SANS_BOLD, 24)
    sectiune = (art.get('section') or 'ȘTIRI').upper()
    d.text((W - M - d.textlength(sectiune, font=f_sec), sus + 6), sectiune, font=f_sec, fill=ALB)
    if meta.get('marcaj'):
        _eticheta(d, meta['marcaj'], M, sus + 58)
    f_t, linii = _potriveste(d, art['headline'], W - 2 * M, 3, 78, 46)
    f_dek = _font(SANS, 32)
    linii_dek = _rupe(d, art.get('dek', ''), f_dek, W - 2 * M, 2)
    h_t, h_d = int(f_t.size * 1.10), int(f_dek.size * 1.3)
    f_cr = _font(SANS, 20)
    y = H - 72 - 34 - len(linii) * h_t - (14 + len(linii_dek) * h_d)
    d.rectangle((M, y - 30, M + 70, y - 25), fill=ACCENT)
    for linie in linii:
        d.text((M, y), linie, font=f_t, fill=ALB)
        y += h_t
    y += 14
    for linie in linii_dek:
        d.text((M, y), linie, font=f_dek, fill=(238, 238, 238))
        y += h_d
    d.text((M, H - 62), meta['credit'], font=f_cr, fill=(210, 210, 210))
    d.text((W - M - d.textlength('valceaclar.ro', font=f_cr), H - 62), 'valceaclar.ro', font=f_cr, fill=(210, 210, 210))
    return img.convert('RGB')


def salveaza(img, cale: Path) -> Path:
    cale.parent.mkdir(parents=True, exist_ok=True)
    img.save(cale, 'JPEG', quality=92, optimize=True, progressive=True)
    return cale
