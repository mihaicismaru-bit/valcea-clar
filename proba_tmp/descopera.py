import sys,re,socket,json,concurrent.futures as cf,urllib.request,urllib.error
from urllib.parse import urlparse
sys.path.insert(0,'scripts')
import colectare as c
from redactie import html_in_text,e_verificare_antirobot
COM="".split()
C="""https://ocne.ro/ https://www.orasbabeni.ro/ https://www.primaria-govora.ro/ https://www.anastaspital.ro/ https://www.spitaluldragoesti.ro/ https://www.bjai.ro/ https://www.traditiivalcene.ro/ https://www.cjrae-valcea.ro/ https://cetgovora.ro/ https://www.djepvalcea.ro/ https://www.dgaspc-vl.ro/ https://memorialulbalcescu.ro/ https://www.muzee-valcea.ro/ https://rajdp.ro/ https://www.scoaladeartevl.ro/ http://www.mirajuloltului.ro/ https://www.csvalcea.ro/ https://www.ccivl.ro/ https://olt.rowater.ro/ https://olt.rowater.ro/avertizari/avertizari-atentionari-hidrologice-la-nivelul-bh-olt/ https://olt.rowater.ro/comunicate/ https://www.rosilva.ro/ https://valcea.rosilva.ro/ https://www.cnair.ro/ https://valceaturistica.ro/ https://raliulvalcii.ro/ https://ramnicuvalcea.finantariexterne.ro/ https://www.cinemageosaizescu.ro/ https://evenimentvalcean.ro/ https://www.gazeta-valceana.ro/ https://vocea-valcii.ro/ https://www.impactreal.ro/ https://www.timpuldevalcea.net/ https://www.emitv.ro/ https://ziarulvalcean.ro/ https://www.vocea-olteniei.ro/ https://www.realitateavalceana.ro/ https://www.primplanpress.ro/ https://www.tribunavalceana.ro/ https://stirileolteniei.ro/valcea/ https://cronicaolteniei.ro/ https://hitfm.ro/ https://criterii.ro/ https://valcea1.ro/ https://www.amosnews.ro/ https://www.eurovalcea.ro/ https://curierulderamnic.ro/ https://seintamplainvalcea.ro/ https://www.opiniavl.ro/ https://jurnaluldearges.ro/ https://saptamana.net/ https://alunu.ro/ https://baile-govora.ro/ https://bailegovora.ro/ https://balcesti.ro/ https://bunesti.ro/ https://comuna-budesti.ro/ https://comuna-bujoreni.ro/ https://comuna-costesti.ro/ https://comuna-runcu.ro/ https://comuna-valeamare.ro/ https://comunabarbatesti.ro/ https://comunadiculesti.ro/ https://comunagolesti.ro/ https://comunapopesti.ro/ https://comunaracovita.ro/ https://comunaslatioara.ro/ https://comunastroesti.ro/ https://comunatitesti.ro/ https://costesti.ro/ https://dragoesti.ro/ https://glavile.ro/ https://gusoeni.ro/ https://lacusteni.ro/ https://milcoiu.ro/ https://nicolae-balcescu.ro/ https://nicolaebalcescu.ro/ https://otesani.ro/ https://perisani.ro/ https://primaria-baile-govora.ro/ https://primaria-berbesti.ro/ https://primaria-boisoara.ro/ https://primaria-budesti.ro/ https://primaria-bujoreni.ro/ https://primaria-bunesti.ro/ https://primaria-cernisoara.ro/ https://primaria-copaceni.ro/ https://primaria-creteni.ro/ https://primaria-danicei.ro/ https://primaria-ladesti.ro/ https://primaria-lalosu.ro/ https://primaria-lapusata.ro/ https://primaria-lungesti-vl.ro/ https://primaria-maciuca.ro/ https://primaria-mateesti.ro/ https://primaria-muereasca.ro/ https://primaria-prundeni.ro/ https://primaria-racovita.ro/ https://primaria-scundu.ro/ https://primaria-stanesti.ro/ https://primaria-stoenesti.ro/ https://primaria-sutesti-valcea.ro/ https://primaria-vaideeni.ro/ https://primaria-vladesti.ro/ https://primariaamarasti.ro/ https://primariaberislavesti.ro/ https://primariabujoreni.ro/ https://primariacomuneicostesti.ro/ https://primariacomuneivaleamare.ro/ https://primariacostesti.ro/ https://primariadragoesti-valcea.ro/ https://primariafrancesti-valcea.ro/ https://primariagalicea-valcea.ro/ https://primariaghioroiu.ro/ https://primariagradistea.ro/ https://primariamalaiavl.ro/ https://primariamaldaresti.ro/ https://primariamitrofani.ro/ https://primariaolanuvl.ro/ https://primariaorlesti.ro/ https://primariapausesti-maglasi.ro/ https://primariapesceana-valcea.ro/ https://primariapietrari.ro/ https://primariaprundeni.ro/ https://primariarosiile.ro/ https://primariasirineasa.ro/ https://primariastefanesti.ro/ https://primariastoenesti.ro/ https://primariasutesti.ro/ https://primariatetoiu.ro/ https://primariavoineasa.ro/ https://racovita.ro/ https://runcu.ro/ https://salatrucel.ro/ https://sinesti-valcea.ro/ https://stoilesti.ro/ https://titesti.ro/ https://voicesti.ro/ https://voineasa.ro/""".split()
rob={}
def proba(u):
    r={'u':u}
    try:
        if not c._robots_permite(u,rob): return {**r,'e':'ROBOTS'}
        s,h=c.descarca(u); r['s']=s
        if e_verificare_antirobot(html_in_text(h)): return {**r,'e':'ANTIROBOT'}
        t=re.search(r'(?is)<title[^>]*>(.*?)</title>',h); r['t']=' '.join(t.group(1).split())[:60] if t else ''
        l=c.extrage_linkuri(h,u); r['l']=len(l); r['tit']=[x['text'][:90] for x in l if len(x['text'])>38][:5]
        r['dec']=len(re.findall(r'(?i)(?:2[0-2]|1\d)[ .\-/](?:12|dec\w*)[ .\-/,]*2026|2026[-/]12[-/]\d\d',h))
        r['vl']=len(re.findall(r'(?i)v[âa]lce',h))
        r['pag']=[x['url'] for x in l if re.search(r'(?i)comunicat|anunt|noutat|stiri|presa|informari|avertiz|intreruper',x['url']+x['text']) and len(x['url'])<130][:9]
        if 'wp-content' in h or 'wp-json' in h: r['wp']=1
    except urllib.error.HTTPError as e: r['e']=f'HTTP {e.code}'
    except Exception as e: r['e']=f'{type(e).__name__}: {str(e)[:90]}'
    return r
