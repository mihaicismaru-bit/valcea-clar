import re, sys, itertools, unicodedata, socket
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse
sys.path.insert(0,'scripts')
import colectare as c
c.TIMEOUT=12
L='''Alunu;Amărăști;Bălcești;Berbești;Berislăvești;Boișoara;Bujoreni;Bunești;Câineni;Cernișoara;Copăceni;Costești;Crețeni;Dăești;Dănicei;Diculești;Drăgășani;Drăgoești;Frâncești;Ghioroiu;Glăvile;Golești;Grădiștea;Gușoeni;Ionești;Lăcusteni;Lădești;Laloșu;Lăpușata;Livezi;Lungești;Măciuca;Malaia;Măldărești;Mateești;Milcoiu;Mitrofani;Muereasca;Ocnele Mari;Olanu;Orlești;Oteșani;Păușești;Perișani;Pesceana;Popești;Prundeni;Racovița;Roești;Runcu;Sălătrucel;Scundu;Sinești;Șirineasa;Slătioara;Stănești;Ștefănești;Stoenești;Stoilești;Stroești;Șușani;Sutești;Tetoiu;Titești;Vaideeni;Valea Mare;Voicești'''.split(';')
def fara(s): return unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
for u in ('http://www.dpfbl.mdrap.ro/VL.html','http://www.dpfbl.mdrap.ro/VL-MO-local.html','https://djepvalcea.ro/portal-djep/valcea/despre-noi/organizare/72/primarii-judet-valcea-stare-civila'):
    try:
        h=c.descarca(u)[1]; print('##',u,len(h))
        for x in sorted(set(re.findall(r'href="(https?://[^"]+)"',h))|set(re.findall(r'www\.[\w.-]+\.ro\S*',h))): print('L',x)
    except Exception as e: print('##',u,e)
def incearca(n):
    s=fara(n); v={s.replace(' ',''),s.replace(' ','-')}; out=[]
    for x in v:
        for p in ('primaria{}.ro','primaria-{}.ro','comuna{}.ro','comuna-{}.ro','primaria{}vl.ro','primaria{}-vl.ro','primaria-{}-valcea.ro','primaria{}valcea.ro','primaria{}-valcea.ro','comuna{}valcea.ro','comuna-{}-valcea.ro','primariacomunei{}.ro','{}.ro','oras{}.ro','orasul{}.ro','orasul-{}.ro'):
            d=p.format(x)
            for g in (d,'www.'+d):
                try: socket.getaddrinfo(g,443)
                except OSError: continue
                for sch in ('https://','http://'):
                    try:
                        if not c._robots_permite(sch+g+'/',{}): out.append(f'{n}: {g} ROBOTS'); break
                        st,h=c.descarca(sch+g+'/')
                    except Exception as e: er=f'{type(e).__name__} {e}'[:70]; out.append(f'{n}: {sch}{g} ERR {er}'); continue
                    t=re.search(r'(?is)<title[^>]*>(.*?)</title>',h); vl=len(re.findall(r'(?i)v(â|a|&acirc;)lcea',h))
                    ln=[l['url']+' ~'+l['text'][:30] for l in c.extrage_linkuri(h,sch+g+'/') if re.search(r'(?i)anun[tț]|nout|[sș]tiri|comunicat|eveniment|hotar|proiecte',l['url']+l['text'])][:9]
                    out.append(f'{n}: OK {sch}{g} vl={vl} [{" ".join((t[1] if t else "").split())[:60]}] '+' ; '.join(ln)); break
                else: continue
                break
    return out or [f'{n}: NIMIC']
with ThreadPoolExecutor(24) as ex:
    for r in ex.map(incearca,L):
        for x in r: print('C',x)
