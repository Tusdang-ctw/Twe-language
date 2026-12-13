"""Two fresh candidates, selected without private evaluator feedback."""
import pathlib,sys,json,time,statistics,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from planar_benchmark import TASKS,api,evaluate,extract,write,SYSTEM
from audit_planar import strict
from planar_v14 import compile_source
from twe_extended2 import Diagnostic
from example_bank import prompt
from contracts import public_contract,apply
from guidance import assess
dest=ROOT/'results/dual-23';dest.mkdir(parents=True,exist_ok=False)
model='qwen2.5-coder:1.5b'
write(dest/'config.json',{'model':next(m for m in api('/api/tags')['models'] if m['name']==model),'seed':42,'protocol':'2 independent candidates; original and retrieved example; public declaration reconciliation; rank before private tests','hashes':{f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in ['bench/dual_v14.py','example_bank.py','planar_v14.py','compat_v14.py','contracts.py','guidance.py','bench/tasks.json']}})
rows=[]
for t in TASKS:
 public=t['prompt'];system2,example=prompt(public);cs=[]
 for label,system in [('compact',SYSTEM),('retrieved',system2)]:
  start=time.perf_counter()
  r=api('/api/chat',{'model':model,'messages':[{'role':'system','content':system},{'role':'user','content':public}],'stream':False,'options':{'temperature':.1,'seed':42,'num_ctx':4096,'num_predict':1200}})
  raw=r['message']['content'];src=extract(raw);c={'label':label,'system':system,'raw':raw,'source':src,'code':src,'wall_seconds':round(time.perf_counter()-start,4),'tokens':r.get('eval_count'),'compiled':False,'rank':[-1,-1]}
  try:
   ir=compile_source(src);con=public_contract(public,ir);n,total,checks=assess(public,ir,con)
   c.update(compiled=True,rank=[n,total],public_checks=checks,contract=con)
   try:
    code,changes=apply(ir,con);new=compile_source(code);n2,total2,checks2=assess(public,new,con)
    if n2>=n:c.update(code=code,changes=changes,rank=[n2,total2],public_checks=checks2)
   except (Diagnostic,ValueError,TypeError,KeyError,OverflowError,RecursionError) as e:c['contract_error']=str(e)
  except (Diagnostic,ValueError,TypeError,KeyError,OverflowError,RecursionError) as e:c['error']=str(e)
  cs.append(c)
 # No hidden evaluator feedback before this selection.
 # Prefer retrieved version on ties: it is the stronger fixed direct configuration.
 chosen=max(range(len(cs)),key=lambda i:(cs[i]['compiled'],cs[i]['rank'][0]-2*(cs[i]['rank'][1]-cs[i]['rank'][0]),cs[i]['rank'][0],i))
 code=cs[chosen]['code'];ev=evaluate(code,t);se=strict(t,code) if ev['compiled'] else ev
 row={'id':t['id'],'candidates':cs,'selected':chosen,'evaluation':ev,'strict':se};rows.append(row)
 (dest/(t['id']+'.twn')).write_text(code,encoding='utf-8');write(dest/'trials.json',rows)
 print(t['id'],ev['score'],se['score'],cs[chosen]['label'],flush=True)
 summary={'completed_trials':len(rows),'score':round(statistics.mean(x['evaluation']['score'] for x in rows),3),'strict_score':round(statistics.mean(x['strict']['score'] for x in rows),3),'compiled':sum(x['evaluation']['compiled'] for x in rows),'strict_passed':sum(x['strict']['passed'] for x in rows),'calls':sum(len(x['candidates']) for x in rows),'tokens':sum(c['tokens'] or 0 for x in rows for c in x['candidates'])}
 write(dest/'summary.json',summary)
print(json.dumps(summary,indent=2),flush=True)
