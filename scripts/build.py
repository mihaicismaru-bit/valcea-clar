#!/usr/bin/env python3
from pathlib import Path
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote
import html
import json
import os
import shutil
from tempfile import TemporaryDirectory
import unicodedata

import ghid_cultura
import ghid_fitness
import ghid_restaurante
import ghid_schi
import grafice
import verdict
import imobiliare
import indexnow
import prospetime
import scrie_ne
from media_assets import materialize_media

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '_site'
C = ROOT / 'content'
BASE = os.getenv('VALCEA_CLAR_BASE_PATH', '').rstrip('/')
PREVIEW = os.getenv('VALCEA_CLAR_PREVIEW', '') == '1'
SITE = 'https://valceaclar.ro'
AVAILABLE_MEDIA = set()


def load(name):
    return json.loads((C / name).read_text(encoding='utf-8'))


def h(value):
    return html.escape(str(value), quote=True)


def xh(value):
    return html.escape(str(value), quote=False)


def slugify(value):
    normalized = unicodedata.normalize('NFKD', str(value or ''))
    ascii_value = normalized.encode('ascii', 'ignore').decode('ascii').lower()
    cleaned = ''.join(ch if ch.isalnum() else '-' for ch in ascii_value)
    return '-'.join(part for part in cleaned.split('-') if part)


