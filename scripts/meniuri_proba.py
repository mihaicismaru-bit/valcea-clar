"""Probă temporară: site-urile proprii ale restaurantelor și API-ul oficial Instagram."""
import html, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from social import deschide_pagina, graph
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'}), timeout=20) as r: return r.status, r.read(2_000_000).decode('utf-8', 'replace')
    except Exception as e: return 0, str(e)[:200]
def txt(t): return html.unescape(' '.join(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', t)).split()))
J = [('https://www.gallo-nero.ro/llms.txt', 1, 5000), ('https://www.gallo-nero.ro/product/meniul-zilei/', 0, 2500),
     ('https://www.bulevardhotel.ro/restaurant/', 0, 1500), ('https://www.bulevardhotel.ro/page-sitemap.xml', 1, 2500)]
for u, brut, n in J:
    s, t = get(u); print('WEB', u, s, (t if brut else txt(t))[:n])
tok = os.environ['META_PAGE_TOKEN']; pag, _ = deschide_pagina(tok); ig = pag['instagram_business_account']['id']
def pr(n):
    try: c = graph('GET', ig, tok, fields=f'business_discovery.username({n}){{username,name,followers_count,website,biography,media.limit(50){{caption,media_type,timestamp,permalink}}}}')['business_discovery']
    except Exception as e: return [f'NU {n} {str(e)[:120]}']
    m = (c.get('media') or {}).get('data') or []
    z = [p for p in m if re.search(r'(?i)meniu\w* (zilei|de azi|de ast[aă]zi)|pr[aâ]nz', p.get('caption') or '')]
    return [f'DA {n} | {c.get("name")} | {c.get("followers_count")} | {c.get("website")} | {" ".join((c.get("biography") or "").split())[:120]} | {[p["timestamp"][:10] for p in (m[:1] + m[-1:])]} | meniu: {len(z)}'] + ['  ' + p['timestamp'][:16] + ' ' + p['permalink'] + ' ' + ' '.join(p['caption'].split())[:300] for p in z[:3]]
C = 'old_city_garden simfoniarestaurant simfonia_boutique_hotel taverna.laguna gallonerovalcea hanulhaiducilor.valcea necciro restaurant_mezza_luna restaurantqueen ristorante.damici beanbeltbistro artistapub latrattoriavalcea theparkhorezu forestretreatspa happygardenpub zadisrmvalcea gyros.time zan.hotel patizzeria pasindora pensiunedenisa bistroleburger.ro'.split()
with ThreadPoolExecutor(5) as g:
    for o in g.map(pr, C):
        for l in o: print('IG', l)
