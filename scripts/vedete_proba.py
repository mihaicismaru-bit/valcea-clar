"""Probă temporară: ce poate citi tokenul Meta prin API-ul oficial (fără scraping)."""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from social import deschide_pagina, graph
tok = os.environ.get('META_PAGE_TOKEN', '')
if not tok:
    sys.exit('fără token')
try:
    print('permisiuni:', [p['permission'] for p in graph('GET', 'me/permissions', tok)['data'] if p['status'] == 'granted'])
except RuntimeError as e:
    print('permisiuni:', e)
pagina, ptok = deschide_pagina(tok)
ig = pagina['instagram_business_account']['id']
for p in ['985063881629300', '100057649411665', 'csvalcea1924']:
    try:
        d = graph('GET', f'{p}/posts', ptok, fields='message,created_time', limit=2)
        print('FB', p, 'OK', len(d['data']))
    except RuntimeError as e:
        print('FB', p, e)
M = 'media.limit(3){caption,media_type,media_product_type,media_url,permalink,timestamp,children{media_url,media_type}}'
for u in sys.argv[1:]:
    for nume, t in (('user', tok), ('pagina', ptok)):
        try:
            b = graph('GET', ig, t, fields=f'business_discovery.username({u}){{username,name,biography,followers_count,media_count,{M}}}')['business_discovery']
        except RuntimeError as e:
            print('IG', u, nume, e)
            continue
        print('IG', u, 'OK cu', nume, '|', b.get('name'), '|', b.get('followers_count'), '|', (b.get('biography') or '').replace('\n', ' / ')[:150])
        for m in b.get('media', {}).get('data', []):
            print('    ', m['timestamp'][:10], m['media_type'], 'poza' if m.get('media_url') else 'FARA media_url', len(m.get('children', {}).get('data', [])), m['permalink'], '|', (m.get('caption') or '')[:90].replace('\n', ' '))
        break