def parse_dt(value):
    try:
        dt = datetime.fromisoformat(str(value or '').replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.astimezone()
    except (TypeError, ValueError):
        return None


def sitemap_lastmod(value):
    dt = parse_dt(value)
    return dt.isoformat(timespec='seconds') if dt else ''


def u(path):
    path = '/' + str(path).lstrip('/')
    return (BASE + path) if BASE else path


def route_url(path='/'):
    path = '/' + str(path).lstrip('/')
    if path != '/' and not path.endswith('/'):
        path += '/'
    return SITE + path


def pretty_date(value):
    try:
        dt = datetime.fromisoformat(value)
        months = ['ianuarie', 'februarie', 'martie', 'aprilie', 'mai', 'iunie', 'iulie', 'august', 'septembrie', 'octombrie', 'noiembrie', 'decembrie']
        return f'{dt.day} {months[dt.month - 1]} {dt.year}, {dt:%H:%M}'
    except (TypeError, ValueError):
        return str(value or '')


def short_date(value):
    try:
        dt = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return str(value or '')
    months = ['ian.', 'feb.', 'mar.', 'apr.', 'mai', 'iun.', 'iul.', 'aug.', 'sept.', 'oct.', 'nov.', 'dec.']
    year = f' {dt.year}' if dt.year != datetime.now().year else ''
    return f'{dt.day} {months[dt.month - 1]}{year}, {dt:%H:%M}'


def story_href(article):
    return u('/stiri/' + h(article['id']) + '/')


def is_editorial_card(article):
    """Return True for social/editorial cards that must never render as site media."""
    if article.get('image_site_eligible') is False:
        return True
    fields = [
        article.get('image_caption'),
        article.get('image_credit'),
        article.get('image_rights_basis'),
        article.get('image_source_url'),
        article.get('image_origin_url'),
        article.get('image_fetch_url'),
        article.get('image_kind'),
        article.get('visual_type'),
        article.get('asset_type'),
    ]
    haystack = ' '.join(str(value or '').lower() for value in fields)
    markers = (
        'card editorial',
        'editorial card',
        'editorial_card',
        'social card',
        'social_card',
        'original_editorial_layout',
        '/social/editorial/',
        'social/editorial',
    )
    return any(marker in haystack for marker in markers)


def image_html(article, hero=False):
    name = article.get('image')
    if not name or name not in AVAILABLE_MEDIA or is_editorial_card(article):
        return ''
    caption = article.get('image_caption', 'Imagine de context din arhiva VÂLCEA CLAR.')
    provenance = ' data-photo-provenance="verified"' if article.get('image_provenance_status') == 'VERIFIED' else ''
    attribution = ''
    if provenance and article.get('image_credit'):
        credit = h(article['image_credit'])
        if article.get('image_source_url'):  # fotografiile proprii au doar credit
            credit = f'<a href="{h(article["image_source_url"])}" rel="nofollow noopener">{credit}</a>'
        attribution = f' · Foto: {credit}'
        if article.get('image_license_url'):
            attribution += f' · <a href="{h(article["image_license_url"])}" rel="nofollow noopener">Licență</a>'
    return (
        f'<figure class="story-media"{provenance}>'
        f'<img class="thumb" src="{u("/media/" + h(name))}" alt="{h(caption)}" loading="{"eager" if hero else "lazy"}">'
        f'<figcaption class="photo-note">{h(caption)}{attribution}</figcaption>'
        '</figure>'
    )


def video_html(article):
    """Videoclipul propriu al articolului: câmpul `video` = {"fisier": "editorial/reels/<id>.mp4", "legenda": "…"}."""
    video = article.get('video') or {}
    sursa = ROOT / str(video.get('fisier') or '')
    if not video.get('fisier') or not sursa.is_file():
        return ''
    nume = article['id'] + '.mp4'
    (OUT / 'video').mkdir(exist_ok=True)
    shutil.copy(sursa, OUT / 'video' / nume)
    legenda = video.get('legenda') or ''
    return (
        '<figure class="story-video">'
        f'<video controls playsinline preload="metadata" width="1080" height="1920" src="{u("/video/" + quote(nume))}#t=0.1" aria-label="{h(legenda)}"></video>'
        f'<figcaption class="photo-note">{h(legenda)}</figcaption></figure>'
    )


def reading_time(article):
    text = ' '.join(str(value or '') for value in article.get('paragraphs') or [])
    words = len(text.split())
    return max(1, round(words / 220))


# De la această dată știrile sunt scrise cu modelele din scripts/redactie.py; arhiva mai veche nu poartă nota.
REDACTARE_AI_DIN = '2026-12-10'


def nota_ai(article):
    if str(article.get('published') or '')[:10] < REDACTARE_AI_DIN:
        return ''
    return (
        '<p class="nota-ai">Text redactat cu inteligență artificială (Claude). '
        f'<a href="{u("/despre/")}#inteligenta-artificiala">Cum lucrăm</a></p>'
    )


def story_meta(article, compact=False):
    published = pretty_date(article.get('published'))
    updated_raw = article.get('updated') or article.get('updated_at') or article.get('modified')
    updated = pretty_date(updated_raw) if updated_raw and str(updated_raw) != str(article.get('published')) else ''
    minutes = reading_time(article)
    if compact:
        return f'<div class="meta"><time datetime="{h(article.get("published") or "")}">{h(short_date(article.get("published")))}</time> · {minutes} min</div>'
    parts = [
        '<span>Redacția VÂLCEA CLAR</span>',
        f'<span>Publicat {h(published)}</span>',
        f'<span>{minutes} min de citit</span>',
    ]
    if str(article.get('published') or '')[:10] >= REDACTARE_AI_DIN:
        parts.insert(1, f'<span><a href="{u("/despre/")}#inteligenta-artificiala">Text redactat cu AI</a></span>')
    if updated:
        parts.append(f'<span>Actualizat {h(updated)}</span>')
    return '<div class="story-meta">' + ''.join(parts) + '</div>'


PRODUCTS = {
    'PE SCURT',
    'CLARIFICĂM',
    'VERIFICAT',
    'CE URMEAZĂ',
    'VÂLCEA AZI',
    'WEEKEND CLAR',
    'DOSAR',
    'UNDE IEȘIM',
    'PROFIL/OAMENI',
    'ANCHETĂ',
    'PAMFLET/SATIRĂ',
}
PRODUCT_ALIASES = {
    'NEWS': 'VÂLCEA AZI',
    'STRAIGHT NEWS': 'VÂLCEA AZI',
    'BREAKING': 'VÂLCEA AZI',
    'SERVICE ALERT': 'PE SCURT',
    'SERVICE NEWS': 'PE SCURT',
    'EXPLAINER': 'CLARIFICĂM',
    'DECISION DIGEST': 'CLARIFICĂM',
    'FACT CHECK': 'VERIFICAT',
    'VERIFIED DATA': 'VERIFICAT',
    'VERIFICAT DIN DATE': 'VERIFICAT',
    'STATUS CHECK': 'CE URMEAZĂ',
    'WHAT HAPPENED NEXT': 'CE URMEAZĂ',
    'PROJECT TRACKER': 'CE URMEAZĂ',
    'PERMIT FOLLOWUP': 'CE URMEAZĂ',
    'UPCOMING EVENTS': 'UNDE IEȘIM',
    'EVENT GUIDE': 'UNDE IEȘIM',
    'MONEY TRACE': 'DOSAR',
    'DOSSIER': 'DOSAR',
    'PROFILE': 'PROFIL/OAMENI',
    'PEOPLE': 'PROFIL/OAMENI',
    'INVESTIGATION': 'ANCHETĂ',
    'SATIRE': 'PAMFLET/SATIRĂ',
    'PAMPHLET': 'PAMFLET/SATIRĂ',
    'WEEKEND': 'WEEKEND CLAR',
}
PRODUCT_SLUGS = {
    'PE SCURT': 'pe-scurt',
    'CLARIFICĂM': 'clarificam',
    'VERIFICAT': 'verificat',
    'CE URMEAZĂ': 'ce-urmeaza',
    'VÂLCEA AZI': 'valcea-azi',
    'WEEKEND CLAR': 'weekend-clar',
    'DOSAR': 'dosar',
    'UNDE IEȘIM': 'unde-iesim',
    'PROFIL/OAMENI': 'profil-oameni',
    'ANCHETĂ': 'ancheta',
    'PAMFLET/SATIRĂ': 'pamflet-satira',
}
PRODUCT_DESCRIPTIONS = {
    'PE SCURT': 'Informația esențială, verificată și pusă rapid în context.',
    'CLARIFICĂM': 'Explicăm ce rezultă din fapte și documente și separăm explicit ceea ce rămâne necunoscut.',
    'VERIFICAT': 'Afirmațiile și cifrele sunt confruntate cu sursele disponibile, iar limitele verificării rămân vizibile.',
    'CE URMEAZĂ': 'Urmărim pașii următori, termenele și întrebările care rămân deschise.',
    'WEEKEND CLAR': 'Selecție de idei și informații utile pentru timpul liber, verificate editorial.',
    'DOSAR': 'Context extins, documente, cronologie și legături între decizii, bani, proiecte și actori.',
    'UNDE IEȘIM': 'Ghid practic de evenimente și locuri, cu informațiile utile și data verificării.',
    'PROFIL/OAMENI': 'Un portret jurnalistic construit din fapte, context și contribuții relevante pentru comunitate.',
    'ANCHETĂ': 'Documentare aprofundată, cu trasabilitatea probelor și drept la replică acolo unde este necesar.',
    'PAMFLET/SATIRĂ': 'Text satiric bazat pe un nucleu factual verificat; exagerarea editorială este separată de fapte.',
}


def _product_token(value):
    return ' '.join(str(value or '').strip().upper().replace('_', ' ').replace('-', ' ').split())


def article_product(article):
    raw = (
        article.get('editorial_product')
        or article.get('product_type')
        or article.get('product')
        or article.get('format')
        or ''
    )
    token = _product_token(raw)
    # An explicit reader-facing product is authoritative. Internal writer
    # formats are aliases only; they must not erase a durable public product
    # already encoded in the canonical story identity.
    if token in PRODUCTS:
        return token

    story_id = str(article.get('id') or '').lower()
    conservative_markers = (
        ('pamflet', 'PAMFLET/SATIRĂ'),
        ('satira', 'PAMFLET/SATIRĂ'),
        ('ancheta', 'ANCHETĂ'),
        ('dosar', 'DOSAR'),
        ('profil-', 'PROFIL/OAMENI'),
        ('weekend-', 'WEEKEND CLAR'),
    )
    for marker, product in conservative_markers:
        if marker in story_id:
            return product

    if token in PRODUCT_ALIASES:
        return PRODUCT_ALIASES[token]
    return 'VÂLCEA AZI'


def product_slug(article):
    return PRODUCT_SLUGS[article_product(article)]


def product_path(product):
    return '/' + PRODUCT_SLUGS[product] + '/'


def section_slug(section):
    return slugify(section) or 'stiri'


def section_path(section):
    return '/sectiuni/' + section_slug(section) + '/'


def product_kicker(article):
    product = article_product(article)
    section = str(article.get('section') or 'ȘTIRI')
    return (
        '<div class="kicker product-kicker">'
        + (f'<span class="product-badge">{h(product)}</span>' if product != 'VÂLCEA AZI' else '')
        + f'<span class="section-badge">{h(section)}</span>'
        '</div>'
    )


def product_signpost(article):
    product = article_product(article)
    description = PRODUCT_DESCRIPTIONS.get(product)
    if not description:
        return ''
    return (
        f'<aside class="product-signpost" aria-label="Format editorial: {h(product)}">'
        f'<strong>{h(product)}</strong><span>{h(description)}</span></aside>'
    )


# Public section taxonomy: the archive grew 22 overlapping labels (UTIL,
# UTILITAR, UTILITATE...). Readers see these 8; old section URLs redirect.
SECTION_ALIASES = {
    'UTILITAR': 'UTIL', 'UTILITATE': 'UTIL', 'SERVICII': 'UTIL',
    'MOBILITATE': 'UTIL', 'SĂNĂTATE': 'UTIL',
    'BANI PUBLICI': 'ADMINISTRAȚIE',
    'LOCURI DE MUNCĂ': 'ECONOMIE', 'ENERGIE': 'ECONOMIE',
    'URGENȚE': 'SIGURANȚĂ',
    'PATRIMONIU': 'CULTURĂ',
    'WEEKEND CLAR': 'EVENIMENTE',
    'JUDEȚ': 'ACTUALITATE', 'COMUNITATE': 'ACTUALITATE', 'MEDIU': 'ACTUALITATE',
}


def public_section(value):
    section = str(value or 'ȘTIRI').strip()
    return SECTION_ALIASES.get(section, section)


article_payload = load('articles.json')
for _row in article_payload['articles']:
    if _row.get('section'):
        _row['section'] = public_section(_row['section'])
articles = sorted(
    article_payload['articles'],
    key=lambda a: (a.get('priority', 0), a.get('published', '')),
    reverse=True,
)
current_story_ids = [str(value) for value in article_payload.get('current_story_ids') or []]
current_story_set = set(current_story_ids)
current_articles = [article for article in articles if str(article.get('id') or '') in current_story_set]
if not current_articles and 'current_story_ids' not in article_payload:
    # Compatibility only for genuinely old snapshots that predate explicit
    # currentness. An explicit empty list is a valid zero-news state.
    current_articles = articles
legal = load('legal.json')
events_payload = load('events.json') if (C / 'events.json').exists() else {'events': []}
events = events_payload.get('events') or []
article_ids = {str(article.get('id') or '') for article in articles}
local_life = load('local_life.json') if (C / 'local_life.json').exists() else {}
sports = local_life.get('sports') or []
ghid = load('restaurante.json')
schi = load('schi.json')
# ce nu a mai fost regăsit la sursă în termen nu ajunge pe site
ghid['localuri'] = [prospetime.curat(row, datetime.now(ZoneInfo('Europe/Bucharest')).date()) for row in ghid['localuri']]
restaurants = ghid['localuri']
RECENZII_API = os.getenv('VALCEA_CLAR_RECENZII_API') or (load('site.json').get('recenzii') or {}).get('api') or ''
sali = [ghid_fitness.curat(row, datetime.now(ZoneInfo('Europe/Bucharest')).date()) for row in load('sali.json')['sali']]
LOCAL_TZ = ZoneInfo('Europe/Bucharest')
AZI = datetime.now(LOCAL_TZ).date()
cultura = load('cultura.json')
program_cultural = load('program_cultural.json')
agenda = ghid_cultura.agenda(program_cultural, cultura, [
    row for row in events if str(row.get('status') or '').lower() not in {'cancelled', 'past'}], AZI)
# o știre retrasă nu mai are pagină, deci evenimentul rămâne fără trimiterea spre ea
agenda = [{**row, 'stire': row.get('stire') if row.get('stire') in article_ids else None} for row in agenda]
locuri_culturale = ghid_cultura.locuri_la_zi(cultura, program_cultural, AZI)
css = (C / 'site.css').read_text(encoding='utf-8')
sections = []
for article in articles:
    section = article.get('section', 'ȘTIRI')
    if section not in sections and section != imobiliare.SECTIUNE:
        sections.append(section)


def related_articles(article, limit=4):
    """Cele mai noi știri: întâi din aceeași secțiune, apoi din restul site-ului."""
    section = article.get('section')
    candidates = [row for row in articles if row['id'] != article['id'] and row.get('section') != imobiliare.SECTIUNE]
    candidates.sort(key=lambda row: str(row.get('published') or ''), reverse=True)
    # cel mult două din aceeași secțiune, ca cititorul venit de pe Facebook să vadă și restul site-ului
    # și numai din ultima lună: altfel sub un concurs apar concursuri cu termenul trecut
    recent = (date.today() - timedelta(days=30)).isoformat()
    same = [row for row in candidates if row.get('section') == section and str(row.get('published') or '') >= recent][:2]
    rest = [row for row in candidates if row.get('section') != section]
    return (same + rest)[:limit]


def related_block(article):
    rows = ''.join(stream_story(row) for row in related_articles(article))
    if not rows:
        return ''
    return (
        '<section class="related-stories"><div class="section-head"><h2>Mai citește</h2></div>'
        f'<div class="story-stream">{rows}</div></section>'
    )


with TemporaryDirectory(prefix='valcea-verified-media-') as previous_build:
    previous_media = Path(previous_build) / 'media'
    if (OUT / 'media').is_dir():
        shutil.copytree(OUT / 'media', previous_media)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / 'assets').mkdir()
    (OUT / 'assets/site.css').write_text(css, encoding='utf-8')
    for name in ('icon.png', 'share.png'):
        shutil.copy(C / 'brand' / name, OUT / 'assets' / name)
    AVAILABLE_MEDIA = materialize_media(OUT / 'media', previous_media_dir=previous_media)

