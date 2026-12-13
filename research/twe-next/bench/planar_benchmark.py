#!/usr/bin/env python3
"""TweBench v1. Fixed public prompts, independent private checks, localhost Ollama only."""
import argparse,csv,hashlib,json,os,pathlib,re,statistics,subprocess,sys,time,urllib.request,urllib.error
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from planar_v14 import compile_source
from example_bank import prompt as select_prompt
from twe_extended2 import Diagnostic
from normalize import normalize
from macro import convert
TASKS=json.loads((ROOT/'bench/tasks.json').read_text(encoding='utf-8'))
SYSTEM=(ROOT/'AI_PROMPT_ORIGINAL.txt').read_text(encoding='utf-8')
URL='http://127.0.0.1:11434'
def write(p,obj): p.write_text(json.dumps(obj,indent=2,ensure_ascii=False),encoding='utf-8')
def api(path,data=None,timeout=300):
 req=urllib.request.Request(URL+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
 # Disable proxy use, even if environment variables are configured.
 with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=timeout) as r:return json.load(r)
def extract(raw):
 f=re.fullmatch(r'\s*\x60\x60\x60(?:[A-Za-z0-9_.+-]+)?[ \t]*\r?\n(.*?)\x60\x60\x60\s*',raw,re.S)
 return (f.group(1) if f else raw).strip()+'\n'
def evaluate(code,task):
 try:ir=compile_source(code)
 except (Diagnostic,ValueError,TypeError,OverflowError,RecursionError) as e:return dict(compiled=False,diagnostic=str(e),score=0,passed=False)
 try:
  r=subprocess.run(['node',str(ROOT/'bench/probe_nested.mjs')],input=json.dumps(dict(ir=ir,task=task)),capture_output=True,text=True,encoding='utf-8',timeout=20,check=True)
  ev=json.loads(r.stdout)
 except (subprocess.SubprocessError,ValueError) as e:return dict(compiled=True,score=20,passed=False,evaluator_error=str(e))
 c=ev['contract'];s=ev['scenarios']; cp=sum(x['pass'] for x in c)/len(c);sp=sum(x['pass'] for x in s)/len(s)
 return dict(compiled=True,score=round(20+20*cp+60*sp,2),passed=cp==1 and sp==1,contract=c,scenarios=s)
def check_node():
 try:print('Node:',subprocess.check_output(['node','--version'],text=True).strip())
 except (OSError,subprocess.SubprocessError):sys.exit('Install Node.js 20+ and reopen PowerShell.')
def self_test():
 failed=[]
 for t in TASKS:
  code=(ROOT/'bench/reference'/f"{t['id']}.twn").read_text();r=evaluate(code,t)
  print(t['id'],r['score'], 'PASS' if r['passed'] else 'FAIL')
  if not r['passed']:
   failed.append(t['id']); print(json.dumps(r,indent=2))
  # Negative control: legal but empty game must fail all full-task gates.
  bad=evaluate(f'game "Empty"\nworld {t["mode"]} {json.dumps(t["contract"][1]["value"])}\n',t)
  if bad['passed']:failed.append(t['id']+' negative');print('ERROR empty game passed')
  if evaluate('nonsense',t)['compiled']:failed.append(t['id']+' invalid syntax')
 if failed:sys.exit('Self-test failed: '+', '.join(failed))
 print(f'PASS: {len(TASKS)} reference solutions; {len(TASKS)} empty-program and invalid-syntax controls.')
def feedback(e):
 if not e['compiled']:
  d=e['diagnostic'];hint=''
  for k,v in [('Unknown actor field','Allowed actor fields: at, size, shape, color, move, speed, solid, grid. Delete invalid properties; use grid [columns, rows, spacing] for copies.'),('Unknown event','Use on press Space / on press KeyE / on every 2 / on touch a b. No parentheses or suffixes.'),('when must','Use a new on tick header for each guard. Put when first.'),('Duplicate name','Declare each actor once; use grid for equally spaced copies.'),('Unknown action','Use set x = expression, remove self/other, spawn actor at [x,z], win, lose, message.'),('spawn expects','Use a literal pair of numeric expressions [x,z], not vector arithmetic.'),('Unknown variable','Declare each numeric or boolean state variable at top level.')]:
   if k in d:hint=v;break
  return 'Compiler rejected your code: '+d+'. '+hint+' Rewrite the entire source with the fix. Do not repeat the previous answer.'
 return 'Program compiled but did not meet all requirements. Re-read the original user specification and correct the complete source. Return source only.'
