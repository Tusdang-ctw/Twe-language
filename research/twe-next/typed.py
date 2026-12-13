"""Typed declarative frontend. Data only, no user program execution."""
import json,re,math
from twe import compile_source,Diagnostic
S={'type':'string'}
N={'type':'number'}
B={'type':'boolean'}
def en(*v):return {'type':'string','enum':list(v)}
def obj(props,req=None):return {'type':'object','properties':props,'required':list(props) if req is None else req,'additionalProperties':False}
def arr(i,lo=0,hi=40):return {'type':'array','items':i,'minItems':lo,'maxItems':hi}
def vec(n):return arr(N,n,n)
SCENE_SCHEMA=obj({'title':S,'dimension':en('2d','3d'),'size':vec(2),'state':arr(obj({'name':S,'initial':{'anyOf':[N,B]}})),'actors':arr(obj({'name':S,'position':vec(2),'role':en('player','object','wall','chaser'),'shape':en('box','ball'),'size':vec(3),'speed':N,'solid':B,'count':{'type':'integer','minimum':0,'maximum':1000},'spacing':N,'grid':vec(3)},['name','position','role'])),'hud':arr(S,0,12)})
def fail(msg):raise Diagnostic(1,msg)
def ident(x):
    if not isinstance(x,str) or not re.fullmatch(r'[A-Za-z_]\w*',x,re.ASCII):fail('Invalid identifier: '+str(x))
    return x
def q(v):return json.dumps(v,ensure_ascii=True)
def scene_source(d):
    if not isinstance(d,dict) or set(d)!=set(SCENE_SCHEMA['required']):fail('Scene keys do not match schema')
    lines=['game '+q(d['title']),'world '+d['dimension']+' '+q(d['size'])]
    for v in d['state']:lines.append('var '+ident(v['name'])+' = '+q(v['initial']))
    for a in d['actors']:
        role=a['role']
        if role not in ('player','object','wall','chaser'):fail('Unknown actor role')
        f={'at':a['position']}
        if role in ('player','chaser'):f['move']='player' if role=='player' else 'chase'
        if role=='wall':f['solid']=True
        for k in ('shape','size','speed','solid','grid'):
            if k in a:f[k]=a[k]
        if 'count' in a:
            if 'grid' in a:fail('Use count or grid, not both')
            f['grid']=[a['count'],1,a.get('spacing',1)]
        lines.append('actor '+ident(a['name']))
        for k,v in f.items():lines.append('  '+k+': '+q(v))
    for h in d['hud']:
        ident(h);lines.append('hud '+q(h+': {'+h+'}'))
    code='\n'.join(lines)+'\n';compile_source(code);return code
def rule_schema(scene):
    states={v['name']:v['initial'] for v in scene['state']}
    names=list(states);actors=[a['name'] for a in scene['actors']]
    numbers=[k for k,v in states.items() if type(v) in (float,int)]
    bools=[k for k,v in states.items() if type(v)==bool]
    events=[obj({'type':en('start','tick')}),obj({'type':en('key'),'key':en('Space','Enter','E','Q','F','W','A','S','D','ArrowUp','ArrowDown','ArrowLeft','ArrowRight')}),obj({'type':en('every'),'seconds':N})]
    if actors:events.append(obj({'type':en('touch'),'first':en(*actors),'second':en(*actors)}))
    actions=[obj({'op':en('win','lose')})]
    if names:actions.append(obj({'op':en('set'),'var':en(*names),'value':{'anyOf':[N,B,S]}}))
    if numbers:actions.append(obj({'op':en('add','subtract'),'var':en(*numbers),'value':N,'min':N,'max':N},['op','var','value']))
    if bools:actions.append(obj({'op':en('toggle'),'var':en(*bools)}))
    if actors:
        actions.append(obj({'op':en('remove'),'target':en('self','other',*actors)}))
        actions.append(obj({'op':en('spawn'),'actor':en(*actors),'at':vec(2)}))
    cond=obj({'var':en(*names,'time'),'op':en('==','!=','>=','<=','>','<'),'value':{'anyOf':[N,B]}})
    return obj({'rules':arr(obj({'event':{'anyOf':events},'when':cond,'actions':arr({'anyOf':actions},1,12)},['event','actions']),0,30)})
def rule_source(d,scene):
    if not isinstance(d,dict) or set(d)!= {'rules'}:fail('Expected rules object')
    lines=[]
    for r in d['rules']:
        e=r['event'];typ=e['type']
        if typ in ('start','tick'):ev=typ
        elif typ=='key':
            k=e['key'];ev='press '+('Key'+k if len(k)==1 else k)
        elif typ=='every':ev='every '+str(e['seconds'])
        elif typ=='touch':ev='touch '+ident(e['first'])+' '+ident(e['second'])
        else:fail('Unknown event')
        lines.append('on '+ev)
        if 'when' in r:
            c=r['when']
            if c['op'] not in ('==','!=','>=','<=','>','<'):fail('Invalid comparison')
            lines.append('  when '+ident(c['var'])+' '+c['op']+' '+q(c['value']))
        for a in r['actions']:
            op=a['op']
            if op in ('win','lose'):s=op
            elif op=='set':
                value=a['value']
                # Expressions are validated by canonical compiler, not executed.
                s='set '+ident(a['var'])+' = '+(value if isinstance(value,str) else q(value))
            elif op in ('add','subtract'):
                var=ident(a['var']);v=var+(' + ' if op=='add' else ' - ')+q(a['value'])
                if 'min' in a:v='max('+v+', '+q(a['min'])+')'
                if 'max' in a:v='min('+v+', '+q(a['max'])+')'
                s='set '+var+' = '+v
            elif op=='toggle':
                var=ident(a['var']);s='set '+var+' = not '+var
            elif op=='spawn':s='spawn '+ident(a['actor'])+' at '+q(a['at'])
            elif op=='remove':
                target=a['target']
                if typ=='touch' and e['first']!=e['second']:
                    if target==e['first']:target='self'
                    elif target==e['second']:target='other'
                s='remove '+ident(target)
            else:fail('Unknown action')
            if '\r' in s or '\n' in s:fail('Action must be single-line')
            lines.append('  '+s)
    return '\n'.join(lines)+'\n'
