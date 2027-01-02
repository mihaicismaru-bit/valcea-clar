import re, sys, socket
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'scripts')
import colectare as c, redactie as r
c.TIMEOUT=15
def ia(u):
    try: return c.descarca(u)[1]
    except Exception as e: return f'ERR {type(e).__name__} {e}'
def j1():
    o=[]
    for u in ('https://daesti.ro/','https://ocne.ro/'):
        h=ia(u); i=h.find('read_nou.php'); o.append(f'HTML {u} '+repr(h[max(0,i-1800):i+300]))
    i=re.search(r'read_nou\.php\?ID=\d+',ia('https://daesti.ro/'))
    if i: o.append('TEXT '+repr(r.html_in_text(ia('https://daesti.ro/'+i[0]))[:2500]))
    return o
def leg(u,pat='',n=60):
    h=ia(u)
    if h.startswith('ERR'): return [f'LEG {u} {h[:100]}']
    l=[x for x in c.extrage_linkuri(h,u) if re.search(pat,x['url']+x['text'])]
    return [f'LEG {u} {len(l)} '+' ; '.join(x['url'].split('/',3)[-1][-75:]+'~'+x['text'][:70] for x in l[:n])]
def em(s):
    o=[]
    for u in (f'https://emol.ro/{s}-vl/',f'https://emol.ro/{s}-valcea/',f'https://emol.ro/comuna-{s}-vl/'):
        h=ia(u); o.append(f'EMOL {u} {h[:60]!r} {len(h)}')
    for d in (f'primaria{s}valcea.ro',f'{s}-valcea.ro',f'{s}vl.ro',f'comuna{s}vl.ro',f'comuna-{s}-vl.ro',f'primaria-{s}vl.ro',f'primariacomunei{s}valcea.ro',f'{s}valcea.ro',f'{s}.judetulvalcea.ro',f'primaria-{s}.vl.ro',f'{s}.e-adm.ro',f'primaria-comunei-{s}.ro',f'comuna{s}-valcea.ro',f'primarie{s}.ro',f'primarie-{s}.ro',f'{s}-vl.ro'):
        for g in (d,'www.'+d):
            try: socket.getaddrinfo(g,443); o.append('DNS '+g); break
            except OSError: pass
    return o
T=[j1]+[lambda a=a: leg(*a) for a in [
 ('https://primariabujoreni.ro/',),('http://primaria-vaideeni.ro/','.',60),('https://primaria-danicei.ro/','2026|blog',40),('https://primariagradisteavalcea.ro/','.',130),
 ('https://primariagradisteavalcea.ro/anunturi-generale/','.',130),('https://primaria-berbesti.ro/informatii-de-interes-public/anunturi-de-interes-public/','.',90),('https://comuna-costesti.ro/','/documente/',20),
 ('https://comuna-costesti.ro/documente/','/documente/',12),('https://alunu.ro/','2026|202',15),('https://primaria-bunesti.ro/','/anunturi/',12),('https://primariafrancesti-valcea.ro/','2026',12),
 ('https://primariapesceana-valcea.ro/','upload|2026',15),('https://primariasirineasa.ro/','upload|2026',15),('https://comunastroesti.ro/','upload|2026',15),('https://primaria-scundu.ro/','2026',15),
 ('https://otesani.ro/','2026|/\\d+-',20),('https://primaria-mateesti.ro/categorie-document/anunturi/','.',160),('https://primaria-stoenesti.ro/','notices|news',20),('https://primaria-bujoreni.ro/','judet',5),
 ('https://primariamitrofani.ro/','.',30),('https://comunastanesti.ro/','.',30)]]+[lambda s=s: em(s) for s in ('lungesti','pausesti','roesti','stefanesti','sinesti','balcesti','dragasani')]
with ThreadPoolExecutor(30) as ex:
    for f in ex.map(lambda f:f(),T):
        for x in f: print('C',x[:4500])