available_products = {article_product(article) for article in articles}
product_nav_order = [
    'VÂLCEA AZI', 'PE SCURT', 'CLARIFICĂM', 'VERIFICAT',
    'CE URMEAZĂ', 'DOSAR', 'UNDE IEȘIM', 'PROFIL/OAMENI', 'ANCHETĂ'
]
section_nav_order = [
    'ACTUALITATE', 'ADMINISTRAȚIE', 'ECONOMIE', 'SIGURANȚĂ',
    'UTIL', 'EDUCAȚIE', 'CULTURĂ', 'SPORT', 'EVENIMENTE'
]
topic_links = ''.join(
    f'<a href="{u(section_path(section))}">{h(section.replace("_", " ").title())}</a>'
    for section in section_nav_order if section in sections and section != 'EVENIMENTE'
)
nav = (
    '<div class="nav-stack">'
    '<nav class="nav nav-primary" aria-label="Navigație principală">'
    f'<a class="nav-latest" href="{u("/stiri/")}">Ultimele</a>'
    f'<a class="nav-event-link" href="{u("/unde-iesim/")}">Unde ieșim</a>'
    f'<a href="{u(imobiliare.RUTA)}">Imobiliare</a>'
    f'{topic_links}'
    '</nav>'
    '</div>'
)

# „Evenimente” rămâne în subsol: în meniu se confunda cu agenda din „Unde ieșim”.
# Formatele fără niciun articol nu apar în subsol; paginile lor rămân la aceeași adresă.
FOOTER_FORMATS = (
    ('/valcea-azi/', 'Vâlcea azi'), ('/pe-scurt/', 'Pe scurt'),
    ('/clarificam/', 'Clarificăm'), ('/verificat/', 'Verificat'),
    ('/ce-urmeaza/', 'Ce urmează'), ('/dosar/', 'Dosar'),
    ('/profil-oameni/', 'Profil/Oameni'), ('/ancheta/', 'Anchetă'),
)
EVENT_HREF = 'mailto:redactie@valceaclar.ro?subject=' + quote('Eveniment pentru agendă') + '&amp;body=' + quote(
    'Numele evenimentului:\nData și ora:\nLocul și localitatea:\nPreț sau intrare liberă:\nOrganizator:\nLink public (site, Facebook, bilete):\n')
RETELE = (
    ('Facebook', 'https://www.facebook.com/valceaclar'),
    ('Instagram', 'https://www.instagram.com/valceaclar/'),
    ('TikTok', 'https://www.tiktok.com/@valceaclar'),
)
WHATSAPP = scrie_ne.numar()
TIP_HREF = u(scrie_ne.RUTA) if WHATSAPP else 'mailto:redactie@valceaclar.ro?subject=Informa%C8%9Bie%20pentru%20V%C3%82LCEA%20CLAR'
footer_html = (
    '<footer class="site-footer"><div class="footer-grid">'
    '<div class="footer-about">'
    f'<a class="footer-brand" href="{u("/")}">VÂLCEA CLAR</a>'
    '<p>Știri locale din județul Vâlcea, cu sursele la vedere. Ce se întâmplă. Ce știm. Ce contează.</p>'
    f'<p><a class="footer-tip" href="{TIP_HREF}">Trimite o informație →</a></p>'
    '<p class="footer-mail"><a href="mailto:redactie@valceaclar.ro">redactie@valceaclar.ro</a></p>'
    + (f'<p class="footer-mail"><a href="{scrie_ne.legatura()}" rel="nofollow noopener">WhatsApp {scrie_ne.citibil(WHATSAPP)}</a></p>' if WHATSAPP else '') +
    '<p class="footer-social">' + ''.join(f'<a href="{url}" rel="noopener">{name}</a>' for name, url in RETELE) + '</p>'
    '</div>'
    '<nav aria-label="Secțiuni"><h2>Secțiuni</h2>'
    f'<a href="{u("/")}">Acasă</a><a href="{u("/stiri/")}">Ultimele știri</a>'
    + ''.join(
        f'<a href="{u(section_path(section))}">{h(section.title())}</a>'
        for section in section_nav_order if section in sections
    )
    + '</nav>'
    '<nav aria-label="Formate"><h2>Formate</h2>'
    + ''.join(f'<a href="{u(path)}">{h(label)}</a>' for path, label in FOOTER_FORMATS if label.upper() in available_products)
    + f'<a href="{u("/unde-iesim/")}">Unde ieșim</a>'
    f'<a href="{u(imobiliare.RUTA)}">Imobiliare</a></nav>'
    '<nav aria-label="Despre"><h2>Redacția</h2>'
    f'<a href="{u("/despre/")}">Despre</a>'
    f'<a href="{u("/pentru-firme/")}">Pentru firme și organizatori</a>'
    f'<a href="{u("/termeni/")}">Termeni</a>'
    f'<a href="{u("/confidentialitate/")}">Confidențialitate</a>'
    '</nav>'
    '</div></footer>'
)


def urmareste():
    """Invitația de a reveni: cei mai mulți cititori vin o dată, dintr-o postare."""
    return (
        '<aside class="urmareste"><div><strong>Știrile din Vâlcea, pe Facebook</strong>'
        '<p>Urmărește pagina și vezi știrile noi când apar. Ne vrei mai des și în Căutarea Google? '
        '<a href="https://www.google.com/preferences/favorites?q=valceaclar.ro" rel="noopener">Adaugă-ne la favorite</a>.</p></div>'
        f'<a class="buton" href="{RETELE[0][1]}" rel="noopener">Urmărește Vâlcea Clar</a></aside>'
    )


def _discutii():
    """Discuțiile de pe Facebook, puse la dispoziție la construirea site-ului. Nu stau în depozit: e public,
    iar istoricul lui ar păstra și comentariile șterse între timp. Fără fișier, articolele rămân neschimbate."""
    cale = os.environ.get('VALCEA_CLAR_DISCUTII', '')
    return json.loads(Path(cale).read_text(encoding='utf-8')) if cale and Path(cale).is_file() else {}


discutii = _discutii()


