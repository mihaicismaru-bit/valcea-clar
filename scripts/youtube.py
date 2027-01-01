#!/usr/bin/env python3
"""YouTube, canalul VÂLCEA CLAR: zilnic un clip din listă (la prânz) și rezumatul zilei (seara).

    python3 scripts/youtube.py de-facut --stare stare                 # „da” dacă e ceva de publicat acum
    python3 scripts/youtube.py ruleaza --stare stare --iesire youtube # publică ce e de publicat
    python3 scripts/youtube.py ruleaza --clip <id> ...                # clipul acesta acum, peste cel al zilei
    python3 scripts/youtube.py proba --iesire youtube                 # doar face rezumatul de acum
    python3 scripts/youtube.py verifica --stare stare                 # accesul merge și e canalul bun?
    python3 scripts/youtube.py cere-cod / asteapta-cod --stare stare  # legarea canalului, o singură dată

Reguli:
- știrile nu se urcă una câte una, ci într-un singur rezumat pe zi, cu cel puțin MIN_STIRI știri noi;
- o știre apare într-un singur rezumat; cel mult două din aceeași secțiune, dacă sunt destule altele;
- clipurile vin din editorial/youtube.json, în ordine, unul pe zi; cele cu personaje AI sau cu scene
  realiste create cu AI au "ai": true și primesc eticheta oficială YouTube;
- nimic fără acces, cu "activ": false sau cu sync/pauza.

Accesul: YOUTUBE_CLIENT_SECRET e secret în GitHub. Cheia de durată (refresh token) se obține la legare și
stă pe redactie-stare, criptată cu acel secret; fără el nu poate fi nici citită, nici folosită. Înainte de
orice publicare se verifică id-ul canalului, ca un clip să nu ajungă pe canalul personal al cuiva.
Evidența: youtube.json pe redactie-stare.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from datetime import time as ora
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import reels  # noqa: E402
import social  # noqa: E402

CONFIG = social.ROOT / 'editorial' / 'youtube.json'
OAUTH = 'https://oauth2.googleapis.com'
API = 'https://www.googleapis.com/youtube/v3'
INCARCARE = 'https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status'
SCOP = 'https://www.googleapis.com/auth/youtube'  # singurul care permite încărcarea prin legarea cu cod
ACCES = 'youtube-acces.enc'
MIN_STIRI, MAX_STIRI = 3, 5
ORA_CLIP, ORA_REZUMAT, ORA_TARZIE = 12, 19, 22
DIMINEATA = ora(7, 30)  # un rezumat făcut noaptea apare dimineața
MAX_INCERCARI = 3
STIRI, DIVERTISMENT = '25', '24'  # categoriile YouTube


class Refuzat(RuntimeError):
    """YouTube a răspuns și nu a primit cererea: se poate încerca din nou."""


class Neclar(RuntimeError):
    """Fără răspuns clar după trimiterea fișierului: clipul poate exista, deci nu se retrimite."""


# ---------------------------------------------------------------- acces

def _cere(req: urllib.request.Request, timp: int = 60) -> tuple[dict, dict]:
    try:
        with urllib.request.urlopen(req, timeout=timp) as r:
            return json.loads(r.read() or b'{}'), dict(r.headers)
    except urllib.error.HTTPError as err:
        try:
            e = json.loads(err.read()).get('error')
            motiv = e if isinstance(e, str) else (e.get('errors') or [{}])[0].get('reason') or e.get('message', '')
        except (ValueError, AttributeError):
            motiv = ''
        raise (Refuzat if err.code < 500 else Neclar)(f'HTTP {err.code} {motiv}'.strip()[:200]) from None
    except (OSError, ValueError) as err:
        raise Neclar(f'fără răspuns clar ({type(err).__name__})') from None


def _formular(url: str, **date) -> dict:
    return _cere(urllib.request.Request(url, data=urllib.parse.urlencode(date).encode(), method='POST'))[0]


def _api(cale: str, token: str) -> dict:
    return _cere(urllib.request.Request(f'{API}/{cale}', headers={'Authorization': f'Bearer {token}'}))[0]


def _openssl(date: str, secret: str, *optiuni: str) -> str:
    r = subprocess.run(['openssl', 'enc', '-aes-256-cbc', '-pbkdf2', '-iter', '200000', '-a', '-pass', 'env:YT_PAROLA',
                        *optiuni], input=date, text=True, capture_output=True, env={**os.environ, 'YT_PAROLA': secret})
    if r.returncode:
        raise Refuzat('cheia salvată nu se poate citi cu secretul de acum; canalul trebuie legat din nou')
    return r.stdout


def cripteaza(text: str, secret: str) -> str:
    return _openssl(text, secret, '-salt')


def decripteaza(text: str, secret: str) -> str:
    return _openssl(text, secret, '-d')


def verifica_canal(token: str, canal: str) -> str:
    gasite = _api('channels?part=snippet&mine=true', token).get('items') or []
    if [c['id'] for c in gasite] != [canal]:
        raise Refuzat('accesul dat nu e pentru canalul VÂLCEA CLAR')
    return gasite[0]['snippet']['title']


def token_acces(stare: Path, cfg: dict, secret: str) -> str:
    durata = decripteaza((stare / ACCES).read_text(encoding='utf-8'), secret).strip()
    token = _formular(f'{OAUTH}/token', client_id=cfg['client_id'], client_secret=secret,
                      refresh_token=durata, grant_type='refresh_token')['access_token']
    verifica_canal(token, cfg['canal_id'])
    return token


def cere_cod(cfg: dict) -> dict:
    return _formular(f'{OAUTH}/device/code', client_id=cfg['client_id'], scope=SCOP)


def asteapta_cod(cod: str, interval: int, stare: Path, cfg: dict, secret: str, dormi=time.sleep) -> str:
    """Așteaptă aprobarea din browser, verifică al cui e canalul și abia apoi salvează cheia, criptată."""
    for _ in range(1800 // interval):
        dormi(interval)
        try:
            r = _formular(f'{OAUTH}/token', client_id=cfg['client_id'], client_secret=secret, device_code=cod,
                          grant_type='urn:ietf:params:oauth:grant-type:device_code')
        except Refuzat as err:
            if 'authorization_pending' in str(err):
                continue
            if 'slow_down' in str(err):
                interval += 5
                continue
            raise
        nume = verifica_canal(r['access_token'], cfg['canal_id'])
        (stare / ACCES).write_text(cripteaza(r['refresh_token'], secret), encoding='utf-8')
        return nume
    raise Refuzat('codul a expirat fără aprobare')


# ---------------------------------------------------------------- încărcarea

def resursa(titlu: str, descriere: str, etichete: list[str], ai: bool, categorie: str, la: datetime | None) -> dict:
    curat = lambda t: t.replace('<', '').replace('>', '').strip()  # YouTube respinge parantezele unghiulare
    titlu = curat(titlu)
    if len(titlu) > 100:
        titlu = titlu[:99].rsplit(' ', 1)[0].rstrip(' ,;:·') + '…'
    descriere = curat(descriere).encode()[:4900].decode('utf-8', 'ignore')
    return {
        'snippet': {'title': titlu, 'description': descriere, 'tags': etichete, 'categoryId': categorie,
                    'defaultLanguage': 'ro', 'defaultAudioLanguage': 'ro'},
        'status': {'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': ai, 'embeddable': True,
                   **({'privacyStatus': 'private', 'publishAt': la.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
                      if la else {'privacyStatus': 'public'})},
    }


def incarca(token: str, video: Path, corp: dict) -> str:
    date = video.read_bytes()
    try:
        _, antete = _cere(urllib.request.Request(INCARCARE, data=json.dumps(corp).encode(), method='POST', headers={
            'Authorization': f'Bearer {token}', 'Content-Type': 'application/json; charset=UTF-8',
            'X-Upload-Content-Type': 'video/mp4', 'X-Upload-Content-Length': str(len(date))}))
    except Neclar as err:  # fișierul încă nu a plecat, deci reluarea nu poate dubla clipul
        raise Refuzat(str(err)) from None
    adresa = next(v for k, v in antete.items() if k.lower() == 'location')
    raspuns, _ = _cere(urllib.request.Request(adresa, data=date, method='PUT', headers={
        'Authorization': f'Bearer {token}', 'Content-Type': 'video/mp4'}), 600)
    return raspuns['id']


def publica(token: str, video: Path, corp: dict, e: dict, salveaza, acum: datetime) -> bool:
    e['incercari'] = e.get('incercari', 0) + 1
    e['youtube'] = 'neclar: verifică în YouTube Studio'  # rămâne așa dacă rularea moare înainte de răspuns
    salveaza()
    try:
        e['youtube'] = incarca(token, video, corp)
        e['publicat'] = corp['status'].get('publishAt') or acum.replace(microsecond=0).isoformat()
        e.pop('eroare', None)
        print(f'YouTube: https://youtube.com/shorts/{e["youtube"]} ({corp["snippet"]["title"]}), {e["publicat"]}')
    except (Refuzat, Neclar) as err:
        if isinstance(err, Refuzat):
            del e['youtube']
        e['eroare'] = str(err)[:200]
        print(f'Eroare YouTube: {e["eroare"]}')
    salveaza()
    return 'eroare' not in e


# ---------------------------------------------------------------- ce e de publicat

def config() -> dict:
    return {'activ': False, 'clipuri': [], **social.citeste_json(CONFIG, {})}


def deschis(e: dict) -> bool:
    return not e.get('youtube') and e.get('incercari', 0) < MAX_INCERCARI


def _la(zi: date, moment: ora) -> datetime:
    return datetime.combine(zi, moment, reels.ORA_RO)


def clip_de_azi(cfg: dict, evidenta: dict, acum: datetime) -> tuple[dict, datetime | None] | None:
    """Următorul clip din listă, cel mult unul pe zi; (clipul, ora programată sau None pentru acum)."""
    local = acum.astimezone(reels.ORA_RO)
    azi = local.date().isoformat()
    if not 8 <= local.hour < ORA_TARZIE or any(e.get('clip') == azi and e.get('youtube') for e in evidenta.values()):
        return None
    for c in cfg['clipuri']:
        if c.get('de_la', '') <= azi <= c.get('pana_la', '9999') and deschis(evidenta.get(c['id'], {})):
            return c, (_la(local.date(), ora(ORA_CLIP)) if local.hour < ORA_CLIP else None)
    return None


def clip_cerut(cfg: dict, evidenta: dict, clip_id: str) -> tuple[dict, None]:
    """Clipul cerut anume, public imediat; nu se publică a doua oară."""
    c = next((c for c in cfg['clipuri'] if c['id'] == clip_id), None)
    if not c:
        raise Refuzat(f'clipul {clip_id} nu e în editorial/youtube.json')
    if not deschis(evidenta.get(clip_id, {})):
        raise Refuzat(f'clipul {clip_id} e deja trimis')
    return c, None


def rezumat_de_acum(evidenta: dict, acum: datetime) -> tuple[date, datetime | None] | None:
    """(ziua rezumatului, ora programată). Seara apare pe loc; făcut noaptea, apare dimineața."""
    local = acum.astimezone(reels.ORA_RO)
    if local.hour >= ORA_REZUMAT:
        zi = local.date()
        la = _la(zi + timedelta(days=1), DIMINEATA) if local.hour >= ORA_TARZIE else None
    elif local.hour < 7:
        zi, la = local.date() - timedelta(days=1), _la(local.date(), DIMINEATA)
    else:
        return None
    return (zi, la) if deschis(evidenta.get(f'rezumat-{zi.isoformat()}', {})) else None


def stiri(evidenta: dict, acum: datetime) -> list[dict]:
    """Știrile din ultimele 24 de ore care nu au fost într-un rezumat; cele concrete și importante întâi."""
    folosite = {i for e in evidenta.values() if e.get('youtube') for i in e.get('stiri', [])}
    arts = []
    for f in social.SOCIAL.glob('*.json'):
        a = json.loads(f.read_text(encoding='utf-8'))
        if a.get('url') and a['id'] not in folosite and \
                timedelta(0) <= acum - datetime.fromisoformat(a['published']) <= timedelta(hours=24):
            arts.append(a)
    rang = {s: i for i, s in enumerate(reels.ORDINE_SECTIUNI)}
    arts.sort(key=lambda a: (reels.interes(a), rang.get(a.get('section'), 99),
                             -datetime.fromisoformat(a['published']).timestamp()))
    alese, rest = [], []
    for a in arts:
        (alese if sum(x.get('section') == a.get('section') for x in alese) < 2 else rest).append(a)
    return (alese + rest)[:MAX_STIRI]


# ---------------------------------------------------------------- texte

ETICHETE = ['Vâlcea', 'Râmnicu Vâlcea', 'știri Vâlcea', 'Vâlcea Clar']


def text_rezumat(scurte: list[dict], arts: list[dict], credite: list[str], zi: date) -> tuple[str, str]:
    from reels_rezumat import LUNI
    data = f'{zi.day} {LUNI[zi.month - 1]} {zi.year}'
    titlu = f'{scurte[0]["titlu"]} · Vâlcea, pe scurt, {data}'
    adrese = {a['id']: a['url'] for a in arts}
    randuri = '\n\n'.join(f'{i}. ' + (f'{s["loc"]}: ' if s.get('loc') else '') + f'{s["titlu"]}\n{adrese[s["id"]]}'
                          for i, s in enumerate(scurte, 1))
    desc = f'Știrile zilei din județul Vâlcea, {data}. {social.NOTA_AI.replace("din articol", "din articole")}\n\n{randuri}\n\nArticolele complete și sursele lor: https://valceaclar.ro/'
    if credite:
        desc += '\n\n' + '\n'.join(credite)
    return titlu, f'{desc}\n\n#valcea #ramnicuvalcea #stiri'


def fa_rezumat(evidenta: dict, acum: datetime, zi: date, iesire: Path, stare: Path | None) -> tuple[Path, str, str, list] | None:
    import reels_rezumat
    import youtube_rezumat
    arts = stiri(evidenta, acum)
    if len(arts) < MIN_STIRI:
        print(f'Doar {len(arts)} știri noi; fără rezumat pentru {zi}.')
        return None
    client, cost = reels._client_haiku(stare)
    scurte = reels_rezumat.condenseaza(arts, client, cost)
    if cost is not None:
        cost.salveaza()
    poze, vazute = {}, set()
    for a in arts:
        foto = reels.foto_reala(a)
        if foto and hash(foto[0]) not in vazute:  # aceeași poză nu apare la două știri
            vazute.add(hash(foto[0]))
            poze[a['id']] = foto
    iesire.mkdir(parents=True, exist_ok=True)
    cale = iesire / f'rezumat-{zi.isoformat()}.mp4'
    info = youtube_rezumat.randeaza(scurte, poze, zi, cale)
    credite = list(dict.fromkeys(f[1]['credit'] for f in poze.values() if f[1].get('credit')))
    titlu, desc = text_rezumat(scurte, arts, credite, zi)
    print(f'Rezumat: {info["durata"]} s, {info["stiri"]} știri, {len(poze)} fotografii, așezarea „{info["asezare"]}”\n{titlu}\n{desc}')
    return cale, titlu, desc, [a['id'] for a in arts]


# ---------------------------------------------------------------- rulare

def ruleaza(stare: Path, iesire: Path, secret: str, acum: datetime, cerut: str = '') -> int:
    cfg, cale_ev = config(), stare / 'youtube.json'
    evidenta = social.citeste_json(cale_ev, {})
    if cerut:
        clip, rezumat = clip_cerut(cfg, evidenta, cerut), None
    else:
        clip, rezumat = clip_de_azi(cfg, evidenta, acum), rezumat_de_acum(evidenta, acum)
    if not (clip or rezumat):
        print('Nimic de publicat acum.')
        return 0
    salveaza = lambda: cale_ev.write_text(json.dumps(evidenta, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    token, bine = token_acces(stare, cfg, secret), True
    if clip:
        c, la = clip
        e = evidenta.setdefault(c['id'], {})
        e['clip'] = acum.astimezone(reels.ORA_RO).date().isoformat()
        corp = resursa(c['titlu'], c['descriere'], ETICHETE + c.get('etichete', []), c['ai'],
                       c.get('categorie', DIVERTISMENT), la)
        bine = publica(token, social.ROOT / c['fisier'], corp, e, salveaza, acum)
    if rezumat:
        zi, la = rezumat
        facut = fa_rezumat(evidenta, acum, zi, iesire, stare)
        if facut:
            video, titlu, desc, ids = facut
            e = evidenta.setdefault(f'rezumat-{zi.isoformat()}', {})
            e['stiri'] = ids
            bine = publica(token, video, resursa(titlu, desc, ETICHETE, False, STIRI, la), e, salveaza, acum) and bine
    return 0 if bine else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('etapa', choices=['de-facut', 'ruleaza', 'proba', 'verifica', 'cere-cod', 'asteapta-cod'])
    ap.add_argument('--stare', type=Path, default=Path('stare'))
    ap.add_argument('--iesire', type=Path, default=Path('youtube'))
    ap.add_argument('--clip', default='', help='la ruleaza: publică acum clipul cu acest id')
    args = ap.parse_args(argv)
    acum, cfg, secret = datetime.now(timezone.utc), config(), os.environ.get('YOUTUBE_CLIENT_SECRET', '').strip()
    try:
        if args.etapa == 'proba':
            zi = (acum.astimezone(reels.ORA_RO) - timedelta(hours=7)).date()
            fa_rezumat({}, acum, zi, args.iesire, None)
        elif args.etapa == 'cere-cod':
            r = cere_cod(cfg)
            print(f'COD {r["user_code"]} la {r["verification_url"]}, valabil {r["expires_in"] // 60} de minute')
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
                f.write(f'cod={r["device_code"]}\ninterval={r["interval"]}\n')
        elif args.etapa == 'asteapta-cod':
            print('Canal legat: ' + asteapta_cod(os.environ['COD'], int(os.environ['INTERVAL']), args.stare, cfg, secret))
        elif args.etapa == 'verifica':
            token_acces(args.stare, cfg, secret)
            print('Accesul la canalul VÂLCEA CLAR merge.')
        else:
            gata = cfg['activ'] and secret and (args.stare / ACCES).is_file() and not social.PAUZA.exists()
            ev = social.citeste_json(args.stare / 'youtube.json', {})
            if args.etapa == 'de-facut':
                print('da' if gata and (args.clip or clip_de_azi(cfg, ev, acum) or rezumat_de_acum(ev, acum)) else 'nu')
            elif gata:
                return ruleaza(args.stare, args.iesire, secret, acum, args.clip)
            else:
                print('YouTube e oprit sau canalul nu e legat încă.')
    except (Refuzat, Neclar) as err:
        print(f'Oprit: {err}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
