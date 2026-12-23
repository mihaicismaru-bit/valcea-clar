"""Probă temporară: ce conturi de restaurante se citesc și ce leagă site-urile lor."""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from social import deschide_pagina, graph
from vedete import cont_public, prima_foto
C = '''old_city_garden simfoniarestaurant taverna.laguna gallonerovalcea hanulhaiducilor.valcea necciro restaurant_mezza_luna
bulevardvalcea bulevard.valcea bistroleburger bistro_leburger leburger.valcea restaurantqueen restaurant_queen queen.valcea restaurant.queen
damici.valcea ristorantedamici ristorante.damici damicivalcea flamingo.valcea restaurantflamingo restaurant.flamingo beanbeltbistro bean.belt.bistro beanbelt
restaurantbelvedere belvedere.valcea lartistapub artistapub lartista.pub pubartista casavechevalcea casaveche.valcea castelrestaurant restaurant.castel
okstreetpub ok.street.pub latrattoriavalcea la.trattoria.valcea zadispizza zadis.pizza gyrostime gyros.time.valcea dabodoner properpizza properpizza.ro
pizzamaestro.ro clubwinners.valcea clubwinners epoque.valcea epoquevalcea restaurantepoque bucatariadanielei bucataria.danielei blagagrill blaga.grill
paradis.valcea paradisroyal chongqinggarden chongqing.garden cheersvalcea ostrovpub sohopubplay soho.pub.play thepark.horezu theparkhorezu dadarestaurant pensiuneadada
turnulcomanca turnul.comanca hotelstogu forestretreatspa zanhotel crystalpalacevalcea hanulhorezu happygardenpub premierpallace premierpalace.horezu
dineandwine dine.wine.dragasani buno.valcea bunovalcea buno.ro fryday.valcea frydayvalcea pizzavital pizza.vital lacoanacami autentic.valcea bunimancarecaacasa buni.valcea 4people.valcea accademiadelgusto accademia.del.gusto.valcea laccademiadelgusto lutcafe popasultreistejari'''.split()
U = '''https://www.oldcitygarden.ro/ https://gallo-nero.ro https://restaurantqueen.ro https://www.damici.ro/ristorante-damici/ https://www.hanulhaiducilor-munteni.ro https://www.castelrestaurant.ro/ https://zadis.ro/ https://gyros-time.ro https://dabodoner.ro https://properpizza.ro https://clubwinners.ro https://www.hotelstogu.ro/ https://www.zanhotel.ro/ https://www.forestspa.ro/restaurant-forest-spa/ https://www.cabana-cozia.ro/ https://restaurante-ok.ro https://pizzamaestro.ro https://www.bulevardhotel.ro https://hotelsimfonia.ro https://catering.valcea.org/meniul-zilei/ https://www.papadream.ro/meniul-zilei https://www.papadream.ro/robots.txt https://www.papadream.ro/termeni-si-conditii https://valceaturistica.ro/ramnicu-valcea/bistro-leburger/ https://zilesinopti.ro/locuri/restaurant-hotel-bulevard-valcea/ https://zilesinopti.ro/locuri/simfonia-restaurant/ https://zilesinopti.ro/locuri/restaurant-casa-veche-ramnicu-valcea/'''.split()
def web(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'ValceaClarBot/1.0 (+https://valceaclar.ro/)'}), timeout=20) as r: t = r.read(2_000_000).decode('utf-8', 'replace')
    except Exception as e: return u, str(e)[:80]
    if u.endswith('robots.txt'): return u, t[:600]
    s = sorted(set(re.findall(r'(?:instagram|facebook)\.com/[\w.\-/]+', t)))[:8]
    og = re.findall(r'property="og:image"[^>]*content="([^"]+)', t)[:1]
    x = ' '.join(re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', t)).split())
    k = [x[max(0, m.start()-120):m.end()+200] for m in re.finditer(r'(?i)reproduc|copier|drepturi de autor|meniul zilei', x)][:4]
    links = sorted(set(re.findall(r'href="([^"]*(?:termeni|conditii|meniu)[^"]*)"', t)))[:8]
    return u, json.dumps([s, og, k, links], ensure_ascii=False)
with ThreadPoolExecutor(10) as g:
    for r in g.map(web, U): print('WEB', *r)
tok = os.environ['META_PAGE_TOKEN']; pag, _ = deschide_pagina(tok); ig = pag['instagram_business_account']['id']
def pr(n):
    try: c = cont_public(ig, tok, n)
    except Exception as e: return [f'NU {n}' + ('' if '110' in str(e) or 'cannot' in str(e).lower() or 'Invalid user' in str(e) else ' ' + str(e)[:140])]
    o = [f'DA {n} | {c.get("name")} | {c.get("followers_count")} | {" ".join((c.get("biography") or "").split())[:160]}']
    for p in ((c.get('media') or {}).get('data') or [])[:6]:
        o.append(f'   {p["timestamp"][:16]} {p["media_type"]} {"foto" if prima_foto(p) else "-"} {" ".join((p.get("caption") or "").split())[:260]}')
    return o
with ThreadPoolExecutor(5) as g:
    for o in g.map(pr, C):
        for l in o: print('IG', l)