def discutie_facebook(article):
    """{"<id articol>": {"link", "numar", "alese": [{"text", "data"}]}}; autorii nu apar niciodată."""
    d = discutii.get(article['id'])
    if not d or not d['link'].startswith('https://www.facebook.com/'):
        return ''
    numar, alese = d.get('numar') or 0, d.get('alese') or []
    cate = f'{numar} {"comentariu" if numar == 1 else "de comentarii" if numar % 100 == 0 or numar % 100 > 19 else "comentarii"} pe Facebook'
    citate = ''.join(
        f'<li><blockquote>{h(c["text"])}</blockquote><small>Un cititor, pe Facebook · {h(short_date(c["data"]))}</small></li>'
        for c in alese)
    return (
        '<section class="discutie"><h2>' + ('Ce spun cititorii pe Facebook' if alese else 'Discuția de pe Facebook') + '</h2>'
        + (f'<ul>{citate}</ul>' if alese else '')
        + f'<p><a class="buton" href="{h(d["link"])}" rel="nofollow noopener">Comentează și tu</a>'
        + (f'<span>{cate}</span>' if numar else '') + '</p>'
        + ('<p class="discutie-nota">Comentarii alese automat, cu inteligență artificială. Sunt părerile cititorilor, nu informații verificate de noi. '
           '<a href="mailto:redactie@valceaclar.ro?subject=' + quote('Comentariu de pe Facebook') + '">Cere ștergerea unui comentariu</a></p>' if alese else '')
        + '</section>')


def shell(title, body, desc='Știri locale verificate din Vâlcea.', canonical_path='/', body_class=''):
    robots = '<meta name="robots" content="noindex,nofollow">' if PREVIEW else ''
    canonical = route_url(canonical_path)
    page_nav = nav.replace(f'href="{u(canonical_path)}"', f'href="{u(canonical_path)}" aria-current="page"')
    return f'''<!doctype html>
<html lang="ro">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">\n<meta name="theme-color" content="#f5f2ec">
<title>{h(title)}</title>
<meta name="description" content="{h(desc)}">
{robots}
<link rel="canonical" href="{h(canonical)}">
<meta property="og:site_name" content="VÂLCEA CLAR">
<meta property="og:title" content="{h(title)}">
<meta property="og:description" content="{h(desc)}">
<meta property="og:url" content="{h(canonical)}">
<link rel="icon" href="{u('/assets/icon.png')}" type="image/png">
<link rel="apple-touch-icon" href="{u('/assets/icon.png')}">
<link rel="stylesheet" href="{u('/assets/site.css')}">
</head>
<body class="theme-editorial-2026 {h(body_class)}">
<a class="skip" href="#main">Sari la conținut</a>
<header class="site-header">
  <div class="mast">
    <a class="brand" href="{u('/')}" aria-label="VÂLCEA CLAR, prima pagină">VÂLCEA CLAR</a>
    <div class="tag">Știri locale verificate · județul Vâlcea</div>
    <a class="tip-link" href="{TIP_HREF}">Trimite o informație</a>
  </div>
  {page_nav}
</header>
<main id="main">{body}</main>
{footer_html}
</body>
</html>'''


def mini_story(article):
    return (
        '<article class="rail-story">'
        f'{product_kicker(article)}'
        f'<strong><a href="{story_href(article)}">{h(article["headline"])}</a></strong>'
        f'{story_meta(article, True)}'
        '</article>'
    )


def stream_story(article):
    media = image_html(article) if article.get('image') else ''
    media_block = f'<div class="stream-media">{media}</div>' if media else ''
    no_media = ' no-media' if not media else ''
    return (
        f'<article class="stream-story{no_media}">'
        f'<div class="stream-copy">{product_kicker(article)}'
        f'<h3><a href="{story_href(article)}">{h(article["headline"])}</a></h3>'
        f'<p>{h(article["dek"])}</p>{story_meta(article, True)}</div>'
        f'{media_block}'
        '</article>'
    )


# Each current story appears once on the homepage: lead, rail, then the stream.
lead = current_articles[0] if current_articles else None
rail_articles = current_articles[1:4]
stream_articles = current_articles[4:]


def edition_status():
    latest = parse_dt(current_articles[0].get('published')) if current_articles else None
    fresh = bool(latest) and (datetime.now(LOCAL_TZ) - latest).days < 2
    label = 'Ediție continuă' if fresh else 'Ultima ediție'
    return (
        f'<div class="status"><b>{label}</b>'
        f'<div>Actualizat {h(short_date(current_articles[0].get("published")))}</div></div>'
    )

def local_today():
    return datetime.now(LOCAL_TZ).date().isoformat()


def next_sport():
    rows = [
        item for item in sports
        if str(item.get('status') or '').lower() == 'scheduled'
        and parse_dt(item.get('start'))
        and parse_dt(item.get('start')) >= datetime.now(LOCAL_TZ)
    ]
    rows.sort(key=lambda item: parse_dt(item.get('start')))
    return rows[0] if rows else None


def local_life_sections():
    # Filele fără date nu se mai arată: o filă goală arată ca o promisiune neținută.
    return [
        ('events', '/unde-iesim/', 'Evenimente', True),
        ('sport', '/unde-iesim/sport/', 'Sport', bool(sports)),
        ('cinema', ghid_cultura.RUTA_CINEMA, 'Cinema', True),
        ('teatru', ghid_cultura.RUTA_TEATRU, 'Teatru', True),
        ('concerte', ghid_cultura.RUTA_CONCERTE, 'Concerte', True),
        ('restaurants', '/unde-iesim/restaurante/', 'Restaurante', bool(restaurants)),
        ('daily-menu', '/unde-iesim/meniul-zilei/', 'Meniul zilei', bool(restaurants)),
        ('ski', ghid_schi.RUTA, 'Schi', ghid_schi.in_sezon(date.fromisoformat(local_today()))),
        ('fitness', ghid_fitness.RUTA, 'Fitness', bool(sali)),
    ]


def acces_rapid():
    """Pe prima pagină, scurtături spre ghidurile folosite zilnic, cele mai căutate întâi."""
    ordine = ['daily-menu', 'restaurants', 'events', 'cinema', 'teatru', 'ski', 'fitness', 'sport']
    ghiduri = {key: (path, label) for key, path, label, shown in local_life_sections() if shown}
    return (
        '<nav class="local-life-tabs acces-rapid" aria-label="Ghiduri utile">'
        + ''.join(f'<a href="{u(ghiduri[key][0])}">{h(ghiduri[key][1])}</a>' for key in ordine if key in ghiduri)
        + f'<a href="{u(imobiliare.RUTA)}">Prețuri la case</a></nav>'
    )


def local_life_tabs(active='events'):
    tabs = [(key, path, label) for key, path, label, shown in local_life_sections() if shown or key == active]
    return (
        '<nav class="local-life-tabs" aria-label="Ghid local">'
        + ''.join(
            f'<a class="{"is-active" if key == active else ""}" href="{u(path)}">{h(label)}</a>'
            for key, path, label in tabs
        )
        + '</nav>'
    )


def home_local_life():
    sport = next_sport()
    tiles = []

    for event in agenda[:4 if sport else 5]:
        # fără „azi”/„mâine”: pagina e statică și ar rămâne greșită până la următorul build
        detail = ' · '.join(part for part in [
            ghid_cultura.ziua_lunga(event['start']) + (f', {ghid_cultura.ora(event)}' if ghid_cultura.ora(event) else ''),
            ghid_cultura.nume_loc(event, locuri_culturale),
        ] if part)
        tiles.append((ghid_cultura.FELURI[event.get('fel', 'altele')].upper(), event['titlu'], detail, ghid_cultura.legatura(event, lambda path: path)))

    if sport:
        start = parse_dt(sport.get('start'))
        title = f'{sport.get("home")} – {sport.get("away")}'
        detail = ' · '.join(part for part in [
            str(sport.get('sport') or ''),
            start.strftime('%d %b · %H:%M') if start else '',
            str(sport.get('competition') or ''),
        ] if part)
        tiles.append(('SPORT', title, detail, '/unde-iesim/sport/'))

    filme = (program_cultural.get('cinema') or {}).get('filme') or {}
    pe_ecrane = {rand['film'] for zi in (program_cultural.get('cinema') or {}).get('zile') or []
                 if zi['zi'] >= AZI.isoformat() for rand in zi['filme']}
    if pe_ecrane:
        titluri = [filme[film]['titlu'] for film in filme if film in pe_ecrane]
        tiles.append(('CINEMA', ', '.join(titluri[:2]), f'{ghid_cultura.numar(len(titluri), "film", "filme")}, cu ore și bilete', ghid_cultura.RUTA_CINEMA))

    if not tiles:
        # fără nimic programat, secțiunea nu se mai arată goală pe prima pagină
        return ''
    return (
        '<section class="home-local-life home-events" aria-label="Vâlcea, în oraș">'
        '<div class="home-local-life-head"><div><span>Agenda VÂLCEA CLAR</span><h2>Vâlcea, în oraș</h2></div>'
        f'<a href="{u("/unde-iesim/")}">Vezi ghidul complet →</a></div>'
        + ((
            '<div class="home-local-life-grid">'
            + ''.join(
                '<a class="home-life-tile" href="' + (path if path.startswith('http') else u(path)) + '">'
                f'<span>{h(label)}</span><strong>{h(title)}</strong><small>{h(detail)}</small></a>'
                for label, title, detail, path in tiles
            )
            + '</div>'
        ) if tiles else '')
        + '</section>'
    )