def summary(rows):
 def rate(v):return round(100*sum(v)/len(v),2) if v else None
 def avg(v):return round(statistics.mean(v),3) if v else None
 def med(v):return round(statistics.median(v),3) if v else None
 completed=[r for r in rows if r['attempts'] and not r.get('infra_error')]; first=[r['attempts'][0] for r in completed]; final=[r['attempts'][-1] for r in completed]; live=[a for r in completed for a in r['attempts'] if a.get('metrics')];metrics=[a['metrics'] for a in live]
 return {'completed_trials':len(completed),'infrastructure_errors':sum(bool(r.get('infra_error')) for r in rows),'compile_pass_first_pct':rate([a['evaluation']['compiled'] for a in first]),'game_pass_first_pct':rate([a['evaluation']['passed'] for a in first]),'compile_pass_final_pct':rate([a['evaluation']['compiled'] for a in final]),'game_pass_final_pct':rate([a['evaluation']['passed'] for a in final]),'mean_score_first_100':avg([a['evaluation']['score'] for a in first]),'mean_score_final_100':avg([a['evaluation']['score'] for a in final]),'median_first_wall_seconds':med([a['metrics']['wall_seconds'] for a in first if a.get('metrics')]),'median_trial_wall_seconds':med([sum(a['metrics']['wall_seconds'] for a in r['attempts']) for r in completed if all(a.get('metrics') for a in r['attempts'])]),'mean_generated_tokens_per_trial':avg([sum(a['metrics']['generated_tokens'] for a in r['attempts']) for r in completed if all(a.get('metrics') and a['metrics']['generated_tokens'] is not None for a in r['attempts'])]),'median_generation_tokens_per_second':med([m['tokens_per_second'] for m in metrics if m['tokens_per_second'] is not None])}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--model');p.add_argument('--self-test',action='store_true');p.add_argument('--list',action='store_true');p.add_argument('--export-prompts',type=pathlib.Path);p.add_argument('--offline',type=pathlib.Path,help='Directory containing TASK_ID__SEED__attempt1.twn etc.');p.add_argument('--out',type=pathlib.Path,default=pathlib.Path('results'));p.add_argument('--seeds',nargs='+',type=int,default=[42]);p.add_argument('--rounds',type=int,choices=[1,2],default=2);p.add_argument('--context',type=int,default=4096);p.add_argument('--max-output',type=int,default=1200);p.add_argument('--temperature',type=float,default=.1);p.add_argument('--suite',choices=['all','quick','generation','repair'],default='all');p.add_argument('--repair-mode',choices=['compiler','behavior'],default='behavior');p.add_argument('--timeout',type=int,default=300);a=p.parse_args()
 selected=TASKS if a.suite=='all' else [t for t in TASKS if t['kind']==a.suite] if a.suite!='quick' else [t for t in TASKS if t['id'][:2] in ('01','04','08','13')]
 if a.list:
  for t in selected:print(t['id'],t['kind'],t['mode'])
  return
 if a.export_prompts:
  write(a.export_prompts,{'system':SYSTEM,'tasks':[{'id':t['id'],'prompt':t['prompt']} for t in selected]});print('Exported prompts only:',a.export_prompts);return
 check_node()
 if a.self_test:self_test();return
 if not (a.model or a.offline):p.error('Provide --model YOUR_OLLAMA_MODEL or --offline DIRECTORY')
 if a.model and a.offline:p.error('Choose live or offline mode, not both')
 if len(set(a.seeds))!=len(a.seeds) or a.context<1024 or a.max_output<1 or a.temperature<0:p.error('Invalid seeds/context/output/temperature')
 info={}
 if a.model:
  try:
   tags=api('/api/tags',timeout=15).get('models',[]);matches=[m for m in tags if m['name']==a.model or m['name']==a.model+':latest'];
   if not matches:sys.exit('Model is not installed. Run ollama list and use the exact name.')
   info={'installed_model':matches[0],'ollama_version':api('/api/version',timeout=10)}
  except (OSError,ValueError,urllib.error.URLError) as e:sys.exit(f'Cannot reach local Ollama: {e}. Start Ollama and check ollama list.')
 if a.out.exists() and any(a.out.iterdir()):p.error('Output folder must be new or empty to prevent accidental overwrite')
 a.out.mkdir(parents=True,exist_ok=True)
 hashes={str(f.relative_to(ROOT)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [ROOT/'twe_extended2.py',ROOT/'runtime/engine_nested.mjs',ROOT/'AI_PROMPT_ORIGINAL.txt',ROOT/'bench/tasks.json',ROOT/'bench/probe_nested.mjs',ROOT/'normalize.py',ROOT/'macro.py',ROOT/'nested.py',ROOT/'inferred.py',ROOT/'compat_v14.py',ROOT/'planar_v14.py',ROOT/'bench/planar_benchmark.py',ROOT/'example_bank.py',ROOT/'extended.py',ROOT/'extended2.py',ROOT/'twe_extended.py']}
 cfg={k:str(v) if isinstance(v,pathlib.Path) else v for k,v in vars(a).items()};cfg.update({'suite_version':'1.0','authoring_version':'1.4-planar-retrieval','normalization':'generic aliases and formatting','retry_seed_offset':1,'retry_temperature_floor':0.35,'model_metadata':info,'hashes':hashes,'python':sys.version,'node':subprocess.check_output(['node','--version'],text=True).strip()});write(a.out/'config.json',cfg)
 rows=[];total=len(selected)*len(a.seeds)
 for t in selected:
  for seed in a.seeds:
   prefix=f"{t['id']}__{seed}";system,example=select_prompt(t['prompt']);record={'id':t['id'],'kind':t['kind'],'mode':t['mode'],'seed':seed,'example':example,'system_prompt':system,'attempts':[]};msgs=[{'role':'system','content':system},{'role':'user','content':t['prompt']}]
   for attempt in range(1,a.rounds+1):
    try:
     metrics=None
     if a.offline:raw=(a.offline/f'{prefix}__attempt{attempt}.twn').read_text(encoding='utf-8-sig')
     else:
      start=time.perf_counter();res=api('/api/chat',{'model':a.model,'messages':msgs,'stream':False,'options':{'temperature':a.temperature if attempt==1 else max(a.temperature,.35),'seed':seed+attempt-1,'num_ctx':a.context,'num_predict':a.max_output}},timeout=a.timeout);wall=time.perf_counter()-start;raw=res['message']['content'];n=res.get('eval_count');ns=res.get('eval_duration');metrics={'wall_seconds':round(wall,4),'prompt_tokens':res.get('prompt_eval_count'),'generated_tokens':n,'generation_ns':ns,'load_ns':res.get('load_duration'),'done_reason':res.get('done_reason'),'tokens_per_second':round(n*1e9/ns,3) if n is not None and ns else None}
     if not isinstance(raw,str):raise ValueError('Non-string model output')
     source=extract(raw);conversion_error=None
     try:code=source
     except (Diagnostic,ValueError,TypeError,RecursionError) as e:code='';conversion_error=str(e)
     changes=[];stem=a.out/f'{prefix}__attempt{attempt}';stem.with_suffix('.raw.txt').write_text(raw,encoding='utf-8');stem.with_suffix('.original.twn').write_text(source,encoding='utf-8');stem.with_suffix('.twn').write_text(code,encoding='utf-8');ev=evaluate(code,t) if conversion_error is None else dict(compiled=False,diagnostic=conversion_error,score=0,passed=False);raw_ev=ev;record['attempts'].append({'number':attempt,'metrics':metrics,'evaluation':ev,'raw_evaluation':raw_ev,'normalization_changes':changes});write(stem.with_suffix('.json'),record['attempts'][-1]);
     if ev.get('evaluator_error'):record['infra_error']=ev['evaluator_error'];break
     if ev['passed'] or (a.repair_mode=='compiler' and ev['compiled']):break
     msgs=[{'role':'system','content':system},{'role':'user','content':t['prompt']+'\n\nPrevious rejected source:\n'+source+'\n\n'+feedback(ev)+' Return Twe block source.'}]
    except (OSError,ValueError,KeyError,urllib.error.URLError) as e:record['infra_error']=str(e);break
   rows.append(record);write(a.out/'trials.json',rows);r=record['attempts'][-1]['evaluation'] if record['attempts'] else {};print(f'[{len(rows)}/{total}] {prefix}: '+(f"INFRA ERROR {record['infra_error']}" if record.get('infra_error') else f"{r['score']}/100 | {'PASS' if r['passed'] else 'FAIL'}"),flush=True)
   report={'overall':summary(rows),'by_kind':{k:summary([r for r in rows if r['kind']==k]) for k in ['generation','repair']},'by_mode':{m:summary([r for r in rows if r['mode']==m]) for m in ['2d','3d']},'by_task':{t['id']:summary([r for r in rows if r['id']==t['id']]) for t in selected}};write(a.out/'summary.json',report)
 with (a.out/'scores.csv').open('w',newline='',encoding='utf-8') as f:
  fields=['id','seed','kind','mode','attempts','first_compile','first_pass','first_score','final_compile','final_pass','final_score','infra_error'];w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
  for r in rows:
   at=r['attempts'];e1=at[0]['evaluation'] if at else {};e2=at[-1]['evaluation'] if at else {};w.writerow({**{k:r.get(k) for k in ['id','seed','kind','mode','infra_error']},'attempts':len(at),'first_compile':e1.get('compiled'),'first_pass':e1.get('passed'),'first_score':e1.get('score'),'final_compile':e2.get('compiled'),'final_pass':e2.get('passed'),'final_score':e2.get('score')})
 print(json.dumps(report['overall'],indent=2));print('Saved:',a.out.resolve())
if __name__=='__main__':main()
