
import sys,json
from datetime import datetime,timezone
sys.path.insert(0,'scripts')
import anthropic,cautare,redactie
surse=json.load(open('editorial/surse.json'))['sources']
cl=anthropic.Anthropic(); cost=redactie.Cost(None)
orig=cautare.cauta
def cu_log(*a):
    r,t=orig(*a)
    for x in r: print('   ',x['vechime'],'|',x['titlu'][:70],'|',x['url'])
    print('  T',t[-600:]); return r,t
cautare.cauta=cu_log
now=datetime.now(timezone.utc)

print('cost',cost.rulare)
import colectare
B=next(s for s in surse if s['id']=='primaria-rmv-hcl'); docs=[{**x,'tier':'T1'} for x in colectare.linkuri_domino(colectare.descarca(B['url'])[1],B['url'])]
b=cautare.sursa_de_baza(cl,cost,surse,'10 milioane de lei pentru căldura din Râmnicu Vâlcea! Consiliul Local a aprobat banii în unanimitate','','22.12.2026',docs)
print('BAZA-HCL',b,cost.rulare)
for u in b: print(redactie.descarca_sursa(u)[:600])