# în sezon, esențialul de la Transalpina stă imediat după știrea principală
home_schi = (ghid_schi.caseta_acasa(u, os.environ.get('VALCEA_CLAR_SCHI', ghid_schi.DATE))
             if ghid_schi.in_sezon(date.fromisoformat(local_today())) else '')

if current_articles:
    home = (
        '<div data-layout="continuous-story-first">'
        + edition_status()
        + acces_rapid()
        + '<section class="lead-grid" aria-label="Principal">'
        '<article class="hero">'
        f'{image_html(lead, True)}'
        f'{product_kicker(lead)}'
        f'<h1><a href="{story_href(lead)}">{h(lead["headline"])}</a></h1>'
        f'<p class="dek">{h(lead["dek"])}</p>{story_meta(lead)}'
        '</article>'
        '<aside class="rail"><h2>Ultimele</h2>'
        + ''.join(mini_story(a) for a in rail_articles)
        + f'<a class="more-link" href="{u("/stiri/")}">Toate știrile →</a></aside>'
        '</section>'
        + home_schi
        + '<section class="section latest-section">'
        '<div class="section-head"><h2>În Vâlcea, acum</h2><a href="' + u('/stiri/') + '">Flux complet →</a></div>'
        '<div class="story-stream">' + ''.join(stream_story(a) for a in stream_articles) + '</div>'
        '</section>'
        + scrie_ne.invitatie_acasa()
        + home_local_life()
        + urmareste()
    )

    home += '</div>'
else:
    home = (
        '<div data-layout="continuous-story-first" data-current-story-count="0">'
        '<section class="zero-current-state" aria-label="Flux editorial curent">'
        '<div class="eyebrow">Flux editorial</div>'
        '<h1>Nicio știre curentă nu trece acum pragul editorial.</h1>'
        '<p>Preferăm un flux gol unei știri vechi, reciclate sau fără miză locală. Arhiva rămâne disponibilă, iar informațiile utile continuă în ghidul local.</p>'
        f'<p><a class="more-link" href="{u("/stiri/")}">Vezi fluxul curent →</a></p>'
        '</section>'
        + home_schi
        + home_local_life()
        + '</div>'
    )

(OUT / 'index.html').write_text(
    shell('VÂLCEA CLAR — Știri din Vâlcea', home, canonical_path='/'),
    encoding='utf-8',
)

latest_articles = sorted(current_articles, key=lambda row: str(row.get('published') or ''), reverse=True)
stiri_body = (
    '<div class="page-head"><h1 class="page-title">Ultimele știri</h1></div>'
    + (
        '<div class="story-stream archive-stream">' + ''.join(stream_story(a) for a in latest_articles) + '</div>'
        if latest_articles else
        '<div class="zero-current-state" data-current-story-count="0"><strong>Nu avem acum o știre nouă.</strong></div>'
    )
    + '<nav class="mai-vechi" aria-label="Știri mai vechi"><h2>Știri mai vechi, pe secțiuni</h2>'
    + ''.join(
        f'<a href="{u(section_path(section))}">{h(section.title())}</a>'
        for section in section_nav_order if section in sections
    )
    + '</nav>'
    + urmareste()
)


def write_route(path, text):
    directory = OUT / path.strip('/')
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'index.html').write_text(text, encoding='utf-8')


write_route('stiri', shell('Știri — VÂLCEA CLAR', stiri_body, canonical_path='/stiri/'))


def archive_page(title, description, page_articles, eyebrow='VÂLCEA CLAR'):
    rows = ''.join(stream_story(article) for article in page_articles)
    body = (
        f'<div class="page-head"><div class="eyebrow">{h(eyebrow)}</div>'
        f'<h1 class="page-title">{h(title)}</h1>'
        f'<p class="page-dek">{h(description)}</p></div>'
        f'<div class="story-stream archive-stream">{rows}</div>'
    )
    return body


def event_discovery_page():
    return ghid_cultura.pagina_agenda(agenda, program_cultural, locuri_culturale, u, local_life_tabs('events'), EVENT_HREF, urmareste())


def sports_page():
    rows = [item for item in sports if parse_dt(item.get('start')) and str(item.get('status') or '') != 'past']
    rows.sort(key=lambda item: parse_dt(item.get('start')))
    cards = []
    for item in rows:
        start = parse_dt(item.get('start'))
        cards.append(
            '<article class="sport-match">'
            f'<div class="sport-date"><strong>{start.day}</strong><span>{start.strftime("%b").upper()}</span><small>{start.strftime("%H:%M")}</small></div>'
            '<div class="sport-match-copy">'
            f'<div class="utility-eyebrow">{h(item.get("sport") or "Sport")} · {h(item.get("competition") or "")}</div>'
            f'<h2>{h(item.get("home") or "")} <span>–</span> {h(item.get("away") or "")}</h2>'
            f'<p>{h(item.get("venue") or item.get("locality") or "Locație de verificat")}</p>'
            f'<small>Verificat: {h(pretty_date(item.get("checked_at")))}</small>'
            '</div></article>'
        )
    body = (
        '<div class="utility-page"><div class="event-hero"><div class="eyebrow">Program local</div><h1>SPORT</h1>'
        '<p>Meciurile și competițiile cu interes local ridicat, separate de agenda culturală.</p></div>'
        + local_life_tabs('sport')
        + '<div class="utility-section-head"><h2>Următoarele meciuri importante</h2><span>Program, nu clasament editorial</span></div>'
        + ''.join(cards) + '</div>'
    )
    return body


def cinema_page():
    return ghid_cultura.pagina_cinema(program_cultural, agenda, locuri_culturale, u, local_life_tabs('cinema'), AZI)


def teatru_page():
    return ghid_cultura.pagina_fel(
        'TEATRU ȘI COMEDIE', 'Spectacole, stand-up și teatru pentru copii în Râmnicu Vâlcea.', ('teatru', 'comedie', 'copii'), 'teatru',
        agenda, locuri_culturale, u, local_life_tabs('teatru'), EVENT_HREF, urmareste())


def concerte_page():
    return ghid_cultura.pagina_fel(
        'CONCERTE', 'De la Filarmonică la rock și folk, tot ce se cântă live în Râmnicu Vâlcea.', ('concert', 'festival', 'petrecere'), 'concert',
        agenda, locuri_culturale, u, local_life_tabs('concerte'), EVENT_HREF, urmareste())


def restaurants_page():
    return ghid_restaurante.pagina_lista(ghid, RECENZII_API, u, local_life_tabs('restaurants'))


def daily_menu_page():
    return ghid_restaurante.pagina_meniul_zilei(
        ghid, u, local_life_tabs('daily-menu'), os.environ.get('VALCEA_CLAR_MENIURI', ghid_restaurante.MENIURI))


def fitness_page():
    return ghid_fitness.pagina_lista(sali, u, local_life_tabs('fitness'))


product_routes = []
for product in product_nav_order + ['WEEKEND CLAR', 'PAMFLET/SATIRĂ']:
    product_articles = [article for article in articles if article_product(article) == product and article.get('section') != imobiliare.SECTIUNE]
    if not product_articles:
        continue
    path = product_path(product)
    description = PRODUCT_DESCRIPTIONS.get(product, 'Materiale VÂLCEA CLAR selectate editorial.')
    page_body = event_discovery_page() if product == 'UNDE IEȘIM' else archive_page(product, description, product_articles, 'Format editorial')
    write_route(
        path,
        shell(f'{product} — VÂLCEA CLAR', page_body, description, path, 'event-discovery-page' if product == 'UNDE IEȘIM' else ''),
    )
    product_routes.append((path, product_articles))

