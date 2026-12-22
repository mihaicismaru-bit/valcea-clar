import sys,os,re,json
sys.path.insert(0,'scripts'); import colectare as c
B='https://dm.primariavl.ro/dm/2026/hotarari.nsf/'
for u in [B+'vwHotarariByAn?ReadViewEntries&Count=6',B+'vwHotarariByAn?ReadViewEntries&OutputFormat=JSON&Count=6',B+'vwHotarariByAn?OpenView&Count=20',B,'https://dm.primariavl.ro/','https://dm.primariavl.ro/dm/2026/','https://dm.primariavl.ro/dm/urbanism.nsf']:
    try:
        rob={}; print('##',u,c._robots_permite(u,rob)); s,h=c.descarca(u); print(s,len(h)); print(h[:2600].replace('\n',' '))
    except Exception as e: print('E',repr(e)[:200])
import anthropic
cl=anthropic.Anthropic()
def cauta(q,n):
    r=cl.messages.create(model='claude-haiku-5-5',max_tokens=6000,output_config={'effort':'low'},tools=[{'type':'web_search_20260318','name':'web_search','max_uses':n,'allowed_callers':['direct'],'user_location':{'type':'approximate','city':'Râmnicu Vâlcea','country':'RO','timezone':'Europe/Bucharest'}}],messages=[{'role':'user','content':q}])
    print('==',r.stop_reason,r.usage.input_tokens,r.usage.output_tokens,r.usage.server_tool_use)
    for b in r.content:
        if b.type=='server_tool_use': print('  Q',b.input)
        elif b.type=='web_search_tool_result':
            if isinstance(b.content,list):
                for x in b.content: print('   ',x.page_age,'|',x.title[:80],'|',x.url)
            else: print('   ERR',b.content)
        elif b.type=='text': print('  T',b.text[:700])
cauta('Azi e 22 decembrie 2026. Caută știrile și anunțurile din ultimele 2 zile din județul Vâlcea (România). Fă 3 căutări diferite, în română: una generală, una despre primării și comune, una despre instituții (Prefectură, CJ, CET Govora, drumuri). Răspunde doar cu „gata”.',3)
cauta('Un ziar local scrie: „CET Govora plătește gazul de aproape patru ori mai scump. Constantin Rădulescu cere deblocarea urgentă a cotei la preț reglementat” (22 decembrie 2026). Caută sursa de bază: comunicatul, hotărârea sau pagina oficială a instituției. Nu presă. La final scrie câte o linie „SURSA: <url>” pentru fiecare pagină oficială găsită care vorbește exact despre acest fapt, sau „SURSA: niciuna”.',3)
