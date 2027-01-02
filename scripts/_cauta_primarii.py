import re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,'scripts')
import colectare as c
c.TIMEOUT=15
S='''Alunu https://alunu.ro
Amărăști https://primariaamarasti.ro
Berbești https://primaria-berbesti.ro
Berislăvești https://primariaberislavesti.ro
Boișoara https://primaria-boisoara.ro
Bujoreni https://primariabujoreni.ro
Bujoreni2 https://comuna-bujoreni.ro
Bujoreni3 https://primaria-bujoreni.ro
Bunești https://primaria-bunesti.ro
Câineni https://comunacaineni.ro
Cernișoara https://primaria-cernisoara.ro
Copăceni https://primaria-copaceni.ro
Costești https://comuna-costesti.ro
Crețeni https://primaria-creteni.ro
Dăești https://daesti.ro
Dănicei https://primaria-danicei.ro
Diculești https://comunadiculesti.ro
Drăgoești https://primariadragoesti-valcea.ro
Frâncești https://primariafrancesti-valcea.ro
Ghioroiu https://primariaghioroiu.ro
Glăvile https://glavile.ro
Golești https://comunagolesti.ro
Grădiștea https://primariagradisteavalcea.ro
Gușoeni https://gusoeni.ro
Ionești https://comunaionestivalcea.ro
Lăcusteni https://lacusteni.ro
Lădești https://primaria-ladesti.ro
Laloșu https://primaria-lalosu.ro
Lăpușata https://primaria-lapusata.ro
Livezi https://primarialivezivalcea.ro
Măciuca https://primaria-maciuca.ro
Malaia https://primariamalaiavl.ro
Măldărești https://primariamaldaresti.ro
Mateești https://primaria-mateesti.ro
Milcoiu https://milcoiu.ro
Mitrofani https://primariamitrofani.ro
Muereasca https://primaria-muereasca.ro
Ocnele https://ocne.ro
Olanu https://primariaolanuvl.ro
Orlești https://primariaorlesti.ro
Oteșani https://otesani.ro
Perișani https://perisani.ro
Pesceana https://primariapesceana-valcea.ro
Popești https://comunapopesti.ro
Prundeni https://primariaprundeni.ro
Racovița https://primaria-racovita.ro
Runcu https://comuna-runcu.ro
Sălătrucel https://salatrucel.ro
Scundu https://primaria-scundu.ro
Sinești https://primariasinesti.ro
Șirineasa https://primariasirineasa.ro
Slătioara https://comunaslatioara.ro
Slătioara2 https://primaria-slatioara.ro
Stoenești https://primaria-stoenesti.ro
Stoilești https://stoilesti.ro
Stroești https://comunastroesti.ro
Șușani https://comuna-susani.ro
Sutești https://primaria-sutesti-valcea.ro
Tetoiu https://primariatetoiu.ro
Titești https://titesti.ro
Vaideeni https://primaria-vaideeni.ro
Valea_Mare https://comuna-valeamare.ro
Voicești https://voicesti.ro'''
K=re.compile(r'(?i)anun[tțţ]|nout[aă][tțţ]|[sș]tiri|comunicat|news|avizier|informar')
B=re.compile(r'(?i)\.(pdf|docx?)$|regulament|vanz|vânz|teren|sedin|ședin|colectiv|20(1\d|2[0-5])|concurs|cariera|achizit|atribuire|mol_|casator')
def un(l):
    n,u=l.split(); out=[]; rob={}
    try: h=c.descarca(u+'/')[1]
    except Exception as e: return [f'{n} ERR {e}'[:120]]
    ls=c.extrage_linkuri(h,u+'/'); an=sum('2026' in x['url']+x['text'] for x in ls)
    out.append(f'{n} ACASA {u}/ linkuri={len(ls)} cu2026={an} vl={len(re.findall("(?i)v[aâ]lcea",h))}')
    P=[x for x in ls if K.search(x['url']+' '+x['text']) and not B.search(x['url']) and len(x['text'])<60]
    P.sort(key=lambda x:(len(x['url'])))
    if not P: out.append(f'{n} MENIU '+' ; '.join(x['url'].split('/',3)[-1][:45]+'~'+x['text'][:22] for x in ls[:45]))
    import time
    for x in P[:4]:
        time.sleep(1)
        try:
            if not c._robots_permite(x['url'],rob): out.append(f'{n}  ROBOTS {x["url"]}'); continue
            h2=c.descarca(x['url'])[1]
        except Exception as e: out.append(f'{n}  ERR {x["url"]} {e}'[:150]); continue
        meniu={y['url'] for y in ls}
        l2=[y for y in c.extrage_linkuri(h2,x['url']) if y['url'] not in meniu]
        a=[y for y in l2 if '2026' in y['url']+y['text']]
        out.append(f'{n}  LISTA {x["url"]} noi={len(l2)} cu2026={len(a)} | '+' | '.join(y['text'][:60] for y in (a or l2)[:3]))
    return out
with ThreadPoolExecutor(30) as ex:
    for r in ex.map(un,S.splitlines()):
        for x in r: print('C',x)
