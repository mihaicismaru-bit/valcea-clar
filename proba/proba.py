import json,sys,tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,'scripts')
import anthropic, redactie
c=redactie.Cost(Path(tempfile.mkdtemp())); r=redactie.Redactie(anthropic.Anthropic(),c)
L=[json.loads(l) for l in open('proba/titluri.jsonl')]
def f(a): return a['n'],r.verifica_titlul(a),a['headline']
prim=f(L[0])
with ThreadPoolExecutor(4) as ex: rez=[prim]+list(ex.map(f,L[1:]))
for x in rez: print('PROBA',json.dumps(x,ensure_ascii=False))
print('PROBA COST',c.rulare)
