#!/usr/bin/env python3
"""Raportul săptămânal: redacție, cost, Instagram, Facebook și site.

    python3 scripts/raport.py <director> [--acum]

Acoperă ultimele 7 zile încheiate (pornit luni, înseamnă luni–duminică) și săptămâna de dinainte.
Cu --acum, ultimele 7 zile se termină în clipa rulării: cifrele la zi.
Scrie raport.json și raport.md în director. Ce nu se poate citi apare cu motivul, nu ca zero.
Jurnalul rulării e public, deci cifrele nu se tipăresc.

Meta: puține cereri, fiindcă limita e comună cu postările. Site: cere CLOUDFLARE_API_TOKEN cu
dreptul Account Analytics: Read. TikTok se citește prin Buffer (BUFFER_API_KEY), cu cifre vechi de
cel mult o zi; urmăritorii TikTok nu vin pe calea asta. Vizionările pozelor de pe Facebook cer dreptul
read_insights pe META_PAGE_TOKEN; fără el se numără doar Reels și raportul o spune.
"""
from __future__ import annotations

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean, median
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parents[1]
ORA_LOCALA = ZoneInfo('Europe/Bucharest')
IG_METRICI = 'views,reach,saved,shares,total_interactions'
IG_CAMPURI = 'id,caption,media_product_type,timestamp,permalink,like_count,comments_count'
SITE = 'valceaclar.ro'


def ferestre(acum: datetime, la_zi: bool = False) -> list[tuple[datetime, datetime]]:
    """[săptămâna raportată, cea dinainte]: pe zile întregi după ora României sau, la zi, până acum."""
    pana = acum.astimezone(ORA_LOCALA).replace(microsecond=0)
    if not la_zi:
        pana = pana.replace(hour=0, minute=0, second=0)
    return [(pana - timedelta(days=7), pana), (pana - timedelta(days=14), pana - timedelta(days=7))]


def moment(text: str) -> datetime:
    """ISO 8601, inclusiv „+0000” din Graph API."""
    return datetime.fromisoformat(re.sub(r'([+-]\d\d)(\d\d)$', r'\1:\2', text.replace('Z', '+00:00')))


def in_fereastra(text: str | None, f: tuple[datetime, datetime]) -> bool:
    return bool(text) and f[0] <= moment(text) < f[1]


# ---------------------------------------------------------------- redacție și cost

