"""Structured authoring transport. JSON schema constrains syntax; strict compiler validates semantics."""
import json,re
def obj(props,req):
    return {'type':'object','properties':props,'required':req,'additionalProperties':False}
def arr(item,maxn=32,minn=0):
    return {'type':'array','items':item,'minItems':minn,'maxItems':maxn}
S={'type':'string'}
N={'type':'number'}
B={'type':'boolean'}
def enum(*x):return {'type':'string','enum':list(x)}
def vec(n):return arr(N,n,n)
actor=obj({'name':S,'at':vec(2),'size':vec(3),'move':enum('none','player','chase'),'speed':N,'shape':enum('box','ball'),'color':S,'solid':B,'grid':vec(3)},['name','at'])
rule=obj({'event':S,'when':S,'do':arr(S,12,1)},['event','do'])
SCHEMA=obj({'game':S,'mode':enum('2d','3d'),'world':vec(2),'vars':arr(obj({'name':S,'value':{'anyOf':[N,B]}},['name','value'])),'actors':arr(actor),'hud':arr(S,12),'rules':arr(rule)},['game','mode','world','vars','actors','hud','rules'])
PROMPT="""Return one JSON game object matching the schema, no prose. This is Twe Next structured source, not JavaScript. Only implement requested mechanics; preserve exact names and values.
game=title; mode=2d or 3d; world=[width,depth]. vars=[{name,value}] with number or boolean. actors=[{name,at:[x,z], optional size:[w,h,d],move,speed,shape,color,solid,grid:[columns,rows,spacing]}]. Declare each actor once. Default size [1,1,1], speed 4, move none, shape box, solid false. Grid creates copies along positive x then z; default one, [0,0,1] means no initial copies. Only one player. WASD/arrows and collisions automatic. No unnecessary fields. hud is array of strings containing {variable}. rules is array of {event, optional when, do:[action strings]}. Empty arrays when not needed.
Valid event strings: "start", "tick", "every 2", "press Space", "press KeyE", "press KeyQ", "press KeyF", "press Enter", "touch first second". Every uses seconds; tick is 60Hz; press and touch trigger once per entry. Optional when is a boolean expression; only one per rule. Separate rules for distinct conditions. Valid actions: "set x = x + 1", "remove self", "remove other", "spawn item at [2,0]", "win", "lose", "message \\"Text\\"". remove only for touch; self=first, other=second. Spawn a declared nonplayer type. Expressions numeric or boolean, variables, time, dt, + - * / %, comparisons, and/or/not, min(a,b), max(a,b), clamp(x,lo,hi), count("actor").
Examples of individual entries: {"name":"platform","at":[0,3],"size":[2,1,4],"solid":true}; {"name":"trees","at":[-3,2],"grid":[3,2,2]}; {"event":"press KeyQ","when":"active","do":["set amount = min(amount + 2, 9)"]}; {"event":"every 0.5","do":["set elapsed = elapsed + 0.5"]}; {"event":"touch avatar token","do":["set total = total + 2","remove other"]}; {"event":"tick","when":"total >= 8","do":["win"]}.
Do not add rules unless requested. Check requirements before answering."""
def convert(raw):
    x=json.loads(raw)
    if not isinstance(x,dict) or set(x)!=set(SCHEMA['required']):raise ValueError('Expected the seven declared top-level properties')
    def q(v):return json.dumps(v,ensure_ascii=True)
    def ident(v):
        if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',v):raise ValueError('Invalid identifier')
        return v
    def single(v):
        if not isinstance(v,str) or '\n' in v or '\r' in v:raise ValueError('Expected single-line text')
        return v
    if x['mode'] not in ('2d','3d'):raise ValueError('Invalid mode')
    lines=['game '+q(x['game']),'world '+x['mode']+' '+q(x['world'])]
    for v in x['vars']:
        if set(v)!= {'name','value'}:raise ValueError('Invalid variable fields')
        lines.append('var '+ident(v['name'])+' = '+q(v['value']))
    for a in x['actors']:
        if not {'name','at'}<=set(a)<=set(actor['properties']):raise ValueError('Invalid actor fields')
        lines.append('actor '+ident(a['name']))
        for k,v in a.items():
            if k!='name':lines.append('  '+k+': '+q(v))
    for h in x['hud']:lines.append('hud '+q(h))
    for r in x['rules']:
        if not {'event','do'}<=set(r)<=set(rule['properties']):raise ValueError('Invalid rule fields')
        lines.append('on '+single(r['event']))
        if r.get('when'):lines.append('  when '+single(r['when']))
        for a in r['do']:lines.append('  '+single(a))
    return '\n'.join(lines)+'\n'
