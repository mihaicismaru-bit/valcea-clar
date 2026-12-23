"""Probă temporară 2."""
import json, os, re, sys, urllib.request, html
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from social import deschide_pagina, graph
from vedete import cont_public
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'}), timeout=20) as r: return r.status, r.read(2_000_000).decode('utf-8', 'replace')
    except Exception as e: return 0, str(e)[:200]
def txt(t): return html.unescape(' '.join(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', t)).split()))
def w(j):
    u, rx, a, b = j
    s, t = get(u); x = t if rx == 'RAW' else txt(t)
    if rx in ('RAW', 'TXT'): return u, s, x[:b]
    return u, s, [x[max(0, m.start()-a):m.end()+b] for m in re.finditer(rx, x)][:3]
J = [('https://gallo-nero.ro/robots.txt','RAW',0,500),('https://gallo-nero.ro',r'Meniul Zilei',100,900),('https://gallo-nero.ro/wp-json/wc/store/v1/products?search=meniul+zilei','RAW',0,3500),
('https://www.gallo-nero.ro/termeni-si-conditii/',r'(?i)proprietate|reproduc|copier|drept(uri)? de autor',100,500),
('https://www.bulevardhotel.ro/robots.txt','RAW',0,300),('https://www.bulevardhotel.ro',r'Meniul? ',60,200),
('https://www.papadream.ro/termeni-si-conditii',r'(?i)proprietate|reproduc|copyright|automat',150,500),
('https://www.papadream.ro/termeni-si-conditii','TXT',0,2500),
('https://www.papadream.ro/meniul-zilei',r'Mezza Luna',50,500),
('https://zilesinopti.ro/locuri/simfonia-restaurant/',r'(?i)facebook|instagram',50,100),
('https://www.facebook.com/plugins/page.php?href=https%3A%2F%2Fwww.facebook.com%2FBulevardValcea&tabs=timeline&width=340&height=500','RAW',0,300),
('https://www.instagram.com/gallonerovalcea/embed/','RAW',0,200)]
with ThreadPoolExecutor(8) as g:
    for r in g.map(w, J): print('WEB', *r)
s, t = get('https://www.bulevardhotel.ro'); print('WEB LINKURI', sorted(set(re.findall(r'href="([^"]*(?:restaurant|meniu|comand)[^"]*)"', t)))[:20])
tok = os.environ['META_PAGE_TOKEN']; pag, _ = deschide_pagina(tok); ig = pag['instagram_business_account']['id']
def pr(n):
    try: c = graph(ig, tok, fields=f'business_discovery.username({n}){{username,name,followers_count,website,biography,media.limit(50){{caption,media_type,timestamp,permalink}}}}')['business_discovery']
    except Exception as e: return [f'NU {n} {str(e)[:120]}']
    m = c['media']['data']; z = [p for p in m if re.search(r'(?i)meniu\w* (zilei|de azi|de astazi|de astăzi)|pr[aâ]nz', p.get('caption') or '')]
    return [f'DA {n} | {c.get("name")} | {c.get("followers_count")} | {c.get("website")} | {" ".join((c.get("biography") or "").split())[:120]} | {m[0]["timestamp"][:10]}..{m[-1]["timestamp"][:10]} | meniu: {len(z)}'] + ['  ' + p['timestamp'][:16] + ' ' + p['permalink'] + ' ' + ' '.join(p['caption'].split())[:300] for p in z[:3]]
C = 'old_city_garden simfoniarestaurant simfonia_boutique_hotel taverna.laguna gallonerovalcea hanulhaiducilor.valcea necciro restaurant_mezza_luna restaurantqueen ristorante.damici beanbeltbistro artistapub latrattoriavalcea dabodoner theparkhorezu forestretreatspa happygardenpub zadisrmvalcea gyros.time zan.hotel patizzeria pasindora pensiunedenisa bistroleburger.ro catering.valcea hotelstogu.olanesti'.split()
with ThreadPoolExecutor(5) as g:
    for o in g.map(pr, C):
        for l in o: print('IG', l)
