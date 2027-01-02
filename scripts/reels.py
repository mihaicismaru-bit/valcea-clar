#!/usr/bin/env python3
"""Reels VÂLCEA CLAR: un videoclip vertical pentru cele mai importante știri ale zilei,
publicat ca Reel pe pagina de Facebook și pe Instagram și, cu "tiktok": true în
editorial/reels.json, pe TikTok (prin Buffer).

    python3 scripts/reels.py proba --id <articol> --iesire reels/   # doar videoclipul
    python3 scripts/reels.py posteaza --stare stare --iesire reels/ # alege, face, publică
    python3 scripts/reels.py rezumat --stare stare --iesire reels/  # „Vâlcea, pe scurt”, seara

Reguli:
- doar știri cu fotografie reală (fotografia verificată a articolului de pe site,
  apoi fotografia oficială a sursei sau o fotografie de context reală), cu credit;
  fără ilustrații AI, fără voce, fără fețe generate;
- cel mult `max_pe_zi` Reels pe zi (ora României) și unul pe rulare. Locurile se deschid
  treptat (vezi `locuri`), ca știrile de ieri să nu le ia pe toate dimineața;
- întâi știrile din ultimele 3 ore, apoi după
  interes (evenimentele concrete întâi, bilanțurile la urmă), secțiune (urgențe și
  siguranță întâi) și apoi cele mai noi;
- nu aceeași fotografie ca într-un Reel din ultimele ORE_FOTO_DIFERITA ore: pe 25 decembrie 2026,
  al doilea Reel cu aceeași poză, la 45 de minute, a rămas la 1–3 vizualizări pe Facebook (primul: 687);
- o intrare cu `doar_reel` în editorial/social nu are articol și nici postare foto, doar Reel;
- dacă există editorial/reels/<id>.mp4, se publică acel videoclip pregătit (ex. o urare), cu
  textul din câmpul `reel`, fără eticheta seriei de știri;
- când Instagram refuză încărcarea, Reel-ul se reia mai târziu doar acolo (vezi `reia_instagram`);
- nimic noaptea (23–7), ca știrile vechi să nu consume locurile zilei la o oră fără public;
- nimic dacă editorial/reels.json are "activ": false sau există sync/pauza.

Evidența stă în <stare>/reels.json pe ramura redactie-stare. Videoclipul se
urcă direct la Meta (încărcare reluabilă), deci nu trebuie găzduit nicăieri.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buffer  # noqa: E402
import social  # noqa: E402
import social_vizual  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'editorial' / 'reels.json'
PREGATITE = ROOT / 'editorial' / 'reels'
ARTICOLE = ROOT / 'content' / 'articles.json'
RUPLOAD = 'https://rupload.facebook.com'
ORA_RO = ZoneInfo('Europe/Bucharest')
MAX_VECHIME_ORE = 24
ORE_PROASPATA = 3  # seria se numește „Ce s-a întâmplat azi”: știrile de acum au întâietate
MAX_INCERCARI = 2
MAX_RELUARI_IG = 4  # după primul refuz; pe 30 decembrie 2026 același fișier a trecut la 25–45 de minute după refuz
ORE_FOTO_DIFERITA = 48
PAUZA_MINUTE = 40  # între două Reels; aceeași valoare în reels-urmatorul.yml
# Sănătatea și sportul au urcat pe 25 decembrie 2026: știrile cu cele mai multe vizualizări pe Facebook.
ORDINE_SECTIUNI = ['URGENȚE', 'SIGURANȚĂ', 'SĂNĂTATE', 'SPORT', 'ADMINISTRAȚIE', 'BANI PUBLICI', 'MOBILITATE',
                   'UTIL', 'EDUCAȚIE', 'ENERGIE', 'MEDIU', 'ECONOMIE', 'LOCURI DE MUNCĂ', 'COMUNITATE',
                   'EVENIMENTE', 'CULTURĂ']


# Ce a mers în decembrie 2026: evenimentele concrete (incendii, accidente, agresiuni)
# au avut de 3–10 ori mai multe vizualizări decât bilanțurile și știrile de ședință.
EVENIMENT = re.compile(r'incendi|explozi|accident|agresiun|a murit|deced|arestat|reținut|percheziți|'
                       r'focuri de armă|împușc|înjunghi|dispărut|salvat|prăbuș|surp|alunecare|inundați|'
                       r'cutremur|evacuat|blocat|cisternă|autotren', re.I)
GENERIC = re.compile(r'misiuni în|de misiuni|recomandări|reamintește|bilanț|ședinț|ordine de zi', re.I)
CHEMARE_IG = 'Urmărește @valceaclar pentru știrile din Vâlcea, pe scurt.'
PREFIX_SERIE = 'Ce s-a întâmplat azi în Vâlcea · '


def config() -> dict:
    return {'activ': False, 'max_pe_zi': 2, **social.citeste_json(CONFIG, {})}


def interes(art: dict) -> int:
    """0 = eveniment concret, 1 = obișnuit, 2 = bilanț sau știre generică."""
    text = f'{art.get("headline", "")} {art.get("dek", "")}'
    if GENERIC.search(art.get('headline', '')):
        return 2
    return 0 if EVENIMENT.search(text) else 1


# ---------------------------------------------------------------- fotografia

def foto_site(art_id: str, descarca=social_vizual._descarca) -> tuple[bytes, dict] | None:
    """Fotografia verificată a articolului de pe site (articles.json), dacă e reală."""
    date = social.citeste_json(ARTICOLE, {})
    for a in date.get('articles', []):
        if a.get('id') != art_id:
            continue
        if not a.get('image') or a.get('image_synthetic') or a.get('image_provenance_status') != 'VERIFIED':
            return None
        meta = {'tip': 'site', 'credit': f'Foto: {a["image_credit"]}' if a.get('image_credit') else ''}
        if a.get('image_contextual_archive'):
            meta['marcaj'] = 'FOTO DE CONTEXT'
        for url in (a.get('image_fetch_url'), f'https://valceaclar.ro/media/{a["image"]}'):
            if not url:
                continue
            try:
                continut = (social_vizual.ROOT / url).read_bytes() if url.startswith('editorial/foto/') else descarca(url)
            except Exception:
                continue
            if social_vizual._imagine_buna(continut):
                return continut, {**meta, 'url_imagine': url}
    return None


def foto_reala(art: dict, descarca=social_vizual._descarca) -> tuple[bytes, dict] | None:
    return (foto_site(art['id'], descarca) or social_vizual.foto_oficiala(art, descarca)
            or social_vizual.foto_context(art, descarca))


# ---------------------------------------------------------------- alegerea

def _zi(iso: str) -> str:
    return datetime.fromisoformat(iso).astimezone(ORA_RO).date().isoformat()


def facute_azi(evidenta: dict, acum: datetime) -> int:
    azi = acum.astimezone(ORA_RO).date().isoformat()
    return sum(1 for e in evidenta.values() if e.get('publicat') and _zi(e['publicat']) == azi)


def e_noapte(moment: datetime) -> bool:
    return not 7 <= moment.astimezone(ORA_RO).hour < 23


def prea_devreme(evidenta: dict, acum: datetime) -> bool:
    pauza = timedelta(minutes=PAUZA_MINUTE - 5)  # puțin sub pauză, ca rularea programată să nu cadă pe muchie
    return any(e.get('publicat') and acum - datetime.fromisoformat(e['publicat']) < pauza for e in evidenta.values())


def mai_sunt(stare: Path, acum: datetime) -> bool:
    """Mai e o știre de publicat azi, după pauza dintre Reels? reels-urmatorul.yml pornește atunci rularea."""
    cfg, evidenta = config(), social.citeste_json(stare / 'reels.json', {})
    urmatorul = acum + timedelta(minutes=PAUZA_MINUTE)
    return bool(cfg['activ'] and not e_noapte(urmatorul)
                and (de_publicat(evidenta, acum, int(cfg['max_pe_zi'])) or de_reluat_ig(evidenta, urmatorul)))


def e_proaspata(art: dict, acum: datetime) -> bool:
    return acum - datetime.fromisoformat(art['published']) <= timedelta(hours=ORE_PROASPATA)


def locuri(acum: datetime, max_pe_zi: int) -> int:
    """Câte Reels pot fi publicate până la ora asta: câte un sfert din zi pentru fiecare tură a redacției (8, 12, 16, 20)."""
    ora = acum.astimezone(ORA_RO).hour
    tura = 1 + (ora >= 11) + (ora >= 15) + (ora >= 19)
    return -(-max_pe_zi * tura // 4)


def de_publicat(evidenta: dict, acum: datetime, max_pe_zi: int) -> list[dict]:
    """Candidații care au loc acum. Un eveniment concret și proaspăt nu așteaptă tura următoare."""
    facute = facute_azi(evidenta, acum)
    if facute >= max_pe_zi:
        return []
    lista = candidati(evidenta, acum)
    if facute >= locuri(acum, max_pe_zi):
        lista = [a for a in lista if interes(a) == 0 and e_proaspata(a, acum)]
    return lista


def candidati(evidenta: dict, acum: datetime) -> list[dict]:
    rezultat = []
    for f in sorted(social.SOCIAL.glob('*.json')):
        art = json.loads(f.read_text(encoding='utf-8'))
        e = evidenta.get(art['id'], {})
        if e.get('publicat') or e.get('fara_foto') or e.get('foto_repetata') or e.get('incercari', 0) >= MAX_INCERCARI:
            continue
        if acum - datetime.fromisoformat(art['published']) > timedelta(hours=MAX_VECHIME_ORE):
            continue
        rezultat.append(art)

    def cheie(a):
        s = a.get('section', '')
        rang = ORDINE_SECTIUNI.index(s) if s in ORDINE_SECTIUNI else len(ORDINE_SECTIUNI)
        return not e_proaspata(a, acum), interes(a), rang, -datetime.fromisoformat(a['published']).timestamp()
    return sorted(rezultat, key=cheie)


def de_reluat_ig(evidenta: dict, acum: datetime) -> list[dict]:
    """Știrile publicate pe Facebook, dar refuzate la încărcare de Instagram, cărora le-a venit rândul."""
    lista = []
    for art_id, e in evidenta.items():
        refuz, cale = e.get('instagram_refuz'), social.SOCIAL / f'{art_id}.json'
        if not refuz or e.get('instagram') or e.get('reluari_ig', 0) >= MAX_RELUARI_IG or not cale.is_file():
            continue
        art = json.loads(cale.read_text(encoding='utf-8'))
        if acum - datetime.fromisoformat(refuz) >= timedelta(minutes=PAUZA_MINUTE - 5) and \
                acum - datetime.fromisoformat(art['published']) <= timedelta(hours=MAX_VECHIME_ORE):
            lista.append(art)
    return lista


# ---------------------------------------------------------------- Meta

class IncarcareRefuzata(RuntimeError):
    """Meta a refuzat fișierul înainte de publicare, deci reluarea nu poate dubla postarea."""


def _rupload(url: str, token: str, video: bytes) -> dict:
    req = urllib.request.Request(url, data=video, method='POST', headers={
        'Authorization': f'OAuth {token}', 'offset': '0', 'file_size': str(len(video)),
        'Content-Type': 'application/octet-stream', 'User-Agent': social.USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.loads(resp.read().decode() or '{}')
    except urllib.error.HTTPError as err:
        motiv = err.read().decode('utf-8', 'replace')[:300].replace(token, '***')
        print(f'Răspunsul la încărcare: {motiv}')
        raise IncarcareRefuzata(f'Încărcarea video a eșuat: HTTP {err.code}') from None


def _nota(art: dict) -> str:
    """Nota AI, doar la știri: urările și glumele publicate direct (fără adresă) nu informează publicul."""
    return f'\n\n{social.NOTA_AI}' if art.get('url') else ''


def legenda_facebook(art: dict, credit: str) -> str:
    if art.get('reel'):
        return art['reel'].strip() + _nota(art) + (f'\n\n{credit}.' if credit else '')
    # Fără PREFIX_SERIE: Facebook arată doar primele cuvinte, iar eticheta seriei e deja pe video.
    return art['facebook'].strip() + _nota(art) + (f'\n\n{credit}.' if credit else '') + f'\n\n{social.chemare_facebook(art)}'


def legenda_instagram(art: dict, credit: str) -> str:
    if art.get('reel'):
        return art['instagram'].strip() + _nota(art) + (f'\n\n{credit}.' if credit else '')
    return (f'{PREFIX_SERIE}{art["instagram"].strip()}{_nota(art)}' + (f'\n\n{credit}.' if credit else '')
            + f'\n\nArticolul complet pe valceaclar.ro (link în bio). {CHEMARE_IG}')


def eticheta_tiktok(art: dict) -> bool:
    """TikTok cere eticheta AI și pe desenele animate făcute integral cu AI, dar o interzice pe imagini reale.

    Un videoclip pregătit spune singur ce este, prin "video_ai"; dacă nu spune, primește eticheta.
    Celelalte sunt fotografii reale sau grafice desenate din cifre."""
    return bool(art.get('video_ai', (PREGATITE / f'{art["id"]}.mp4').is_file() or bool(art.get('azi'))))


def legenda_tiktok(art: dict, credit: str) -> str:
    """Textul de Instagram, dar cu adresa scrisă: în profilul TikTok linkul nu se poate apăsa."""
    text = art['instagram'].replace('valceaclar.ro (link în bio)', 'valceaclar.ro')
    text = re.sub(r'(?:^|(?<=[.!?]) )Link în bio\.?', '', text)
    text = re.sub(r'\(?link în bio\)?', 'valceaclar.ro', text)
    etichete = re.findall(r'#\w+', text)
    text = re.sub(r'\s*#\w+', '', text).strip()
    if 'valceaclar.ro' not in text:
        text += '\n\nArticolul complet: valceaclar.ro'
    return '\n\n'.join(p for p in (text, _nota(art).strip(), f'{credit}.' if credit else '', ' '.join(etichete[:5])) if p)


def reel_facebook(pagina_id: str, token: str, video: bytes, art: dict, credit: str, dormi=time.sleep) -> str:
    return publica_facebook(pagina_id, token, video, legenda_facebook(art, credit), art['url'], dormi)


def publica_facebook(pagina_id: str, token: str, video: bytes, descriere: str, link: str, dormi=time.sleep,
                     ai: bool = False) -> str:
    """`ai` pune eticheta oficială Meta; fără ea, un clip AI realist nu mai e recomandat."""
    start = social.graph('POST', f'{pagina_id}/video_reels', token, upload_phase='start')
    video_id = start['video_id']
    _rupload(start.get('upload_url') or f'{RUPLOAD}/video-upload/{social.GRAPH.rsplit("/", 1)[1]}/{video_id}',
             token, video)
    social.graph('POST', f'{pagina_id}/video_reels', token, upload_phase='finish', video_id=video_id,
                 video_state='PUBLISHED', description=descriere, **({'is_ai_generated': 'true'} if ai else {}))
    for _ in range(30):  # așteaptă procesarea, ca să poată primi comentariul cu linkul
        try:
            stare = social.graph('GET', video_id, token, fields='status').get('status') or {}
        except RuntimeError as err:
            # Reel-ul e deja trimis: imediat după publicare, Graph poate răspunde 100/33
            # (obiectul nu e încă vizibil). O eroare aici ar pierde id-ul și ar dubla postarea.
            print(f'Starea Reel-ului {video_id} nu se poate citi încă ({err}).')
            stare = {}
        if stare.get('video_status') in ('ready', 'published') or \
                (stare.get('publishing_phase') or {}).get('status') == 'complete':
            break
        if stare.get('video_status') == 'error':
            raise RuntimeError('Facebook nu a procesat videoclipul')
        dormi(10)
    if not link:  # clipurile Vocile Vâlcii nu au articol
        return video_id
    try:
        social.graph('POST', f'{video_id}/comments', token, message=f'Articolul complet, cu sursele: {link}' if '/stiri/' in link else f'Toate știrile: {link}')
    except RuntimeError as err:
        print(f'Comentariul cu link la Reel nu a mers ({err}).')
    return video_id


def reel_instagram(ig_id: str, token: str, video: bytes, art: dict, credit: str, dormi=time.sleep) -> str:
    # videoclipul din articol (câmpul `video`) e public pe site: a doua cale, dacă încărcarea directă e refuzată
    adresa = f'https://valceaclar.ro/video/{art["id"]}.mp4' if (PREGATITE / f'{art["id"]}.mp4').is_file() else ''
    return publica_instagram(ig_id, token, video, legenda_instagram(art, credit), dormi, adresa=adresa)


def publica_instagram(ig_id: str, token: str, video: bytes, legenda: str, dormi=time.sleep,
                      coautori: list[str] | None = None, ai: bool = False, adresa: str = '') -> str:
    """`coautori`: conturi invitate la postarea comună (Collab); apare la ele după ce acceptă invitația."""
    extra = {'collaborators': json.dumps(coautori)} if coautori else {}
    if ai:  # eticheta AI se pune doar acum: după publicare, API-ul Instagram nu o mai schimbă
        extra['is_ai_generated'] = 'true'
    container = social.graph('POST', f'{ig_id}/media', token, media_type='REELS', upload_type='resumable',
                             caption=legenda, share_to_feed='true', **extra)
    try:
        _rupload(container['uri'], token, video)
    except RuntimeError as err:
        if not adresa or not social.pagina_live(adresa):
            raise
        print(f'{err}; Instagram ia videoclipul de pe site.')
        container = social.graph('POST', f'{ig_id}/media', token, media_type='REELS', video_url=adresa,
                                 caption=legenda, share_to_feed='true', **extra)
    for _ in range(40):
        stare = social.graph('GET', container['id'], token, fields='status_code').get('status_code')
        if stare == 'FINISHED':
            break
        if stare in ('ERROR', 'EXPIRED'):
            raise RuntimeError(f'Instagram nu a procesat videoclipul ({stare})')
        dormi(10)
    else:
        raise RuntimeError('Instagram procesează încă videoclipul; reîncerc la rularea următoare')
    return social.graph('POST', f'{ig_id}/media_publish', token, creation_id=container['id'])['id']


# ---------------------------------------------------------------- rulare

class FotoRepetata(Exception):
    """Fotografia a apărut deja într-un Reel recent."""


def foto_recente(evidenta: dict, acum: datetime) -> set[str]:
    limita = acum - timedelta(hours=ORE_FOTO_DIFERITA)
    return {e['foto'] for e in evidenta.values()
            if e.get('foto') and e.get('publicat') and datetime.fromisoformat(e['publicat']) > limita}


def fa_video(art: dict, iesire: Path, foto=None, evitate: set[str] = frozenset()) -> tuple[Path, dict] | None:
    pregatit = PREGATITE / f'{art["id"]}.mp4'
    if pregatit.is_file():
        print(f'Video pregătit: {pregatit.name}')
        return pregatit, {'credit': art.get('reel_credit', 'Foto: Vâlcea Clar')}
    if art.get('azi'):  # „Vâlcea azi”: fila de calendar sau omul zilei
        import azi_video
        iesire.mkdir(parents=True, exist_ok=True)
        cale = iesire / f'{art["id"]}.mp4'
        try:
            print(f'Video „Vâlcea azi”: {cale.name}, {azi_video.randeaza(art["azi"], cale)["durata"]} s')
            return cale, {'credit': ''}
        except Exception as err:
            print(f'::warning::Desenul „Vâlcea azi” nu a ieșit, fac Reel-ul obișnuit: {err}')
    if config().get('grafice') and (art.get('grafic') or {}).get('parti'):  # „Din 100 de lei” în loc de fotografie
        import grafic_video
        iesire.mkdir(parents=True, exist_ok=True)
        cale = iesire / f'{art["id"]}.mp4'
        print(f'Video grafic: {cale.name}, {grafic_video.randeaza(art, cale)["durata"]} s')
        return cale, {'credit': ''}
    import reels_video
    foto = foto or foto_reala(art)
    if not foto:
        return None
    amprenta = hashlib.sha1(foto[0]).hexdigest()
    if amprenta in evitate:
        raise FotoRepetata(art['id'])
    iesire.mkdir(parents=True, exist_ok=True)
    cale = iesire / f'{art["id"]}.mp4'
    info = reels_video.randeaza(art, foto, cale)
    print(f'Video: {cale.name}, {info["durata"]} s, {cale.stat().st_size // 1024} KB, {foto[1].get("credit")}')
    return cale, {**foto[1], 'amprenta': amprenta}


def proba(art_id: str, iesire: Path) -> int:
    cale = social.SOCIAL / f'{art_id}.json'
    if not cale.exists():
        print(f'Nu există editorial/social/{art_id}.json')
        return 1
    if not fa_video(json.loads(cale.read_text(encoding='utf-8')), iesire):
        print('Știrea nu are o fotografie reală; nu fac Reel.')
    return 0


def reia_instagram(evidenta: dict, cale_ev: Path, token: str, iesire: Path, acum: datetime) -> None:
    """Reia doar Instagramul, câte o știre pe rulare. Facebook și TikTok nu sunt atinse, iar locurile zilei nu se consumă."""
    for art in de_reluat_ig(evidenta, acum):
        if not social.pagina_live(art['url']):  # articolul a fost retras între timp
            continue
        e = evidenta[art['id']]
        e['reluari_ig'] = e.get('reluari_ig', 0) + 1
        try:
            facut = fa_video(art, iesire)
            if not facut:
                raise RuntimeError('fotografia nu mai e disponibilă')
            pagina, token = social.deschide_pagina(token)
            ig_id = pagina['instagram_business_account']['id']
            e['instagram'] = reel_instagram(ig_id, token, facut[0].read_bytes(), art, facut[1].get('credit', ''))
            print(f'Reel Instagram, la reluarea {e["reluari_ig"]}: {art["headline"]}')
            e.pop('instagram_refuz')
            e.pop('eroare', None)
        except IncarcareRefuzata as err:
            e['instagram_refuz'] = acum.replace(microsecond=0).isoformat()
            print(f'Instagram refuză din nou {art["id"]} (reluarea {e["reluari_ig"]} din {MAX_RELUARI_IG}): {err}')
        except Exception as err:  # poate a apucat să publice: nu mai reluăm, ca să nu apară de două ori
            e.pop('instagram_refuz')
            e['eroare'] = str(err)[:200]
            print(f'Eroare la reluarea {art["id"]}: {e["eroare"]}')
        cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        return


def posteaza(stare: Path, token: str, iesire: Path, fortat: str = '') -> int:
    cfg = config()
    if not cfg['activ'] and not fortat:
        print('Reels oprite (editorial/reels.json: "activ": false).')
        return 0
    cale_ev = stare / 'reels.json'
    evidenta = social.citeste_json(cale_ev, {})
    acum = datetime.now(timezone.utc)
    if not fortat and not e_noapte(acum):
        reia_instagram(evidenta, cale_ev, token, iesire, acum)
    if fortat:
        lista = [json.loads((social.SOCIAL / f'{fortat}.json').read_text(encoding='utf-8'))]
    elif e_noapte(acum):
        print('Noaptea nu publicăm Reels; reiau dimineață.')
        return 0
    elif facute_azi(evidenta, acum) >= int(cfg['max_pe_zi']):
        print('Limita de Reels pe azi e atinsă.')
        return 0
    elif prea_devreme(evidenta, acum):
        print('Abia am publicat un Reel; următorul vine după pauză.')
        return 0
    else:
        lista = de_publicat(evidenta, acum, int(cfg['max_pe_zi']))
    if not lista:
        print('Nicio știre nouă pentru Reel.')
        return 0
    pagina = ig_id = None
    for art in lista:
        e = evidenta.setdefault(art['id'], {})
        if not social.pagina_live(art['url']):
            print(f'Încă nu e pe site: {art["url"]}')
            continue
        try:
            facut = fa_video(art, iesire, evitate=set() if fortat else foto_recente(evidenta, acum))
        except FotoRepetata:
            e['foto_repetata'] = True  # știrea expiră înainte de ORE_FOTO_DIFERITA, deci nu mai revine
            print(f'Aceeași fotografie ca într-un Reel recent, sar peste: {art["id"]}')
            continue
        if not facut:
            e['fara_foto'] = True
            print(f'Fără fotografie reală, sar peste: {art["id"]}')
            continue
        video, meta = facut[0].read_bytes(), facut[1]
        if pagina is None:
            pagina, token = social.deschide_pagina(token)
            ig_id = (pagina.get('instagram_business_account') or {}).get('id')
        e['incercari'] = e.get('incercari', 0) + 1
        credit = meta.get('credit', '')
        try:
            if not e.get('facebook'):
                e['facebook'] = reel_facebook(pagina['id'], token, video, art, credit)
                print(f'Reel Facebook: {art["headline"]}')
            if ig_id and not e.get('instagram'):
                try:
                    e['instagram'] = reel_instagram(ig_id, token, video, art, credit)
                    e.pop('instagram_refuz', None)
                    print(f'Reel Instagram: {art["headline"]}')
                except IncarcareRefuzata as err:  # pe Facebook e publicat; Instagramul se reia separat
                    e['instagram_refuz'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
                    print(f'Instagram a refuzat {art["id"]}, îl reiau mai târziu: {err}')
            e['publicat'] = e.get('publicat') or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
            if meta.get('amprenta'):
                e['foto'] = meta['amprenta']
            e.pop('eroare', None)
        except Exception as err:
            e['eroare'] = str(err)[:200]
            print(f'Eroare la {art["id"]}: {e["eroare"]}')
        if cfg.get('tiktok'):  # separat de Meta: o eroare dintr-o parte nu o oprește pe cealaltă
            text = legenda_tiktok(art, credit)
            buffer.publica(os.environ.get('BUFFER_API_KEY', ''), facut[0], text, e, lambda: cale_ev.write_text(
                json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8'), ai=eticheta_tiktok(art))
        break  # un singur Reel pe rulare
    cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


# ---------------------------------------------------------------- rezumatul de seară

ORA_REZUMAT = 18          # după ora asta (România), la prima rulare
MIN_REZUMAT, MAX_REZUMAT = 3, 5


def stiri_rezumat(acum: datetime) -> list[dict]:
    """Știrile din ultimele 24 de ore, cele importante întâi, cel mult MAX_REZUMAT."""
    arts = []
    for f in sorted(social.SOCIAL.glob('*.json')):
        art = json.loads(f.read_text(encoding='utf-8'))
        if acum - datetime.fromisoformat(art['published']) <= timedelta(hours=24):
            arts.append(art)

    def cheie(a):
        s = a.get('section', '')
        return (ORDINE_SECTIUNI.index(s) if s in ORDINE_SECTIUNI else len(ORDINE_SECTIUNI),
                -datetime.fromisoformat(a['published']).timestamp())
    return sorted(arts, key=cheie)[:MAX_REZUMAT]


def legende_rezumat(stiri: list[dict], zi) -> tuple[str, str]:
    import reels_rezumat
    cap = f'Vâlcea, pe scurt · {zi.day} {reels_rezumat.LUNI[zi.month - 1]}'
    randuri = '\n'.join(f'• {s["titlu"]}' + (f' ({s["loc"]})' if s.get('loc') else '') for s in stiri)
    fb = f'{cap}\n\n{randuri}\n\nToate știrile, pe valceaclar.ro.'
    ig = f'{cap}\n\n{randuri}\n\nArticolele complete pe valceaclar.ro (link în bio).'
    return fb, ig


def _client_haiku(stare: Path | None):
    if not os.environ.get('ANTHROPIC_API_KEY'):
        return None, None
    try:
        import anthropic
        import redactie
    except ImportError:
        return None, None
    cost = redactie.Cost(stare / 'cost.json') if stare else None
    if cost is not None and cost.ramas() <= 0:
        return None, None
    return anthropic.Anthropic(), cost


def fa_rezumat(iesire: Path, acum: datetime, stare: Path | None = None) -> tuple[Path, list[dict]] | None:
    import reels_rezumat
    arts = stiri_rezumat(acum)
    if len(arts) < MIN_REZUMAT:
        print(f'Doar {len(arts)} știri în ultimele 24 de ore; fără rezumat azi.')
        return None
    client, cost = _client_haiku(stare)
    stiri = reels_rezumat.condenseaza(arts, client, cost)
    if cost is not None:
        cost.salveaza()
    iesire.mkdir(parents=True, exist_ok=True)
    zi = acum.astimezone(ORA_RO).date()
    cale = iesire / f'rezumat-{zi.isoformat()}.mp4'
    info = reels_rezumat.randeaza(stiri, {a['id']: a.get('section', '') for a in arts}, zi, cale)
    print(f'Rezumat: {cale.name}, {info["durata"]} s, {info["stiri"]} știri')
    for s in stiri:
        print(f'  {s["loc"] or "-"} | {s["titlu"]} | ' + ' / '.join(s['puncte']))
    return cale, stiri


def rezumat(stare: Path, token: str, iesire: Path, fortat: bool = False) -> int:
    cfg = config()
    if not cfg.get('rezumat_activ') and not fortat:
        print('Rezumatul de seară e oprit (editorial/reels.json: "rezumat_activ").')
        return 0
    acum = datetime.now(timezone.utc)
    local = acum.astimezone(ORA_RO)
    cheie = f'rezumat-{local.date().isoformat()}'
    cale_ev = stare / 'reels.json'
    evidenta = social.citeste_json(cale_ev, {})
    e = evidenta.get(cheie, {})
    if e.get('publicat') or e.get('incercari', 0) >= MAX_INCERCARI:
        print('Rezumatul de azi e deja făcut.')
        return 0
    if local.hour < ORA_REZUMAT and not fortat:
        print(f'E prea devreme pentru rezumat (după {ORA_REZUMAT}:00).')
        return 0
    facut = fa_rezumat(iesire, acum, stare)
    if not facut:
        return 0
    evidenta[cheie] = e
    e['incercari'] = e.get('incercari', 0) + 1
    e['stiri'] = [s['id'] for s in facut[1]]
    fb, ig = legende_rezumat(facut[1], local.date())
    video = facut[0].read_bytes()
    try:
        pagina, token = social.deschide_pagina(token)
        ig_id = (pagina.get('instagram_business_account') or {}).get('id')
        if not e.get('facebook'):
            e['facebook'] = publica_facebook(pagina['id'], token, video, fb, 'https://valceaclar.ro/')
            print('Rezumat pe Facebook.')
        if ig_id and not e.get('instagram'):
            e['instagram'] = publica_instagram(ig_id, token, video, ig)
            print('Rezumat pe Instagram.')
        e['publicat'] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        e.pop('eroare', None)
    except Exception as err:
        e['eroare'] = str(err)[:200]
        print(f'Eroare la rezumat: {e["eroare"]}')
    cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('etapa', choices=['proba', 'posteaza', 'proba-rezumat', 'rezumat', 'mai-sunt'])
    ap.add_argument('--id', default='', help='articolul (obligatoriu la proba; la posteaza îl forțează)')
    ap.add_argument('--stare', type=Path)
    ap.add_argument('--iesire', type=Path, default=Path('reels'))
    ap.add_argument('--fortat', action='store_true', help='rezumatul: acum, chiar dacă e oprit sau devreme')
    args = ap.parse_args(argv)
    if social.PAUZA.exists():
        print('Fluxul e pe pauză (sync/pauza există). Nu fac nimic.')
        return 0
    if args.etapa == 'proba':
        return proba(args.id, args.iesire)
    if args.etapa == 'proba-rezumat':
        fa_rezumat(args.iesire, datetime.now(timezone.utc), args.stare)
        return 0
    if args.stare is None:
        ap.error('--stare e obligatoriu la posteaza')
    if args.etapa == 'mai-sunt':
        print('da' if mai_sunt(args.stare, datetime.now(timezone.utc)) else 'nu')
        return 0
    token = os.environ.get('META_PAGE_TOKEN', '')
    if not token:
        print('Secretul META_PAGE_TOKEN lipsește; nu postez nimic.')
        return 0
    if args.etapa == 'rezumat':
        return rezumat(args.stare, token, args.iesire, args.fortat)
    return posteaza(args.stare, token, args.iesire, args.id)


if __name__ == '__main__':
    sys.exit(main())
