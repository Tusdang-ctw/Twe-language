#!/usr/bin/env python3
"""Twe Next 0.1: compiler from canonical line-oriented game source to JSON IR."""
import argparse, ast, json, math, re, sys, shutil, pathlib, subprocess, functools, http.server, os
ROOT=pathlib.Path(__file__).resolve().parent
IDENT=r'[A-Za-z_][A-Za-z0-9_]*'
RESERVED={'true','false','and','or','not','self','other','dt','time','count','abs','min','max','clamp'}
class Diagnostic(Exception):
    def __init__(self,line,message): self.line=line; self.message=message; super().__init__(f'line {line}: {message}')
def fail(line,msg): raise Diagnostic(line,msg)
def number(x): return type(x) in (int,float) and math.isfinite(x) and abs(x)<=1e9
def parse_value(s,n):
    try: return json.loads(s)
    except (ValueError,RecursionError): fail(n,'Expected a JSON literal: number, true/false, quoted string or array')
def name(s,n):
    if not re.fullmatch(IDENT,s) or s in RESERVED: fail(n,f'Invalid or reserved identifier: {s}')
    return s
def expr(s,n,state,ctx,actors):
    try: tree=ast.parse(s,mode='eval').body
    except (SyntaxError,ValueError,RecursionError): fail(n,'Invalid expression')
    if sum(1 for _ in ast.walk(tree))>100: fail(n,'Expression too complex (100 AST nodes maximum)')
    def rec(t):
        if isinstance(t,ast.Constant) and number(t.value): return ['const',t.value],'number'
        if isinstance(t,ast.Name):
            if t.id in ('true','false'): return ['const',t.id=='true'],'bool'
            if t.id in ('dt','time'): return ['var',t.id],'number'
            if t.id in state: return ['var',t.id],state[t.id]
            fail(n,f'Unknown variable {t.id}')
        if isinstance(t,ast.Attribute) and isinstance(t.value,ast.Name) and t.value.id in ctx and t.attr in ('x','z'):
            return ['entity',t.value.id,t.attr],'number'
        if isinstance(t,ast.UnaryOp):
            a,typ=rec(t.operand)
            if isinstance(t.op,ast.Not) and typ=='bool': return ['not',a],'bool'
            if isinstance(t.op,ast.USub) and typ=='number': return ['neg',a],'number'
        if isinstance(t,ast.BinOp):
            a,ta=rec(t.left); b,tb=rec(t.right)
            op={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/',ast.Mod:'%'}.get(type(t.op))
            if op and ta==tb=='number': return [op,a,b],'number'
        if isinstance(t,ast.Compare) and len(t.ops)==1:
            a,ta=rec(t.left); b,tb=rec(t.comparators[0]); op={ast.Eq:'==',ast.NotEq:'!=',ast.Lt:'<',ast.LtE:'<=',ast.Gt:'>',ast.GtE:'>='}.get(type(t.ops[0]))
            if op and ta==tb and (ta=='number' or op in ('==','!=')): return [op,a,b],'bool'
        if isinstance(t,ast.BoolOp):
            args=[rec(a) for a in t.values]
            if all(typ=='bool' for _,typ in args): return ['and' if isinstance(t.op,ast.And) else 'or',*[a for a,_ in args]],'bool'
        if isinstance(t,ast.Call) and isinstance(t.func,ast.Name) and not t.keywords:
            f=t.func.id
            if f=='count' and len(t.args)==1 and isinstance(t.args[0],ast.Constant) and isinstance(t.args[0].value,str) and t.args[0].value in actors: return ['count',t.args[0].value],'number'
            arity={'abs':1,'min':2,'max':2,'clamp':3}.get(f)
            if arity==len(t.args):
                args=[rec(a) for a in t.args]
                if all(typ=='number' for _,typ in args): return [f,*[a for a,_ in args]],'number'
        fail(n,'Unsupported or ill-typed expression; see LANGUAGE.md')
    return rec(tree)
DEFAULT={'at':[0,0],'size':[1,1,1],'shape':'box','color':'#ffffff','move':'none','speed':4,'solid':False,'grid':[1,1,1]}
KEYS={'Space','Enter','ArrowUp','ArrowDown','ArrowLeft','ArrowRight'}|{'Key'+c for c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'}|{'Digit'+str(i) for i in range(10)}
def compile_source(source):
    if len(source)>200000: fail(1,'Source exceeds 200 KB limit')
    game=None; world=None; area=None; ground='#25364b'; state={}; types={}; actors={}; rules=[]; hud=[]; block=None; seen=set()
    for n,raw in enumerate(source.splitlines(),1):
        if not raw.strip() or raw.lstrip().startswith('#'): continue
        if '\t' in raw: fail(n,'Use two spaces, not tabs')
        s=raw.strip(); indent=len(raw)-len(raw.lstrip(' '))
        if indent not in (0,2): fail(n,'Use exactly two spaces inside blocks')
        if indent==2:
            if block is None: fail(n,'Indented line outside actor or on block')
            kind,obj=block
            if kind=='actor':
                m=re.fullmatch(r'(\w+): (.+)',s)
                if not m or m[1] not in DEFAULT: fail(n,'Unknown actor field; valid: '+', '.join(DEFAULT))
                if m[1] in obj['fields']: fail(n,'Duplicate actor field '+m[1])
                obj['fields'][m[1]]=parse_value(m[2],n); continue
            if s.startswith('when '):
                if obj['body'] or obj['guard'] is not None: fail(n,'when must be the first rule line and occur once')
                obj['guard']=(n,s[5:]); continue
            if s in ('else','else:'):
                if obj['guard'] is None or obj['otherwise'] is not None or not obj['body']: fail(n,'else requires a guarded rule with actions')
                obj['otherwise']=[];continue
            (obj['body'] if obj['otherwise'] is None else obj['otherwise']).append((n,s)); continue
        block=None
        if s.startswith('game '):
            if game is not None: fail(n,'Duplicate game declaration')
            game=parse_value(s[5:],n)
            if not isinstance(game,str) or not game or len(game)>120: fail(n,'game needs a title of 1–120 characters')
        elif s.startswith('world '):
            if world is not None: fail(n,'Duplicate world declaration')
            m=re.fullmatch(r'world (2d|3d) (.+)',s)
            if not m: fail(n,'Use world 2d [width, depth] or world 3d [width, depth]')
            world=m[1]; area=parse_value(m[2],n)
            if not isinstance(area,list) or len(area)!=2 or not all(number(v) and 2<=v<=10000 for v in area): fail(n,'World dimensions must be numbers in 2..10000')
        elif s.startswith('ground '):
            if 'ground' in seen: fail(n,'Duplicate ground declaration')
            seen.add('ground'); ground=parse_value(s[7:],n)
            if not isinstance(ground,str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',ground): fail(n,'Ground needs a #rrggbb color')
        elif s.startswith('var '):
            m=re.fullmatch(r'var ('+IDENT+r') = (.+)',s)
            if not m: fail(n,'Use var name = literal')
            k=name(m[1],n); v=parse_value(m[2],n)
            if k in state: fail(n,'Duplicate state '+k)
            if not (number(v) or type(v) is bool): fail(n,'State must be a finite number or boolean')
            state[k]=v; types[k]='bool' if type(v) is bool else 'number'
        elif s.startswith('actor '):
            k=name(s[6:],n)
            if k in actors: fail(n,'Duplicate actor '+k)
            actors[k]={'line':n,'fields':{}}; block=('actor',actors[k])
        elif s.startswith('hud '):
            v=parse_value(s[4:],n)
            if not isinstance(v,str) or len(v)>200: fail(n,'HUD expects a quoted string (max 200 chars)')
            hud.append((n,v))
        elif s.startswith('on '):
            rule={'line':n,'event':s[3:].split(),'guard':None,'body':[],'otherwise':None}; rules.append(rule); block=('rule',rule)
        else: fail(n,'Expected game, world, ground, var, actor, hud or on')
    if game is None or world is None: fail(1,'Both game and world declarations are required')
    if len(actors)>256 or len(rules)>256 or len(state)>256 or len(hud)>12: fail(1,'Too many declarations')
    clean={}; total=0; players=0
    for k,a in actors.items():
        n=a['line']; v={**DEFAULT,**a['fields']}
        for key,l in [('at',2),('size',3),('grid',3)]:
            if not isinstance(v[key],list) or len(v[key])!=l or not all(number(x) for x in v[key]): fail(n,f'{key} expects {l} numbers')
        if any(x<=0 or x>10000 for x in v['size']): fail(n,'size values must be in (0, 10000]')
        if any(type(x)!=int or not 0<=x<=1000 for x in v['grid'][:2]) or not 0<v['grid'][2]<=10000: fail(n,'grid is [integer columns, integer rows, positive spacing]; zero is spawn-only')
        if v['shape'] not in ('box','ball') or v['move'] not in ('none','player','chase'): fail(n,'shape: box/ball; move: none/player/chase (quoted strings)')
        if not isinstance(v['color'],str) or not re.fullmatch(r'#[0-9a-fA-F]{6}',v['color']): fail(n,'color must be #rrggbb')
        if type(v['solid']) is not bool or not number(v['speed']) or not 0<=v['speed']<=1000: fail(n,'solid is boolean and speed is 0..1000')
        count=v['grid'][0]*v['grid'][1]; total+=count
        if v['move']=='player':
            if count!=1: fail(n,'Player actor must have exactly one initial instance')
            players+=1
        clean[k]=v
    if total>50000 or players>1: fail(1,'At most 50,000 initial actors and one player')
    for n,h in hud:
        for match in re.findall(r'\{([^{}]+)\}',h):
            if match not in state and match!='time': fail(n,'Unknown HUD variable '+match)
    compiled=[]
    for r in rules:
        n=r['line']; e=r['event']; ctx=set(); ev=None
        if e in (['start'],['tick']): ev=e
        elif len(e)==2 and e[0]=='press' and e[1] in KEYS: ev=e
        elif len(e)==2 and e[0]=='every':
            try: period=float(e[1])
            except ValueError: fail(n,'every expects seconds')
            if not number(period) or period<1/60: fail(n,'every period must be at least 1/60 second')
            ev=['every',period]
        elif len(e)==3 and e[0]=='touch' and e[1] in clean and e[2] in clean:
            ev=e; ctx={'self','other'}
        if ev is None: fail(n,'Unknown event; use start, tick, press KeyE, every 1, or touch actor actor')
        if r['otherwise']==[]: fail(n,'else requires actions')
        if not r['body'] and r['guard'] is None: continue
        if not r['body']: fail(n,'Guarded rule needs actions')
        guard=None
        if r['guard']:
            guard,typ=expr(r['guard'][1],r['guard'][0],types,ctx,clean)
            if typ!='bool': fail(r['guard'][0],'when must be boolean')
        actions=[];otherwise=[]
        for ln,s,is_else in [(ln,s,False) for ln,s in r['body']]+[(ln,s,True) for ln,s in (r['otherwise'] or [])]:
            target=otherwise if is_else else actions
            m=re.fullmatch(r'set ('+IDENT+r') = (.+)',s)
            if m:
                if m[1] not in types: fail(ln,'Unknown mutable variable '+m[1])
                x,t=expr(m[2],ln,types,ctx,clean)
                if t!=types[m[1]]: fail(ln,'set type does not match variable')
                target.append(['set',m[1],x]); continue
            m=re.fullmatch(r'remove (self|other)',s)
            if m and m[1] in ctx: target.append(['remove',m[1]]); continue
            m=re.fullmatch(r'spawn ('+IDENT+r') at (.+)',s)
            if m:
                if m[1] not in clean or clean[m[1]]['move']=='player': fail(ln,'spawn needs a declared non-player actor')
                try: tup=ast.parse(m[2],mode='eval').body
                except SyntaxError: fail(ln,'spawn expects [x, z]')
                if not isinstance(tup,ast.List) or len(tup.elts)!=2: fail(ln,'spawn expects [x, z]')
                coords=[expr(ast.unparse(t),ln,types,ctx,clean) for t in tup.elts]
                if any(t!='number' for _,t in coords): fail(ln,'spawn coordinates must be numbers')
                target.append(['spawn',m[1],*[x for x,_ in coords]]); continue
            if s in ('win','lose'): target.append([s]); continue
            m=re.fullmatch(r'hud (.+)',s)
            if m:
                template=parse_value(m[1],ln)
                if not isinstance(template,str) or len(template)>200: fail(ln,'HUD expects text up to 200 chars')
                for v in re.findall(r'\{([^{}]+)\}',template):
                    if v not in state and v!='time':fail(ln,'Unknown HUD variable '+v)
                target.append(['hud',template]);continue
            m=re.fullmatch(r'message (.+)',s)
            if m:
                text=parse_value(m[1],ln)
                if not isinstance(text,str) or len(text)>200: fail(ln,'message expects quoted text, max 200 chars')
                target.append(['message',text]); continue
            fail(ln,'Unknown action; use set, remove, spawn, message, win or lose')
        if len(actions)+len(otherwise)>64: fail(n,'Rule has more than 64 actions')
        compiled.append({'event':ev,'guard':guard,'actions':actions,'line':n,**({'otherwise':otherwise} if otherwise else {})})
    return {'version':1,'title':game,'mode':world,'area':area,'ground':ground,'state':state,'actors':clean,'hud':[h for _,h in hud],'rules':compiled}
def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('verify','build','play','ir'):
        s=sub.add_parser(cmd); s.add_argument('source',type=pathlib.Path)
        if cmd in ('build','play'): s.add_argument('--out',type=pathlib.Path,default=pathlib.Path('build'));
        if cmd=='play': s.add_argument('--port',type=int,default=8765)
        if cmd=='verify': s.add_argument('--json',action='store_true')
    sub.add_parser('test'); a=p.parse_args()
    if a.cmd=='test': return subprocess.call([sys.executable,'-m','unittest','discover','-s',str(ROOT/'tests'),'-v'],cwd=ROOT) or subprocess.call(['node',str(ROOT/'tests'/'runtime.test.mjs')],cwd=ROOT,env={**os.environ,'TWE_PYTHON':sys.executable})
    try: ir=compile_source(a.source.read_text(encoding='utf-8-sig'))
    except (Diagnostic,OSError,UnicodeError) as e:
        d={'ok':False,'diagnostics':[{'line':getattr(e,'line',0),'message':str(e)}]}
        print(json.dumps(d) if getattr(a,'json',False) else str(e)); return 1
    if a.cmd=='verify': print(json.dumps({'ok':True,'diagnostics':[]}) if a.json else 'OK: syntax and static semantics verified'); return 0
    if a.cmd=='ir': print(json.dumps(ir,separators=(',',':'))); return 0
    a.out.mkdir(parents=True,exist_ok=True)
    # Standalone build: embed trusted runtime and escaped data; no generated JS evaluation.
    js='\n'.join((ROOT/'runtime'/({'engine.mjs':'engine_extended2.mjs','app.mjs':'app_extended2.mjs'}.get(f,f))).read_text(encoding='utf-8') for f in ('engine.mjs','render.mjs','app.mjs'))
    js=re.sub(r'^import [^;]+;', '', js, flags=re.M).replace('export class ','class ').replace('export const ','const ')
    payload=json.dumps(ir,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    js=js.replace("await (await fetch('./game.json')).json()",payload)
    html=(ROOT/'runtime'/'index.html').read_text(encoding='utf-8').replace('<script type="module" src="app.mjs"></script>','<script type="module">'+js+'</script>')
    (a.out/'index.html').write_text(html,encoding='utf-8')
    (a.out/'game.json').write_text(json.dumps(ir,separators=(',',':')),encoding='utf-8')
    print(f'Built {a.out.resolve()}',flush=True)
    if a.cmd=='play':
        server=http.server.ThreadingHTTPServer(('127.0.0.1',a.port),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(a.out.resolve())))
        print(f'Open http://127.0.0.1:{a.port}/ — Ctrl+C to stop',flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
        finally: server.server_close()
    return 0
if __name__=='__main__': sys.exit(main())
