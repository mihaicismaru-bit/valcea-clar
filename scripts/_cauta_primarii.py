import re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'scripts')
import colectare as c
c.TIMEOUT=15
U='''http://www.primaria-lungesti-vl.ro/ http://www.comunapausesti-otasau.ro/ https://www.comunapausesti-otasau.ro/ https://www.comunaroesti.ro/ http://www.comunaroesti.ro/ http://primaria-lungesti.vl.ro/ http://primaria-pausesti.vl.ro/ http://primaria-roesti.vl.ro/ http://primaria-stefanesti.vl.ro/ http://primaria-sinesti.vl.ro/ http://primaria-balcesti.vl.ro/ http://primaria-dragasani.vl.ro/ https://sinesti-valcea.ro/ http://sinesti-valcea.ro/ http://primaria-vaideeni.ro/VAIDEENI https://comunastanesti.ro/category/anunturi/ https://www.comuna-bujoreni.ro/ https://primaria-mateesti.ro/categorie-document/anunturi-publice/ https://primariagradisteavalcea.ro/category/anunturi/ https://primaria-danicei.ro/blog/ https://primaria-danicei.ro/category/anunturi/ https://primaria-berbesti.ro/category/anunturi/'''.split()
def f(u):
    try: st,h=c.descarca(u)
    except Exception as e: return f'{u} ERR {type(e).__name__} {e}'[:160]
    t=re.search(r'(?is)<title[^>]*>(.*?)</title>',h); l=c.extrage_linkuri(h,u)
    k=[x for x in l if re.search(r'(?i)anun|nout|stiri|știri|2026|comunic|read_nou',x['url']+x['text'])]
    return f'{u} {len(h)} [{" ".join((t[1] if t else "").split())[:50]}] vl={len(re.findall("(?i)v[aâî]lcea",h))} n={len(l)} k={len(k)} '+' ; '.join(x['url'].split('/',3)[-1][:90]+'~'+x['text'][:50] for x in (k or l)[:16])
with ThreadPoolExecutor(22) as ex:
    for x in ex.map(f,U): print('C',x)
