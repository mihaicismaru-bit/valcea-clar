"""Analiză de o singură dată (nu se integrează): copertele Reelurilor publicate, doar citire."""
import io, json, os, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw
import social
social_pag, token = social.deschide_pagina(os.environ['META_PAGE_TOKEN'])
ig = social.graph('GET', social_pag, token, fields='instagram_business_account')['instagram_business_account']['id']
Path('raport').mkdir(exist_ok=True)
def toate(cale, campuri, maxim=120):
    r, dupa = [], {}
    while len(r) < maxim:
        d = social.graph('GET', cale, token, limit=50, fields=campuri, **dupa)
        r += d.get('data', [])
        c = d.get('paging', {}).get('cursors', {}).get('after')
        if not c or not d.get('data'):
            break
        dupa = {'after': c}
    return r
def plansa(nume, lista, cheie):
    foi = Image.new('RGB', (10 * 180, (len(lista) + 9) // 10 * 330), 'white')
    d = ImageDraw.Draw(foi)
    for i, x in enumerate(lista):
        u = x.get(cheie)
        try:
            im = Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=20).read())).convert('RGB')
            im.thumbnail((170, 302)); foi.paste(im, (i % 10 * 180, i // 10 * 330 + 22))
        except Exception as e:
            print('fara coperta', i, type(e).__name__)
        d.text((i % 10 * 180 + 4, i // 10 * 330 + 2), str(i), fill='black', font_size=18)
    foi.save(f'raport/{nume}.jpg', quality=72)
    json.dump([{k: v for k, v in x.items() if k != cheie} for x in lista], open(f'raport/{nume}.json', 'w'))
im = [x for x in toate(f'{ig}/media', 'id,timestamp,caption,media_product_type,thumbnail_url') if x.get('media_product_type') == 'REELS']
for x in im: x['caption'] = (x.get('caption') or '')[:60]
plansa('ig', im, 'thumbnail_url')
fb = toate(f'{social_pag}/video_reels', 'id,created_time,description,views,picture')
for x in fb: x['description'] = (x.get('description') or '')[:60]
plansa('fb', fb, 'picture')
print(len(im), len(fb))
