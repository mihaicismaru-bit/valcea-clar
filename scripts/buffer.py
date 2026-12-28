#!/usr/bin/env python3
"""Buffer: calea spre TikTok @valceaclar, pentru publicare și pentru cifre.

TikTok nu aprobă aplicații făcute doar pentru conturile proprii, iar una neaprobată publică
numai privat; Buffer e o aplicație aprobată. Cheia (BUFFER_API_KEY) poate deschide și alte
conturi ale proprietarului, deci contul se alege după rețea și nume exact, altfel ne oprim.

    python3 scripts/buffer.py                # arată dacă se vede contul TikTok; nu publică nimic
    python3 scripts/buffer.py proba x.mp4    # urcă un clip ca ciornă în Buffer și o șterge; nu publică nimic
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

API = 'https://api.buffer.com'
INCARCARE = 'https://uploads.buffer.com/uploads'
CONT = 'valceaclar'
MAX_VIDEO = 100_000_000  # limita Buffer pentru o încărcare dintr-o singură cerere


class Refuzat(RuntimeError):
    """Buffer a răspuns și nu a primit cererea: se poate încerca din nou."""


class Neclar(RuntimeError):
    """Fără răspuns clar: postarea poate exista, deci nu se retrimite singură."""


def trimite(url: str, cheie: str, date: bytes, antete: dict, timp: int = 60) -> dict:
    req = urllib.request.Request(url, data=date, method='POST', headers={
        'Authorization': f'Bearer {cheie}', 'User-Agent': 'ValceaClarBot/1.0 (+https://valceaclar.ro/despre/)', **antete})
    try:
        with urllib.request.urlopen(req, timeout=timp) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as err:
        raise (Refuzat if err.code < 500 else Neclar)(f'Buffer HTTP {err.code}') from None
    except (OSError, ValueError) as err:
        raise Neclar(f'Buffer nu a răspuns clar ({type(err).__name__})') from None


def cere(cheie: str, interogare: str, variabile: dict | None = None) -> dict:
    r = trimite(API, cheie, json.dumps({'query': interogare, 'variables': variabile or {}}).encode(),
                {'Content-Type': 'application/json'})
    if r.get('errors'):
        raise Refuzat('Buffer: ' + '; '.join(str(e.get('message')) for e in r['errors'])[:250])
    return r['data']


def canal(cheie: str, cere=cere) -> tuple[str, str]:
    """(organizația, canalul) pentru TikTok @valceaclar."""
    gasite = []
    for org in cere(cheie, 'query { account { organizations { id } } }')['account']['organizations']:
        canale = cere(cheie, 'query { channels(input: {organizationId: %s}) { id name service isDisconnected } }'
                      % json.dumps(org['id']))['channels']
        gasite += [(org['id'], c) for c in canale
                   if c['service'] == 'tiktok' and (c['name'] or '').strip().lstrip('@').casefold() == CONT]
    if len(gasite) != 1:
        raise Refuzat(f'în Buffer nu e conectat contul TikTok @{CONT}')
    org, c = gasite[0]
    if c['isDisconnected']:
        raise Refuzat(f'TikTok @{CONT} e deconectat în Buffer și trebuie reconectat acolo')
    return org, c['id']


def conturi(cheie: str, cere=cere) -> list[dict]:
    """Conturile conectate, pentru diagnostic. Nu se tipăresc: jurnalul rulărilor e public."""
    orgs = cere(cheie, 'query { account { organizations { id } } }')['account']['organizations']
    return [c for org in orgs for c in cere(
        cheie, 'query { channels(input: {organizationId: %s}) { name displayName service isDisconnected externalLink } }'
        % json.dumps(org['id']))['channels']]


def incarca(cheie: str, org: str, video: Path, trimite=trimite, cere=cere, dormi=None) -> str:
    import base64
    import time
    b64 = lambda t: base64.b64encode(t.encode()).decode()
    date = video.read_bytes()
    if len(date) > MAX_VIDEO:
        raise Refuzat(f'{video.name} are peste 100 MB')
    fisier = trimite(INCARCARE, cheie, date, {
        'Tus-Resumable': '1.0.0', 'Content-Type': 'application/offset+octet-stream', 'Upload-Length': str(len(date)),
        'Upload-Metadata': f'filename {b64(video.name)},organizationId {b64(org)}'}, 600)
    stare = fisier.get('status', 'ready')
    for _ in range(20):
        if stare != 'processing':
            break
        (dormi or time.sleep)(15)
        noduri = cere(cheie, 'query { assets(input: {organizationId: %s, ids: [%s]}) { edges { node { status } } } }'
                      % (json.dumps(org), json.dumps(fisier['id'])))['assets']['edges']
        stare = noduri[0]['node']['status'] if noduri else 'failed'
    if stare != 'ready':
        raise Refuzat(f'Buffer nu a putut procesa {video.name} ({stare})')
    return fisier['id']


def postare(canal_id: str, text: str, fisier: str, la: datetime | None, acum: datetime, ai: bool = True) -> dict:
    """`ai` pune eticheta TikTok de conținut AI; clipurile cu personaje o poartă întotdeauna."""
    d = {'channelId': canal_id, 'text': text, 'assets': [{'video': {'id': fisier}}], 'schedulingType': 'automatic',
         'needsApproval': False, 'mode': 'shareNow',
         'metadata': {'tiktok': {'isAiGenerated': ai, 'isBrandOrganic': False, 'isBrandedContent': False}}}
    if la and la > acum + timedelta(minutes=2):
        d |= {'mode': 'customScheduled', 'dueAt': la.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.000Z')}
    return d


def creeaza(cheie: str, date: dict, cere=cere) -> str:
    r = cere(cheie, '''mutation Creeaza($input: CreatePostInput!) { createPost(input: $input) {
        ... on PostActionSuccess { post { id } }
        ... on MutationError { message } } }''', {'input': date})['createPost']
    if not r.get('post'):
        raise Refuzat(str(r.get('message', 'refuzat fără motiv'))[:250])
    return r['post']['id']


def publica(cheie: str, video: Path, text: str, e: dict, salveaza, la: datetime | None = None, ai: bool = True,
            acum: datetime | None = None) -> bool:
    """Trimite un clip pe TikTok și ține evidența în `e`, ca să nu plece de două ori."""
    if e.get('tiktok'):
        print(f'TikTok: trimis deja sau neclar ({e["tiktok"]}).')
        return True
    try:
        if not cheie:
            raise Refuzat('secretul BUFFER_API_KEY lipsește')
        org, canal_id = canal(cheie)
        date = postare(canal_id, text, incarca(cheie, org, video), la, acum or datetime.now(timezone.utc), ai)
        e['tiktok'] = 'neclar: verifică în Buffer'  # rămâne așa dacă rularea moare înainte de răspuns
        salveaza()
        e['tiktok'] = creeaza(cheie, date)
        e.pop('eroare_tiktok', None)
        print(f'TikTok, prin Buffer: {video.stem}')
    except (Refuzat, Neclar) as err:
        if isinstance(err, Refuzat):
            e.pop('tiktok', None)
        e['eroare_tiktok'] = str(err)[:200]
        print(f'Eroare TikTok la {video.stem}: {e["eroare_tiktok"]}')
    salveaza()
    return 'eroare_tiktok' not in e


def proba(cheie: str, video: Path) -> str:
    """Tot drumul unei publicări, dar ca ciornă, pe care o ștergem la sfârșit."""
    org, canal_id = canal(cheie)
    date = postare(canal_id, 'Probă tehnică. Personaj AI.', incarca(cheie, org, video), None, datetime.now(timezone.utc))
    ciorna = creeaza(cheie, date | {'mode': 'addToQueue', 'saveToDraft': True})
    stare = cere(cheie, 'query { post(input: {id: %s}) { status } }' % json.dumps(ciorna))['post']['status']
    r = cere(cheie, 'mutation { deletePost(input: {id: %s}) { __typename } }' % json.dumps(ciorna))['deletePost']
    return f'ciorna a fost creată (stare: {stare}); ștergere: {r["__typename"]}'


def cifre(cheie: str, cere=cere) -> list[dict]:
    """Clipurile de pe TikTok cu cifrele lor. Buffer le aduce o dată pe zi, deci pot fi vechi de 24 h."""
    org, canal_id = canal(cheie, cere)
    noduri = cere(cheie, 'query { posts(first: 50, input: {organizationId: %s, filter: {status: [sent], channelIds: [%s]}}) '
                  '{ edges { node { id text sentAt dueAt externalLink metricsUpdatedAt metrics { type value } } } } }'
                  % (json.dumps(org), json.dumps(canal_id)))['posts']['edges']
    return [{'text': n['text'], 'cand': n.get('sentAt') or n['dueAt'], 'link': n.get('externalLink'), 'citit': n.get('metricsUpdatedAt'),
             **{m['type']: m['value'] for m in n.get('metrics') or []}} for n in (e['node'] for e in noduri)]


def main() -> int:
    cheie = os.environ.get('BUFFER_API_KEY', '')
    if not cheie:
        print('Secretul BUFFER_API_KEY lipsește.')
        return 1
    try:
        if sys.argv[1:2] == ['proba']:
            print(proba(cheie, Path(sys.argv[2])))
            return 0
        canal(cheie)
    except (Refuzat, Neclar) as err:
        print(f'Oprit: {err}')
        return 1
    print(f'Buffer vede TikTok @{CONT}.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