def dns(d):
    try: socket.getaddrinfo(d,443); return d
    except Exception: return None
def main():
    socket.setdefaulttimeout(20)
    with cf.ThreadPoolExecutor(24) as ex:
        for r in ex.map(proba,C): print('R',json.dumps(r,ensure_ascii=False),flush=True)
        cand=[]
        for x in COM:
            y=x.replace('-','')
            for n in {x,y}: cand+=[f'primaria{n}.ro',f'primaria-{n}.ro',f'comuna{n}.ro',f'comuna-{n}.ro',f'primaria{n}vl.ro',f'primaria-{n}-vl.ro',f'primaria{n}-valcea.ro',f'primaria-{n}-valcea.ro',f'{n}-valcea.ro',f'{n}.ro',f'primariacomunei{n}.ro',f'primariaoras{n}.ro',f'oras{n}.ro',f'oras-{n}.ro',f'www.primaria{n}.ro',f'www.primaria-{n}.ro',f'www.comuna{n}.ro',f'www.comuna-{n}.ro',f'www.{n}.ro']
        ok=sorted({d for d in ex.map(dns,sorted(set(cand))) if d})
        ok=[d for d in ok if not(d.startswith('www.') and d[4:] in ok)]
        for r in ex.map(lambda d:proba(f'https://{d}/'),ok):
            if r.get('vl') or r.get('e'): print('C',json.dumps(r,ensure_ascii=False),flush=True)
main()
