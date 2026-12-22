import sys,re,socket,json,concurrent.futures as cf,urllib.request,urllib.error
from urllib.parse import urlparse
sys.path.insert(0,'scripts')
import colectare as c
from redactie import html_in_text,e_verificare_antirobot
COM="alunu amarasti baile-govora balcesti barbatesti berbesti berislavesti boisoara budesti bujoreni bunesti caineni cernisoara copaceni costesti creteni daesti danicei diculesti dragoesti fartatesti fauresti francesti galicea ghioroiu glavile golesti gradistea gusoeni ionesti irimesti lacusteni ladesti lalosu lapusata livezi lungesti maciuca madulari malaia maldaresti mateesti mihaesti milcoiu mitrofani muereasca nicolae-balcescu olanu orlesti otesani pausesti pausesti-maglasi perisani pesceana pietrari popesti prundeni racovita roesti rosiile runcu salatrucel scundu sinesti sirineasa slatioara stanesti stefanesti stoenesti stoilesti stroesti sutesti susani tetoiu titesti tomsani vaideeni valea-mare vladesti voicesti voineasa zatreni".split()
C="""https://primariavl.ro/ http://www.primariavl.ro/ https://se.primariavl.ro/ https://primariavl.ro/mol/hotarari-consiliu-local
https://www.primariadragasani.ro/informatii-publice/anunturi-publice https://ocne.ro/ https://www.orasbabeni.ro/ https://www.primaria-govora.ro/
https://vl.prefectura.mai.gov.ro/media/presa/ https://vl.politiaromana.ro/ro/stiri-si-media/stiri https://politiaromana.ro/ro/stiri
https://cjvalcea.ro/categorie/consiliul-judetean-la-zi/ https://cjvalcea.ro/informatii-de-interes-public/anunturi/
https://www.sjv.ro/ https://www.sjv.ro/anunturi/anunturi-utile/ https://www.anastaspital.ro/ https://www.spitaluldragoesti.ro/ http://www.dspvalcea.ro/ https://dspvl.ro/ https://spitaldragasani.ro/ https://www.spitaluldragasani.ro/
https://www.bjai.ro/ https://www.traditiivalcene.ro/ https://www.cjrae-valcea.ro/ https://cetgovora.ro/ https://www.djepvalcea.ro/ https://www.dgaspc-vl.ro/ https://memorialulbalcescu.ro/ https://www.muzee-valcea.ro/ https://rajdp.ro/ https://www.scoaladeartevl.ro/ http://www.mirajuloltului.ro/ https://www.csvalcea.ro/ https://www.ccivl.ro/
https://valcea.dsvsa.ro/ https://www.inspectiamuncii.ro/web/itm-valcea https://valcea.insse.ro/ https://olt.insse.ro/ https://cnas.ro/casvl/ https://cas.cnas.ro/casvl/ https://valcea.mmanpis.ro/ https://valcea.mmssf.ro/ https://jandarmeriavalcea.ro/ https://www.jandarmeriavalcea.ro/
https://olt.rowater.ro/ https://olt.rowater.ro/avertizari/avertizari-atentionari-hidrologice-la-nivelul-bh-olt/ https://olt.rowater.ro/comunicate/ https://www.hidro.ro/ https://www.rosilva.ro/ https://valcea.rosilva.ro/ https://gardaforestieravalcea.ro/ https://www.buila.ro/ https://cozia.ro/ https://parcul-cozia.ro/ https://www.parculcozia.ro/
http://craiova.cnadnr.ro/ http://craiova.cnadnr.ro/comunicate https://www.cnadnr.ro/ro/comunicare/comunicate-de-presa https://www.cnadnr.ro/ro/comunicare/informari-trafic https://www.cnair.ro/ http://apmvl.anpm.ro/ https://www.anpm.ro/web/apm-valcea https://www.gnm.ro/
https://www.distributieoltenia.ro/ro/intreruperi https://www.distributieoltenia.ro/intreruperi-programate https://www.chimcomplex.com/ https://chimcomplex.com/ro/ https://www.salrom.ro/ https://www.hidroelectrica.ro/ https://www.apavil.ro/ https://www.etavl.ro/ https://eta-sa.ro/ https://www.piatavl.ro/ https://www.pietevalcea.ro/ https://thermalasistentenergy.ro/ https://www.adivalcea.ro/ https://adiapavalcea.ro/ https://adisalubrizarevalcea.ro/
https://posturi.gov.ro/ https://mediere.anofm.ro/ https://www.anofm.ro/valcea/ https://arhiepiscopiaramnicului.ro/ https://valceaturistica.ro/ https://geoparcolteniadesubmunte.ro/ https://www.brezoiblues.ro/ https://scmramnicuvalcea.ro/ https://fcvl.ro/ https://www.frf-ajf.ro/valcea https://raliulvalcii.ro/ https://ramnicuvalcea.finantariexterne.ro/ https://ticketstore.ro/ https://www.iabilet.ro/bilete-ramnicu-valcea/ https://valcea.djst.ro/ https://djsvalcea.ro/ https://www.cinemageosaizescu.ro/ https://uap.ro/
https://www.parchetulvalcea.ro/ https://ptvalcea.mpublic.ro/ https://portal.just.ro/90/SitePages/prezentare.aspx https://portal.just.ro/90/ https://www.mpublic.ro/ https://www.dna.ro/comunicate.xhtml https://www.diicot.ro/mass-media https://www.curteadeconturi.ro/ https://www.anaf.ro/ https://www.afir.ro/ https://www.e-licitatie.ro/ https://infocons.ro/ https://hcl.usr.ro/
https://agerpres.ro/comunicate https://agerpres.ro/ https://agerpres.ro/tag/valcea https://agerpres.ro/cauta?q=valcea https://www.agerpres.ro/social https://adevarul.ro/stiri-locale/ramnicu-valcea https://stirileprotv.ro/stiri-despre/valcea/ https://www.digi24.ro/eticheta/valcea https://www.digi24.ro/eticheta/ramnicu-valcea https://www.g4media.ro/tag/valcea https://www.g4media.ro/tag/ramnicu-valcea https://www.mediafax.ro/tags/valcea https://www.news.ro/eticheta/valcea https://www.hotnews.ro/tag/valcea https://hotnews.ro/tag/ramnicu-valcea https://www.edupedu.ro/tag/valcea/ https://www.economica.net/tag/valcea https://www.profit.ro/tag/valcea https://spotmedia.ro/tag/valcea https://observatornews.ro/tag/valcea https://www.antena3.ro/tag/valcea https://news.google.com/rss/search?q=V%C3%A2lcea&hl=ro&gl=RO&ceid=RO:ro https://www.economica.net/tag/autostrada-sibiu-pitesti https://www.zf.ro/tags/valcea
https://evenimentvalcean.ro/ https://ziaruldevalcea.ro/ https://www.gazeta-valceana.ro/ https://vocea-valcii.ro/ https://www.impactreal.ro/ https://www.timpuldevalcea.net/ https://www.curierul.ro/ https://www.emitv.ro/ https://ziarulvalcean.ro/ https://www.cronica-valcii.ro/ https://www.vocea-olteniei.ro/ https://www.realitateavalceana.ro/ https://www.primplanpress.ro/ https://www.tribunavalceana.ro/ https://stirileolteniei.ro/valcea/ https://www.gds.ro/Local/Valcea/ https://cronicaolteniei.ro/ https://jurnalulolteniei.ro/ https://hitfm.ro/ https://criterii.ro/ https://valcea1.ro/ https://www.valceatv.ro/ https://etalontv.ro/ https://valcea24.ro/ https://www.valceni.ro/ https://www.amosnews.ro/ https://www.eurovalcea.ro/ https://craiova.ro/ https://www.turnulsfatului.ro/tag/valcea https://curierulderamnic.ro/ https://seintamplainvalcea.ro/ https://www.opiniavl.ro/ https://jurnaluldearges.ro/ https://saptamana.net/ https://www.tvrcraiova.ro/ https://craiova.tvr.ro/""".split()
rob={}
def proba(u):
    r={'u':u}
    try:
        if not c._robots_permite(u,rob): return {**r,'e':'ROBOTS'}
        s,h=c.descarca(u); r['s']=s
        if e_verificare_antirobot(html_in_text(h)): return {**r,'e':'ANTIROBOT'}
        t=re.search(r'(?is)<title[^>]*>(.*?)</title>',h); r['t']=' '.join(t.group(1).split())[:60] if t else ''
        l=c.extrage_linkuri(h,u); r['l']=len(l)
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