if not any(path == '/unde-iesim/' for path, _ in product_routes):
    event_path = '/unde-iesim/'
    write_route(
        event_path,
        shell('UNDE IEȘIM — VÂLCEA CLAR', event_discovery_page(), PRODUCT_DESCRIPTIONS['UNDE IEȘIM'], event_path, 'event-discovery-page'),
    )
    product_routes.append((event_path, []))

local_life_routes = [
    ('/unde-iesim/sport/', 'SPORT — VÂLCEA CLAR', sports_page(), 'Programul meciurilor importante pentru publicul din Vâlcea.'),
    (ghid_cultura.RUTA_CINEMA, 'Program cinema Râmnicu Vâlcea: filme, ore, bilete — VÂLCEA CLAR', cinema_page(),
     'Filmele de azi și din zilele următoare la Cinema City Râmnicu Vâlcea, cu ore și bilete, și prețurile de la Cinema Geo Saizescu.'),
    (ghid_cultura.RUTA_TEATRU, 'Teatru în Râmnicu Vâlcea: program, prețuri, bilete — VÂLCEA CLAR', teatru_page(),
     'Spectacolele de teatru, stand-up și pentru copii din Râmnicu Vâlcea: Anton Pann, Ariel, Casa de Cultură a Sindicatelor.'),
    (ghid_cultura.RUTA_CONCERTE, 'Concerte în Râmnicu Vâlcea: program, prețuri, bilete — VÂLCEA CLAR', concerte_page(),
     'Concertele din Râmnicu Vâlcea: Filarmonica Ion Dumitrescu, Aby Stage Bar, Casa de Cultură a Sindicatelor.'),
    ('/unde-iesim/restaurante/', 'Restaurante din Vâlcea: adrese și telefoane — VÂLCEA CLAR', restaurants_page(),
     f'Unde mâncăm în Vâlcea: {len(restaurants)} de restaurante, pizzerii și puburi, cu adresă, telefon și hartă.'),
    ('/unde-iesim/meniul-zilei/', 'Meniul zilei în Râmnicu Vâlcea — VÂLCEA CLAR', daily_menu_page(),
     'Meniul zilei la restaurantele din Râmnicu Vâlcea: ce au publicat azi, prețuri și telefoane.'),
    (ghid_fitness.RUTA, 'Săli de fitness în Râmnicu Vâlcea și în județ: prețuri și program — VÂLCEA CLAR', fitness_page(),
     f'{ghid_fitness.numar_sali(len(sali))} din județul Vâlcea: fitness, pilates, yoga și kickboxing, cu preț, program, telefon și hartă.'),
]
for route, title, body, desc in local_life_routes:
    write_route(route, shell(title, body, desc, route, 'local-life-page'))

write_route(imobiliare.RUTA, shell(
    'Imobiliare în Vâlcea: vânzări și prețuri cerute — VÂLCEA CLAR',
    imobiliare.pagina(load('imobiliare.json'), articles, u, datetime.now(LOCAL_TZ).date()),
    'Câte case, apartamente și terenuri se vând în județul Vâlcea și ce prețuri se cer, lună de lună, cu surse.',
    imobiliare.RUTA, 'local-life-page'))

(OUT / 'assets/meniuri.js').write_text((C / 'meniuri.js').read_text(encoding='utf-8'), encoding='utf-8')
shutil.copytree(C / 'vendor/leaflet', OUT / 'assets/leaflet', dirs_exist_ok=True)
(OUT / 'assets/restaurante.js').write_text((C / 'restaurante.js').read_text(encoding='utf-8'), encoding='utf-8')
# lista de id-uri pe care serviciul de recenzii o acceptă
(OUT / 'assets/localuri.json').write_text(json.dumps([row['id'] for row in restaurants]), encoding='utf-8')
restaurant_routes = [f'{ghid_restaurante.RUTA}{row["id"]}/' for row in restaurants]
for row, route in zip(restaurants, restaurant_routes):
    write_route(route, shell(
        f'{row["nume"]}, {row["localitate"]}: telefon și adresă — VÂLCEA CLAR',
        ghid_restaurante.pagina_local(row, RECENZII_API, u, route_url(route), restaurants),
        f'{row["nume"]}: {ghid_restaurante.adresa(row)}. Telefon și hartă.',
        route, 'local-life-page'))

for loc, n in ghid_restaurante.localitati_principale(restaurants, ghid_restaurante.PAGINA_PROPRIE).items():
    route = ghid_restaurante.ruta_localitate(loc)
    write_route(route, shell(
        f'Restaurante în {loc}: adrese și telefoane — VÂLCEA CLAR',
        ghid_restaurante.pagina_lista(ghid, RECENZII_API, u, local_life_tabs('restaurants'), loc),
        f'Unde mâncăm în {loc}: {ghid_restaurante.numar_localuri(n)}, cu adresă, telefon și hartă.',
        route, 'local-life-page'))
    restaurant_routes.append(route)

# --- agenda culturală: pagina fiecărui eveniment și a fiecărei săli ---
(OUT / 'assets/cultura.js').write_text((C / 'cultura.js').read_text(encoding='utf-8'), encoding='utf-8')
cultura_routes = []
for row in agenda:
    if not row.get('id'):
        continue  # anunțat doar într-o știre: pagina lui e știrea
    route = f'{ghid_cultura.RUTA_EVENIMENT}{row["id"]}/'
    unde = ghid_cultura.nume_loc(row, locuri_culturale)
    write_route(route, shell(
        f'{row["titlu"]}, {ghid_cultura.ziua_lunga(row["start"])} — VÂLCEA CLAR',
        ghid_cultura.pagina_eveniment(row, agenda, locuri_culturale, u, route_url(route)),
        f'{row["titlu"]}: {ghid_cultura.ziua_lunga(row["start"])}{", ora " + ghid_cultura.ora(row) if ghid_cultura.ora(row) else ""}, {unde}. {ghid_cultura.pret_scurt(row)}.',
        route, 'local-life-page'))
    loc = next((item for item in locuri_culturale if item['id'] == row.get('loc')), None)
    (OUT / route.strip('/') / 'calendar.ics').write_text(ghid_cultura.calendar(row, loc, route_url(route)), encoding='utf-8', newline='')
    cultura_routes.append(route)
for loc in locuri_culturale:
    route = f'{ghid_cultura.RUTA_LOC}{loc["id"]}/'
    write_route(route, shell(
        f'{loc["nume"]}: program, bilete, telefon — VÂLCEA CLAR', ghid_cultura.pagina_loc(loc, agenda, locuri_culturale, u, route_url(route)),
        f'{loc["nume"]}, {loc["adresa"]}: ce urmează, prețuri, casa de bilete și telefon.', route, 'local-life-page'))
    cultura_routes.append(route)

# --- săli de fitness ---
(OUT / 'assets/sali.js').write_text((C / 'sali.js').read_text(encoding='utf-8'), encoding='utf-8')
sali_routes = [(f'{ghid_fitness.RUTA}{row["id"]}/', f'{row["nume"]}, {row["localitate"]}: preț, program și telefon — VÂLCEA CLAR',
                ghid_fitness.pagina_sala(row, u, route_url(f'{ghid_fitness.RUTA}{row["id"]}/'), sali),
                f'{row["nume"]}: {ghid_fitness.adresa(row)}. Program, prețuri, dotări și telefon, cu sursa fiecăreia.') for row in sali]
# fără cel puțin două prețuri proaspete nu e nimic de comparat
if sum(bool((row.get('preturi') or {}).get('luna')) for row in sali) > 1:
    sali_routes.append((ghid_fitness.RUTA_PRETURI, 'Cât costă sala de fitness în Vâlcea: prețuri comparate — VÂLCEA CLAR',
                        ghid_fitness.pagina_preturi(sali, u),
                        'Abonamente la sălile din Râmnicu Vâlcea și din județ, comparate: o lună, un an, o ședință, elevi și studenți.'))
for route, title, body, desc in sali_routes:
    write_route(route, shell(title, body, desc, route, 'local-life-page'))

