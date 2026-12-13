"""Offline audit. Does not provide hidden assertions to any model."""
import json,copy,re,sys,pathlib,statistics
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'bench'))
import planar_benchmark as b
from planar_v14 import compile_source
from twe_extended2 import Diagnostic
from normalize import normalize
def extract_any(raw):
    m=re.fullmatch(r'\s*'+'\x60'*3+r'(?:[A-Za-z0-9_.+-]+)?[ \t]*\r?\n(.*?)\x60\x60\x60\s*',raw,re.S)
    return (m[1] if m else raw).strip()+'\n'
def walk(actions):
    for action in actions:
        yield action
        if action[0]=='if':
            yield from walk(action[2]);yield from walk(action[3])
def strict(task,code):
    t=copy.deepcopy(task)
    if t['id']!='12_movement':return b.evaluate(code,t)
    def c(path,v):return {'path':path,'op':'eq','value':v}
    t['contract'] += [c('ir.actors.hero.at',[0,0]),c('ir.actors.hero.size',[1,1,1]),c('ir.actors.marker.move','none'),c('ir.actors.marker.solid',False),c('ir.actors.marker.grid',[1,1,1])]
    t['scenarios'].append({'name':'marker persists after contact','steps':[{'ticks':45,'keys':['KeyD'],'checks':[]},{'ticks':30,'keys':['KeyS'],'checks':[c('counts.marker',1),c('status','playing')]},{'ticks':360,'keys':[],'checks':[c('counts.marker',1),c('status','playing')]}]})
    e=b.evaluate(code,t)
    if not e['compiled'] or e.get('evaluator_error'):return e
    ir=compile_source(code);no_timer=all(r['event'][0]!='every' for r in ir['rules']);no_end=all(a[0] not in ('win','lose') for r in ir['rules'] for a in walk(r['actions']+r.get('otherwise',[])))
    e['contract'] += [{'path':'no timed rules','pass':no_timer},{'path':'no win or lose actions','pass':no_end}]
    cp=sum(x['pass'] for x in e['contract'])/len(e['contract']);sp=sum(x['pass'] for x in e['scenarios'])/len(e['scenarios'])
    e.update(score=round(20+20*cp+60*sp,2),passed=cp==1 and sp==1);return e
