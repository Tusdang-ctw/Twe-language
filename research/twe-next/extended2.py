"""Compatibility frontend for common declarative syntax. No task or test access."""
import ast,re,json,itertools
from normalize import normalize
from twe_extended2 import Diagnostic,compile_source
def vector(node):
    if isinstance(node,(ast.List,ast.Tuple)) and len(node.elts)==2:return node.elts
    if isinstance(node,ast.BinOp):
        l=vector(node.left);r=vector(node.right)
        if l is not None and r is not None and isinstance(node.op,(ast.Add,ast.Sub)):
            return [ast.BinOp(a,node.op,b) for a,b in zip(l,r)]
        if isinstance(node.op,(ast.Mult,ast.Div)) and l is not None and r is None:
            return [ast.BinOp(a,node.op,node.right) for a in l]
        if isinstance(node.op,ast.Mult) and l is None and r is not None:
            return [ast.BinOp(node.left,node.op,b) for b in r]
    return None
def expressions(s):
    # Operate only outside quoted strings.
    parts=re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')',s)
    for i in range(0,len(parts),2):
        x=parts[i];x=re.sub(r'(?<![=!])!(?!=)', 'not ',x);x=x.replace('&&',' and ').replace('||',' or ')
        x=re.sub(r'\bTrue\b','true',x);x=re.sub(r'\bFalse\b','false',x)
        parts[i]=x
    return ''.join(parts)
def merge_groups(code):
    # Contiguous identical actor declarations may denote multiple instances.
    lines=code.splitlines();out=[];i=0
    while i<len(lines):
        m=re.fullmatch(r'actor ([A-Za-z_]\w*)',lines[i])
        if not m:out.append(lines[i]);i+=1;continue
        name=m[1];blocks=[];j=i
        while j<len(lines) and lines[j]=='actor '+name:
            start=j;j+=1
            while j<len(lines) and lines[j].startswith('  '):j+=1
            blocks.append(lines[start:j])
        if len(blocks)<2:out.extend(blocks[0]);i=j;continue
        try:
            specs=[]
            for b in blocks:
                d={}
                for l in b[1:]:
                    k,v=l.strip().split(':',1)
                    if k in d:raise ValueError()
                    d[k]=json.loads(v)
                specs.append(d)
            positions=[d.pop('at',[0,0]) for d in specs]
            if any(d.pop('grid',[1,1,1])!=[1,1,1] for d in specs):raise ValueError()
            if any(d!=specs[0] for d in specs):raise ValueError()
            if len(positions)<2 or any(len(x)!=2 for x in positions):raise ValueError()
            step=positions[1][0]-positions[0][0]
            if step<=0 or any(abs(x[0]-(positions[0][0]+k*step))>1e-8 or x[1]!=positions[0][1] for k,x in enumerate(positions)):raise ValueError()
            out.append('actor '+name)
            fields={'at':positions[0],**specs[0],'grid':[len(positions),1,step]}
            out.extend('  '+k+': '+json.dumps(v) for k,v in fields.items())
        except (ValueError,TypeError,KeyError,IndexError):
            out.extend(itertools.chain.from_iterable(blocks))
        i=j
    return '\n'.join(out)+'\n'
def convert(source):
    if len(source)>200000:raise Diagnostic(1,'Source exceeds limit')
    # Canonical block syntax plus documented aliases. Keep unknown syntax as errors.
    pre=[];actor=None;deferred=[];scoped=False
    player_names=[];current=None
    for raw in source.splitlines():
        l=raw.strip()
        if raw and not raw[0].isspace():
            m=re.fullmatch(r'actor ([A-Za-z_]\w*):?',l);current=m[1] if m else None
        if current and re.fullmatch(r'move:\s*[\"\']?player[\"\']?',l):player_names.append(current)
    def flush():
        if deferred:pre.extend(deferred);deferred.clear()
    for raw in source.splitlines():
        s=raw.strip()
        if not s:continue
        ind=bool(raw[:1].isspace())
        if not ind:
            flush();scoped=False
            m=re.fullmatch(r'actor ([A-Za-z_]\w*):?',s);actor=m[1] if m else None
        if actor and ind:
            m=re.fullmatch(r'on touch ([A-Za-z_]\w*)',s)
            if m:
                scoped=True;deferred.append('on touch '+m[1]+' '+actor);continue
            if s in ('on enter','on enter:') and len(player_names)==1:
                scoped=True;deferred.append('on touch '+player_names[0]+' '+actor);continue
            if scoped:
                deferred.append('  '+s);continue
        if s.startswith('on '):
            s=re.sub(r'^on (?:press|key) ["\']?([A-Za-z0-9]+)["\']?$',r'on press \1',s)
            s=re.sub(r'^on press ([A-Za-z])$',lambda m:'on press Key'+m[1].upper(),s)
            if s=='on press space':s='on press Space'
            s=re.sub(r'^on press ([0-9])$',r'on press Digit\1',s)
        if not ind and s.startswith('hud ') and not s[4:].startswith('"'):
            keys=s[4:].split()
            if keys and all(re.fullmatch(r'[A-Za-z_]\w*',k) for k in keys):
                pre.extend('hud '+json.dumps(k+': {'+k+'}') for k in keys);continue
        if s.startswith(('when ','if ','set ','var ')) or re.fullmatch(r'\w+\s*[+\-*/]?=\s*.+',s):s=expressions(s)
        if s.startswith('spawn '):
            m=re.fullmatch(r'spawn ([A-Za-z_]\w*) at (.+)',s)
            if m:
                try:
                    t=vector(ast.parse(m[2],mode='eval').body)
                    if t is not None:s='spawn '+m[1]+' at ['+', '.join(ast.unparse(v) for v in t)+']'
                except (SyntaxError,ValueError):pass
        pre.append(('  ' if ind else '')+s)
    flush()
    code,_=normalize('\n'.join(pre)+'\n')
    # Full conditional branch support is implemented in extended engine.
    return merge_groups(code)