# --- schi: datele de zi cu zi le citește browserul din schi.json ---
(OUT / 'assets/schi.js').write_text((C / 'schi.js').read_text(encoding='utf-8'), encoding='utf-8')
schi_date = os.environ.get('VALCEA_CLAR_SCHI', ghid_schi.DATE)
schi_stiri = {row['id']: ghid_schi.stiri(row, articles, date.fromisoformat(local_today()), parse_dt, story_href) for row in schi['statiuni']}
schi_routes = [(
    ghid_schi.RUTA, 'Schi la Transalpina și Rânca azi: pârtii, zăpadă, prețuri — VÂLCEA CLAR',
    ghid_schi.pagina_comparatie(schi, u, local_life_tabs('ski'), schi_stiri['transalpina'], schi_date),
    'Transalpina sau Rânca? Pârtii deschise, vremea, drumurile, skipass și închirieri, comparate azi.')]
schi_routes += [(
    ghid_schi.ruta(row), f'Schi la {row["nume"]}: pârtii, webcam, vreme și prețuri azi — VÂLCEA CLAR',
    ghid_schi.pagina_statiune(row, schi, u, local_life_tabs('ski'), schi_stiri[row['id']], schi_date),
    f'{row["nume"]} azi: starea pârtiilor, camere live, prognoza, drumul, prețuri la skipass și echipament, unde mâncăm.')
    for row in schi['statiuni']]
for route, title, body, desc in schi_routes:
    write_route(route, shell(title, body, desc, route, 'local-life-page'))

section_routes = []
for section in sections:
    section_articles = [article for article in articles if article.get('section') == section]
    if not section_articles:
        continue
    path = section_path(section)
    title = section.replace('_', ' ').title()
    description = f'Știri și explicații VÂLCEA CLAR din secțiunea {title}.'
    write_route(
        path,
        shell(f'{title} — VÂLCEA CLAR', archive_page(title, description, section_articles, 'Secțiune'), description, path),
    )
    section_routes.append((path, section_articles))

# Old section URLs (before the taxonomy was merged) keep working as redirects.
for old_section, new_section in SECTION_ALIASES.items():
    if section_slug(old_section) == section_slug(new_section):
        continue
    target = route_url(section_path(new_section))
    write_route(
        section_path(old_section),
        '<!doctype html><html lang="ro"><head><meta charset="utf-8">'
        '<meta name="robots" content="noindex">'
        f'<link rel="canonical" href="{h(target)}">'
        f'<meta http-equiv="refresh" content="0; url={h(target)}">'
        f'<title>{h(new_section.title())} — VÂLCEA CLAR</title></head>'
        f'<body><a href="{h(target)}">{h(new_section.title())}</a></body></html>',
    )


# Ghidul propus sub articol. Secțiunea SIGURANȚĂ lipsește intenționat: sub un accident nu recomandăm restaurante.
GHID_PE_SECTIUNE = {
    'SPORT': (ghid_fitness.RUTA, 'Săli de fitness în Vâlcea', f'{ghid_fitness.numar_sali(len(sali))}, cu prețuri, program și telefon'),
    **dict.fromkeys(('CULTURĂ', 'EVENIMENTE'), ('/unde-iesim/', 'Ce mai e în Vâlcea', f'{ghid_cultura.numar(len(agenda), "eveniment", "evenimente")}, cu ore, prețuri și bilete')),
    **dict.fromkeys(('ADMINISTRAȚIE', 'ECONOMIE'), (imobiliare.RUTA, 'Cât costă o locuință în Vâlcea', 'Vânzări și prețuri cerute, cu surse')),
    **dict.fromkeys(('UTIL', 'EDUCAȚIE', 'ACTUALITATE'), (
        ghid_restaurante.RUTA, 'Unde mâncăm în Vâlcea', f'{ghid_restaurante.numar_localuri(len(restaurants))}, cu telefon și hartă')),
}


def ghid_potrivit(article):
    if article.get('section') not in GHID_PE_SECTIUNE:
        return ''
    path, title, detail = GHID_PE_SECTIUNE[article['section']]
    return (
        f'<a class="ghid-propus" href="{u(path)}"><span>Ghidurile Vâlcea Clar</span>'
        f'<strong>{h(title)} →</strong><small>{h(detail)}</small></a>'
    )


for article in articles:
    canonical_path = '/stiri/' + article['id'] + '/'
    canonical = route_url(canonical_path)
    fb = 'https://www.facebook.com/sharer/sharer.php?u=' + quote(canonical, safe='')
    wa = 'https://wa.me/?text=' + quote(article['headline'] + ' ' + canonical, safe='')
    mail = 'mailto:?subject=' + quote(article['headline']) + '&body=' + quote(canonical)
    paragraphs = grafice.corp_articol(article)
    article_media_html = image_html(article, True)
    article_media_block = f'<div class="article-media">{article_media_html}</div>' if article_media_html else ''
    sources = ''.join(
        f'<li><a href="{h(source["url"])}" rel="nofollow noopener">{h(source["name"])}</a></li>'
        for source in article['sources']
    )
    product = article_product(article)
    product_class = product_slug(article)
    body = (
        f'<article class="article article--{h(product_class)}" data-product="{h(product)}">'
        f'<a class="back top-back" href="{u("/stiri/")}">← Ultimele știri</a>'
        f'{product_kicker(article)}'
        f'<h1>{h(article["headline"])}</h1>'
        f'<p class="dek">{h(article["dek"])}</p>{story_meta(article)}'
        f'{article_media_block}'
        f'{product_signpost(article)}'
        f'{verdict.verdict_html(article, u("/despre/") + "#verificari")}'
        f'<div class="article-body">{paragraphs}</div>'
        f'{video_html(article)}'
        '<div class="share-bar" aria-label="Distribuie articolul"><span>Trimite mai departe</span>'
        f'<a href="{h(fb)}" rel="nofollow noopener">Facebook</a>'
        f'<a href="{h(wa)}" rel="nofollow noopener">WhatsApp</a>'
        f'<a href="{h(mail)}">Email</a></div>'
        f'{discutie_facebook(article)}'
        f'<section class="sources"><h2>Surse și documente</h2><p>Materialul este construit pe surse identificabile. Linkurile de mai jos permit verificarea informațiilor.</p><ul>{sources}</ul>{nota_ai(article)}</section>'
        f'{scrie_ne.invitatie_articol(article["headline"], canonical)}'
        f'{related_block(article)}'
        f'{ghid_potrivit(article)}'
        f'{urmareste()}'
        f'<a class="back" href="{u("/stiri/")}">Toate știrile →</a>'
        '</article>'
    )
    write_route(
        'stiri/' + article['id'],
        shell(article['headline'] + ' — VÂLCEA CLAR', body, article['dek'], canonical_path, f'article-page product-{product_class}'),
    )

about = (
    '<div class="legal article"><div class="kicker">Despre publicație</div><h1>VÂLCEA CLAR</h1>'
    '<p class="dek">VÂLCEA. CLAR. — Ce se întâmplă. Ce știm. Ce contează.</p>'
    '<section><h2>Principiul editorial</h2><p>Separăm faptele confirmate de interpretări, folosim documente și surse identificabile și marcăm explicit limitele informației disponibile.</p></section>'
    '<section><h2>Publicare continuă</h2><p>Fluxul este actualizat pe măsură ce apar informații relevante.</p></section>'
    '<section id="inteligenta-artificiala"><h2>Cum folosim inteligența artificială</h2>'
    '<p>Știrile sunt redactate cu ajutorul inteligenței artificiale. Folosim modelele Claude, făcute de compania Anthropic: '
    'Claude Haiku 5.5 caută și sortează informațiile, iar Claude Sonnet 5.5 scrie textul și îl compară apoi cu sursele.</p>'
    '<p>Și inteligența artificială poate greși. De aceea sursele sunt la finalul fiecărei știri, iar greșelile le poți semnala la '
    '<a href="mailto:redactie@valceaclar.ro">redactie@valceaclar.ro</a>.</p></section>'
    + verdict.scara_html() +
    '<section id="corecturi"><h2>Corecturi</h2><p>Când o greșeală se confirmă, corectăm articolul cât mai repede. '
    'Trimite linkul și ce e greșit la <a href="mailto:redactie@valceaclar.ro?subject=Corectur%C4%83">redactie@valceaclar.ro</a>.</p></section>'
    '<section id="contact"><h2>Contact</h2><p>VÂLCEA CLAR este o publicație locală online despre județul Vâlcea. Articolele sunt semnate de redacție.</p>'
    '<p>Scrie-ne la <a href="mailto:redactie@valceaclar.ro">redactie@valceaclar.ro</a>. Ne găsești și pe '
    + ', '.join(f'<a href="{h(adresa)}" rel="noopener">{h(nume)}</a>' for nume, adresa in RETELE) + '.</p></section></div>'
)
write_route('despre', shell('Despre — VÂLCEA CLAR', about, canonical_path='/despre/'))