def github(cale: str):
    req = urllib.request.Request(f'https://api.github.com/{cale}', headers={
        'Authorization': f'Bearer {os.environ["GH_TOKEN"]}', 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def gazda(url: str) -> str:
    return (urllib.parse.urlsplit(url).hostname or '').removeprefix('www.')


def redactie(repo: str, f: tuple[datetime, datetime], gazde_t1: set[str], articole: list[dict]) -> dict:
    prs, pagina = [], 1
    while pagina <= 10:
        lot = github(f'repos/{repo}/pulls?state=closed&sort=updated&direction=desc&per_page=100&page={pagina}')
        prs += [p for p in lot if p['head']['ref'].startswith('redactie/') and in_fereastra(p['closed_at'], f)]
        if len(lot) < 100 or moment(lot[-1]['updated_at']) < f[0]:
            break
        pagina += 1
    publicate = [p for p in prs if p['merged_at']]
    # un singur commit = redactorul nu a schimbat nimic
    neatinse = sum(github(f'repos/{repo}/pulls/{p["number"]}')['commits'] == 1 for p in publicate)
    ale_saptamanii = [a for a in articole if in_fereastra(a.get('published'), f)]
    oficiale = sum(any(gazda(s.get('url') or '') in gazde_t1 for s in a.get('sources') or []) for a in ale_saptamanii)
    return {'articole': len(ale_saptamanii), 'cu_sursa_oficiala': oficiale, 'pr_publicate': len(publicate),
            'fara_corecturi': neatinse, 'pr_inchise': len(prs) - len(publicate)}


def cost_la(repo: str, cand: datetime) -> dict:
    """cost.json așa cum era la momentul dat, din istoricul ramurii redactie-stare."""
    ora = cand.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    istoric = github(f'repos/{repo}/commits?sha=redactie-stare&path=cost.json&until={ora}&per_page=1')
    if not istoric:
        return {}
    return json.loads(base64.b64decode(github(f'repos/{repo}/contents/cost.json?ref={istoric[0]["sha"]}')['content']))


def cost(repo: str, f: tuple[datetime, datetime]) -> dict:
    inainte, dupa = cost_la(repo, f[0]), cost_la(repo, f[1])
    return {'saptamana': round(sum(dupa.values()) - sum(inainte.values()), 2), 'luni': dupa}


# ---------------------------------------------------------------- Meta

def _insights(obiect: dict) -> dict:
    rez = {}
    for m in ((obiect.get('insights') or obiect.get('video_insights') or {}).get('data') or []):
        valori = m.get('values') or [{}]
        rez[m['name']] = valori[0].get('value')
    return rez


def _titlu(text: str | None) -> str:
    linii = [l.strip() for l in (text or '').splitlines() if l.strip()]
    if len(linii) > 1 and linii[0].isupper():  # „CE S-A ÎNTÂMPLAT AZI ÎN VÂLCEA” e eticheta seriei
        linii = linii[1:]
    return (linii or ['(fără text)'])[0].removeprefix('Ce s-a întâmplat azi în Vâlcea · ')[:90]


def instagram(graph, ig: str, token: str, fs: list) -> dict:
    rez = {'urmaritori': graph('GET', ig, token, fields='followers_count').get('followers_count')}
    media, dupa = [], {}
    for _ in range(4):
        lot = graph('GET', f'{ig}/media', token, limit=50, fields=f'{IG_CAMPURI},insights.metric({IG_METRICI})', **dupa)
        media += lot.get('data') or []
        cursor = ((lot.get('paging') or {}).get('cursors') or {}).get('after')
        if not cursor or not lot.get('data') or moment(lot['data'][-1]['timestamp']) < fs[1][0]:
            break
        dupa = {'after': cursor}
    rez['postari'] = [{'id': m['id'], 'titlu': _titlu(m.get('caption')), 'cand': m['timestamp'], 'link': m.get('permalink'),
                       'fel': m.get('media_product_type'), 'aprecieri': m.get('like_count'),
                       'comentarii': m.get('comments_count'), **_insights(m)}
                      for m in media if in_fereastra(m['timestamp'], (fs[1][0], fs[0][1]))]
    # timpul de privire se cere pe rând; doar pentru săptămâna raportată, ca să rămână puține cereri
    for p in [p for p in rez['postari'] if p['fel'] == 'REELS' and in_fereastra(p['cand'], fs[0])][:35]:
        try:
            ms = _insights({'insights': graph('GET', f'{p["id"]}/insights', token, metric='ig_reels_avg_watch_time')}
                           ).get('ig_reels_avg_watch_time')
        except RuntimeError as err:
            rez['fara_timp'] = str(err)
            break
        p['secunde_medii'] = round(ms / 1000, 1) if ms else None
    for cheie, f in (('cont', fs[0]), ('cont_inainte', fs[1])):
        try:
            d = graph('GET', f'{ig}/insights', token, metric='reach,profile_views,website_clicks', period='day',
                      metric_type='total_value', since=int(f[0].timestamp()), until=int(f[1].timestamp()))
            rez[cheie] = {m['name']: (m.get('total_value') or {}).get('value') for m in d.get('data') or []}
        except RuntimeError as err:
            rez[cheie] = {'eroare': str(err)}
    return rez


def _toate(graph, cale: str, token: str, dinainte_de: datetime, **parametri) -> list[dict]:
    """Paginile succesive ale unei liste, până la primul element mai vechi decât intervalul."""
    rez, dupa = [], {}
    for _ in range(6):
        d = graph('GET', cale, token, limit=60, **parametri, **dupa)
        lot = d.get('data') or []
        rez += lot
        cursor = ((d.get('paging') or {}).get('cursors') or {}).get('after')
        if not lot or not cursor or moment(lot[-1]['created_time']) < dinainte_de:
            break
        dupa = {'after': cursor}
    return rez


def valabilitate(graph, token: str) -> dict:
    """Până când merge tokenul Meta; None înseamnă că Meta nu dă o dată de expirare."""
    d = graph('GET', 'debug_token', token, input_token=token)['data']
    zi = lambda t: datetime.fromtimestamp(t, timezone.utc).isoformat() if t else None
    return {'expira': zi(d.get('expires_at')), 'acces_date': zi(d.get('data_access_expires_at'))}


def facebook(graph, pagina: str, token: str, fs: list) -> dict:
    rez = {'urmaritori': graph('GET', pagina, token, fields='followers_count').get('followers_count')}
    interval = (fs[1][0], fs[0][1])
    try:
        reels = _toate(graph, f'{pagina}/video_reels', token, interval[0],
                       fields='id,description,created_time,permalink_url,views')
    except RuntimeError as err:
        rez['reels_eroare'] = str(err)
        reels = []
    rez['reels'] = [{'titlu': _titlu(r.get('description')), 'cand': r['created_time'], 'views': r.get('views'),
                     'link': 'https://www.facebook.com' + r.get('permalink_url', '')}
                    for r in reels if in_fereastra(r['created_time'], interval)]
    try:
        postari = _toate(graph, f'{pagina}/posts', token, interval[0], since=int(interval[0].timestamp()),
                         fields='id,message,created_time,permalink_url,shares,reactions.limit(0).summary(true),'
                                'comments.limit(0).summary(true),insights.metric(post_media_view)')
        # fără read_insights, Graph nu dă eroare: câmpul insights lipsește pur și simplu
        rez['postari'] = [{'titlu': _titlu(p.get('message')), 'cand': p['created_time'], 'link': p.get('permalink_url'),
                           'fel': 'reel' if '/reel/' in (p.get('permalink_url') or '') else 'poza',
                           'views': _insights(p).get('post_media_view'),
                           'reactii': p.get('reactions', {}).get('summary', {}).get('total_count'),
                           'comentarii': p.get('comments', {}).get('summary', {}).get('total_count'),
                           'distribuiri': (p.get('shares') or {}).get('count', 0)}
                          for p in postari if in_fereastra(p['created_time'], interval)]
    except RuntimeError as err:
        rez['postari_eroare'] = str(err)
    return rez


# ---------------------------------------------------------------- TikTok

def tiktok(cheie: str, cifre=None) -> dict:
    import buffer
    clipuri = (cifre or buffer.cifre)(cheie)
    return {'clipuri': [{'titlu': _titlu(c['text']), 'cand': c['cand'], 'link': c['link'], 'citit': c['citit'],
                         'views': c.get('views'), 'secunde_medii': c.get('averageTimeWatched'),
                         'reactii': c.get('reactions'), 'comentarii': c.get('comments'), 'distribuiri': c.get('shares')}
                        for c in clipuri]}


# ---------------------------------------------------------------- site

def cloudflare(token: str, fs: list) -> dict:
    def cere(cale, corp=None):
        req = urllib.request.Request(f'https://api.cloudflare.com/client/v4/{cale}', headers={
            'Authorization': f'Bearer {token}', 'Content-Type': 'application/json'},
            data=json.dumps(corp).encode() if corp else None)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as err:
            raise RuntimeError(f'Cloudflare {err.code}') from None
    conturi = cere('accounts').get('result') or []
    if not conturi:
        raise RuntimeError('tokenul Cloudflare nu vede niciun cont')
    grup = 'rumPageloadEventsAdaptiveGroups'
    filtru = lambda f: (f'filter: {{requestHost: "{SITE}", datetime_geq: "{f[0].astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}", '
                        f'datetime_lt: "{f[1].astimezone(timezone.utc):%Y-%m-%dT%H:%M:%SZ}"}}')
    interogare = f'''{{viewer {{accounts(filter: {{accountTag: "{conturi[0]['id']}"}}) {{
        acum: {grup}(limit: 1, {filtru(fs[0])}) {{count sum {{visits}}}}
        inainte: {grup}(limit: 1, {filtru(fs[1])}) {{count sum {{visits}}}}
        pagini: {grup}(limit: 6, {filtru(fs[0])}, orderBy: [count_DESC]) {{count dimensions {{requestPath}}}}
        surse: {grup}(limit: 6, {filtru(fs[0])}, orderBy: [sum_visits_DESC]) {{sum {{visits}} dimensions {{refererHost}}}}
    }}}}}}'''
    r = cere('graphql', {'query': interogare})
    if r.get('errors'):
        raise RuntimeError(f'Cloudflare: {r["errors"][0].get("message", "")[:150]}')
    c = r['data']['viewer']['accounts'][0]
    total = lambda g: {'afisari': g[0]['count'], 'vizite': g[0]['sum']['visits']} if g else {'afisari': 0, 'vizite': 0}
    return {'acum': total(c['acum']), 'inainte': total(c['inainte']),
            'pagini': [(p['dimensions']['requestPath'], p['count']) for p in c['pagini']],
            'surse': [(p['dimensions']['refererHost'] or 'direct', p['sum']['visits']) for p in c['surse']]}


# ---------------------------------------------------------------- raportul

def _procent(parte: int, total: int) -> str:
    return f'{parte} din {total} ({round(100 * parte / total)}%)' if total else '0'


def _nr(v, zecimale: int = 0) -> str:
    return '–' if v is None else f'{v:.{zecimale}f}'.replace('.', ',')


def _sumar(postari: list[dict]) -> dict:
    vazute = [p['views'] for p in postari if p.get('views') is not None]
    timp = [p['secunde_medii'] for p in postari if p.get('secunde_medii')]
    return {'nr': len(postari), 'total': sum(vazute) if vazute else None, 'mediana': median(vazute) if vazute else None,
            'secunde': mean(timp) if timp else None}


def _clasament(postari: list[dict]) -> list[str]:
    ordine = sorted((p for p in postari if p.get('views') is not None), key=lambda p: -p['views'])
    return [f'- {p["views"]} vizionări: [{p["titlu"].replace("[", "(").replace("]", ")")}]({p["link"]})' for p in ordine[:3]]


def markdown(d: dict, fs: list) -> str:
    acum, inainte = fs
    zi = lambda t: f'{t:%d.%m.%Y}'
    L = [f'# Raport {zi(acum[0])}–{zi(acum[1] - timedelta(seconds=1))}', '',
         '| Indicator | Săptămâna aceasta | Săptămâna trecută |', '| --- | ---: | ---: |']
    rand = lambda nume, a, b: L.append(f'| {nume} | {a} | {b} |')
    lipsa = []
    detalii = []

    def bloc(cheie, nume):
        v = d.get(cheie) or {'eroare': 'necitit'}
        if 'eroare' in v:
            lipsa.append(f'- **{nume}:** {v["eroare"]}')
            return None
        return v

    if s := bloc('site', 'Site'):
        rand('Site: vizite', s['acum']['vizite'], s['inainte']['vizite'])
        rand('Site: pagini afișate', s['acum']['afisari'], s['inainte']['afisari'])
        detalii += ['', '## Site', '', 'Cele mai citite pagini:'] + [f'- {n}: {p}' for p, n in s['pagini']]
        detalii += ['', 'De unde vin vizitele:'] + [f'- {n}: {p}' for p, n in s['surse']]
    if ig := bloc('instagram', 'Instagram'):
        pe = [[p for p in ig['postari'] if p['fel'] == 'REELS' and in_fereastra(p['cand'], f)] for f in fs]
        a, b = map(_sumar, pe)
        rand('Instagram: urmăritori (acum)', _nr(ig['urmaritori']), '')
        rand('Instagram: Reels publicate', a['nr'], b['nr'])
        rand('Instagram: vizionări, total', _nr(a['total']), _nr(b['total']))
        rand('Instagram: vizionări pe Reel, mediană', _nr(a['mediana']), _nr(b['mediana']))
        rand('Instagram: secunde privite, medie', _nr(a['secunde'], 1), '')
        ca, cb = ig['cont'], ig['cont_inainte']
        for cheie, nume in (('profile_views', 'vizite pe profil'), ('website_clicks', 'clicuri spre site')):
            if ca.get(cheie) is not None:
                rand(f'Instagram: {nume}', _nr(ca[cheie]), _nr(cb.get(cheie)))
        if ig.get('fara_timp'):
            lipsa.append(f'- **Instagram, secunde privite:** {ig["fara_timp"]}')
        if ca.get('eroare'):
            lipsa.append(f'- **Instagram, vizite pe profil:** {ca["eroare"]}')
        detalii += ['', '## Instagram, cele mai văzute'] + [''] + _clasament(pe[0])
    if fb := bloc('facebook', 'Facebook'):
        pe = [[p for p in fb['reels'] if in_fereastra(p['cand'], f)] for f in fs]
        a, b = map(_sumar, pe)
        rand('Facebook: urmăritori (acum)', _nr(fb['urmaritori']), '')
        rand('Facebook: Reels publicate', a['nr'], b['nr'])
        poze = [_sumar([p for p in fb.get('postari') or [] if p['fel'] == 'poza' and in_fereastra(p['cand'], f)]) for f in fs]
        rand('Facebook: vizionări pe Reels', _nr(a['total']), _nr(b['total']))
        if poze[0]['total'] is not None:
            rand('Facebook: vizionări pe poze', _nr(poze[0]['total']), _nr(poze[1]['total']))
        elif poze[0]['nr']:
            lipsa.append('- **Facebook, vizionările pozelor:** tokenul Meta nu are dreptul read_insights')
        if 'postari' in fb:
            suma = lambda f: sum((p['reactii'] or 0) + (p['comentarii'] or 0) + p['distribuiri']
                                 for p in fb['postari'] if in_fereastra(p['cand'], f))
            rand('Facebook: reacții, comentarii, distribuiri', suma(acum), suma(inainte))
        for cheie in ('reels_eroare', 'postari_eroare'):
            if cheie in fb:
                lipsa.append(f'- **Facebook, {cheie.split("_")[0]}:** {fb[cheie]}')
        vazute = pe[0] + [p for p in fb.get('postari') or [] if p['fel'] == 'poza' and in_fereastra(p['cand'], acum)]
        detalii += ['', '## Facebook, cele mai văzute'] + [''] + _clasament(vazute)
    if tt := bloc('tiktok', 'TikTok'):
        pe = [[c for c in tt['clipuri'] if in_fereastra(c['cand'], f)] for f in fs]
        a, b = map(_sumar, pe)
        rand('TikTok: clipuri publicate', a['nr'], b['nr'])
        rand('TikTok: vizionări, total', _nr(a['total']), _nr(b['total']))
        rand('TikTok: secunde privite, medie', _nr(a['secunde'], 1), _nr(b['secunde'], 1))
        detalii += ['', '## TikTok, cele mai văzute (cifre vechi de cel mult o zi)', ''] + _clasament(tt['clipuri'])
        lipsa.append('- **TikTok, urmăritori:** nu vin prin Buffer')
    if r := bloc('redactie', 'Redacție'):
        a, b = r['acum'], r['inainte']
        rand('Articole publicate', a['articole'], b['articole'])
        rand('Publicate fără corecturi', _procent(a['fara_corecturi'], a['pr_publicate']), _procent(b['fara_corecturi'], b['pr_publicate']))
        rand('Ciorne aruncate', _procent(a['pr_inchise'], a['pr_inchise'] + a['pr_publicate']),
             _procent(b['pr_inchise'], b['pr_inchise'] + b['pr_publicate']))
        rand('Cu sursă oficială', _procent(a['cu_sursa_oficiala'], a['articole']), _procent(b['cu_sursa_oficiala'], b['articole']))
    if c := bloc('cost', 'Cost'):
        rand('Cost API', f'{_nr(c["acum"]["saptamana"], 2)} $', f'{_nr(c["inainte"]["saptamana"], 2)} $')
    v = d.get('token_meta') or {}
    termene = [moment(t) for t in (v.get('expira'), v.get('acces_date')) if t]
    if termene:
        lipsa.append(f'- **Tokenul Meta** trebuie reînnoit până pe {min(termene).astimezone(ORA_LOCALA):%d.%m.%Y, ora %H:%M}')
    return '\n'.join(L + detalii + ['', '## Ce nu s-a putut citi și ce urmează', ''] + lipsa) + '\n'


def aduna(acum: datetime, la_zi: bool = False) -> tuple[dict, list]:
    fs = ferestre(acum, la_zi)
    repo = os.environ.get('GITHUB_REPOSITORY', '')
    d: dict = {'generat': acum.isoformat(), 'interval': [t.isoformat() for t in fs[0]]}

    def incearca(cheie, f):
        try:
            d[cheie] = f()
        except Exception as err:  # un canal căzut nu oprește raportul
            d[cheie] = {'eroare': str(err)[:200] or type(err).__name__}

    surse = json.loads((ROOT / 'editorial/surse.json').read_text(encoding='utf-8'))['sources']
    t1 = {gazda(s['url']) for s in surse if s['tier'] == 'T1'}
    articole = json.loads((ROOT / 'content/articles.json').read_text(encoding='utf-8'))
    if isinstance(articole, dict):
        articole = articole.get('articles') or articole['stories']
    incearca('redactie', lambda: dict(zip(('acum', 'inainte'), (redactie(repo, f, t1, articole) for f in fs))))
    incearca('cost', lambda: dict(zip(('acum', 'inainte'), (cost(repo, f) for f in fs))))
    if token := os.environ.get('CLOUDFLARE_API_TOKEN'):
        incearca('site', lambda: cloudflare(token, fs))
    else:
        d['site'] = {'eroare': 'lipsește tokenul Cloudflare'}
    if cheie := os.environ.get('BUFFER_API_KEY'):
        incearca('tiktok', lambda: tiktok(cheie))
        if 'eroare' in d['tiktok']:  # doar în raport.json, criptat: pot fi și alte conturi ale proprietarului
            import buffer
            incearca('buffer_conturi', lambda: buffer.conturi(cheie))
    else:
        d['tiktok'] = {'eroare': 'lipsește cheia Buffer'}
    try:
        import social
        pagina, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
    except Exception as err:
        d['instagram'] = d['facebook'] = {'eroare': str(err)[:200]}
        return d, fs
    incearca('token_meta', lambda: valabilitate(social.graph, os.environ['META_PAGE_TOKEN']))
    incearca('instagram', lambda: instagram(social.graph, pagina['instagram_business_account']['id'], token, fs))
    incearca('facebook', lambda: facebook(social.graph, pagina['id'], token, fs))
    return d, fs


def main() -> int:
    argumente = [a for a in sys.argv[1:] if a != '--acum']
    if len(argumente) != 1:
        print(__doc__)
        return 2
    iesire = Path(argumente[0])
    iesire.mkdir(parents=True, exist_ok=True)
    d, fs = aduna(datetime.now(timezone.utc), '--acum' in sys.argv)
    (iesire / 'raport.json').write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding='utf-8')
    (iesire / 'raport.md').write_text(markdown(d, fs), encoding='utf-8')
    for cheie in ('site', 'instagram', 'facebook', 'tiktok', 'redactie', 'cost'):
        print(f'{cheie}: {d[cheie].get("eroare", "citit")}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