firme = (
    '<div class="legal article"><h1>Pentru firme și organizatori</h1>'
    '<p class="dek">Cum apari corect în ghidurile Vâlcea Clar și cum ne trimiți noutăți. Toate cele de mai jos sunt gratuite.</p>'
    '<section><h2>Ai un restaurant, o pizzerie sau un pub</h2>'
    f'<p>Caută-ți localul în <a href="{u(ghid_restaurante.RUTA)}">ghidul de restaurante</a>. Dacă lipsește ori telefonul, adresa sau programul sunt greșite, scrie-ne și corectăm. '
    f'Dacă publici zilnic meniul pe Instagram, îl putem prelua în pagina <a href="{u(ghid_restaurante.RUTA_MENIU)}">Meniul zilei</a>. Locul în listă nu se cumpără.</p>'
    f'<p><a class="buton" href="mailto:redactie@valceaclar.ro?subject={quote("Localul meu în ghid")}">Scrie-ne despre local</a></p></section>'
    '<section><h2>Ai o sală de fitness sau un studio</h2>'
    f'<p>Caută-ți sala în <a href="{u(ghid_fitness.RUTA)}">ghidul sălilor</a>. Cei mai mulți caută prețul și programul: trimite-ni-le împreună cu linkul unde le-ai publicat. '
    'Dacă le schimbi pe site sau pe Instagram, le actualizăm și noi.</p>'
    f'<p><a class="buton" href="mailto:redactie@valceaclar.ro?subject={quote("Sala mea în ghid")}">Scrie-ne despre sală</a></p></section>'
    '<section><h2>Organizezi un eveniment</h2>'
    f'<p>Trimite-ne data, locul și un link public, iar noi îl verificăm înainte să apară în <a href="{u("/unde-iesim/")}">agendă</a>.</p>'
    f'<p><a class="buton" href="{EVENT_HREF}">Trimite evenimentul</a></p></section>'
    '<section><h2>Ai un comunicat de presă</h2>'
    '<p>Redacția decide ce devine știre. Trimiterea unui comunicat nu garantează publicarea.</p>'
    f'<p><a class="buton" href="mailto:redactie@valceaclar.ro?subject={quote("Comunicat de presă")}">Trimite comunicatul</a></p></section>'
    '<section><h2>Reclamă</h2>'
    '<p>Acum nu publicăm reclamă plătită. Știrile și locurile în ghiduri nu sunt de vânzare.</p></section></div>'
)
write_route('pentru-firme', shell(
    'Pentru firme și organizatori — VÂLCEA CLAR', firme,
    'Cum apar localurile și evenimentele în ghidurile Vâlcea Clar și cum trimiți un comunicat.', '/pentru-firme/'))

if WHATSAPP:
    write_route(scrie_ne.RUTA.strip('/'), shell(
        'Trimite o informație — VÂLCEA CLAR', scrie_ne.pagina(u),
        'Cum trimiți redacției Vâlcea Clar o informație, o poză sau un document, pe WhatsApp ori pe e-mail.', scrie_ne.RUTA))
    sectiuni = legal['confidentialitate']['sections']
    sectiuni.insert(next(i for i, sec in enumerate(sectiuni) if sec[0] == 'Comunicate primite pe e-mail'), scrie_ne.CONFIDENTIALITATE)

for slug in ['termeni', 'confidentialitate']:
    item = legal[slug]
    body = (
        '<div class="legal article">'
        f'<h1>{h(item["title"])}</h1><p class="dek">{h(item.get("dek", ""))}</p>'
        + ''.join(f'<section><h2>{h(sec[0])}</h2><p>{h(sec[1])}</p></section>' for sec in item['sections'])
        + '</div>'
    )
    write_route(slug, shell(item['title'] + ' — VÂLCEA CLAR', body, canonical_path='/' + slug + '/'))

(OUT / 'robots.txt').write_text(
    'User-agent: *\nDisallow: /\n' if PREVIEW else (
        'User-agent: *\nAllow: /\n'
        'Sitemap: https://valceaclar.ro/sitemap.xml\n'
        'Sitemap: https://valceaclar.ro/news-sitemap.xml\n'
    ),
    encoding='utf-8',
)

if not PREVIEW:
    (OUT / f'{indexnow.CHEIE}.txt').write_text(indexnow.CHEIE, encoding='utf-8')

latest_published = max((parse_dt(article.get('published')) for article in articles if parse_dt(article.get('published'))), default=None)
latest_value = latest_published.isoformat(timespec='seconds') if latest_published else ''

sitemap_entries = [
    ('/', latest_value),
    ('/stiri/', latest_value),
    ('/despre/', ''),
    ('/pentru-firme/', ''),
    ('/termeni/', ''),
    ('/confidentialitate/', ''),
]
if WHATSAPP:
    sitemap_entries.append((scrie_ne.RUTA, ''))
for path, page_articles in product_routes + section_routes:
    page_dates = [parse_dt(article.get('published')) for article in page_articles]
    page_dates = [value for value in page_dates if value]
    page_lastmod = max(page_dates).isoformat(timespec='seconds') if page_dates else ''
    sitemap_entries.append((path, page_lastmod))
for route, _, _, _ in local_life_routes:
    sitemap_entries.append((route, latest_value))
sitemap_entries.append((imobiliare.RUTA, ''))
sitemap_entries.extend((route, '') for route in restaurant_routes + cultura_routes + [row[0] for row in sali_routes + schi_routes])
for article in articles:
    sitemap_entries.append((f'/stiri/{article["id"]}/', sitemap_lastmod(article.get('published'))))

seen_paths = set()
unique_entries = []
for path, lastmod in sitemap_entries:
    if path in seen_paths:
        continue
    seen_paths.add(path)
    unique_entries.append((path, lastmod))

sitemap_xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
]
for path, lastmod in unique_entries:
    sitemap_xml.append('<url>')
    sitemap_xml.append(f'<loc>{xh(SITE + path)}</loc>')
    if lastmod:
        sitemap_xml.append(f'<lastmod>{xh(lastmod)}</lastmod>')
    sitemap_xml.append('</url>')
sitemap_xml.append('</urlset>')
(OUT / 'sitemap.xml').write_text(''.join(sitemap_xml), encoding='utf-8')

# O știre IMOBILIARE mai nouă nu trebuie să scoată din news-sitemap știrile din fluxul principal.
latest_news = max((parse_dt(article.get('published')) for article in articles
                   if parse_dt(article.get('published')) and article.get('section') != imobiliare.SECTIUNE), default=None)
news_cutoff = latest_news - timedelta(days=2) if latest_news else None
news_articles = [
    article for article in articles
    if parse_dt(article.get('published')) and article.get('section') != imobiliare.SECTIUNE
    and (news_cutoff is None or parse_dt(article.get('published')) >= news_cutoff)
]
news_xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">',
]
for article in news_articles:
    published = sitemap_lastmod(article.get('published'))
    news_xml.extend([
        '<url>',
        f'<loc>{xh(SITE + "/stiri/" + article["id"] + "/")}</loc>',
        '<news:news>',
        '<news:publication><news:name>VÂLCEA CLAR</news:name><news:language>ro</news:language></news:publication>',
        f'<news:publication_date>{xh(published)}</news:publication_date>',
        f'<news:title>{xh(article["headline"])}</news:title>',
        '</news:news>',
        '</url>',
    ])
news_xml.append('</urlset>')
(OUT / 'news-sitemap.xml').write_text(''.join(news_xml), encoding='utf-8')

print(
    f'Built {len(unique_entries)} indexed routes; {len(news_articles)} Google News sitemap stories; '
    f'{len(list((OUT / "media").glob("*.webp")))} local images; base={BASE or "/"}; preview={PREVIEW}.'
)
