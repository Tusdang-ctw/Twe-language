"""Native nested if/else control flow, backward-compatible compiler.
No generated Python execution or access to task specifications."""
import re,json
from twe_extended2 import compile_source as legacy,Diagnostic,expr
from extended2 import convert as normalize_legacy,expressions,vector
from normalize import normalize
import ast
def compile_source(src):
    # Explicit nested syntax is lowered into nested typed actions.
    # All canonical legacy programs keep identical IR.
    lines=src.splitlines();base=[];rules=[];current=None
    for n,raw in enumerate(lines,1):
        if not raw.strip() or raw.lstrip().startswith('#'):continue
        if not raw[0].isspace():
            if raw.startswith('on '):
                current=(n,raw.strip().removesuffix(':'),[]);rules.append(current)
            else:current=None;base.append(raw)
        elif current is not None:current[2].append((n,len(raw)-len(raw.lstrip()),raw.strip()))
        else:base.append(raw)
    if not any(any(re.match(r'(?:if|when) .+',s) and i+1<len(body) and body[i+1][1]>indent for i,(n,indent,s) in enumerate(body)) for _,_,body in rules):
        return legacy(normalize_legacy(src))
    root=normalize_legacy('\n'.join(base)+'\n')
    ir=legacy(root)
    types={k:'bool' if type(v)==bool else 'number' for k,v in ir['state'].items()}
    def error(n,m):raise Diagnostic(n,m)
    def compile_rule(n,header,body):
        header=normalize_legacy(header+'\n').strip()
        # Probe the canonical event validator without affecting output IR.
        ev=legacy(root+header+'\n  message "event"\n')['rules'][-1]['event']
        ctx={'self','other'} if ev[0]=='touch' else set()
        def condition(s,n):
            x,t=expr(expressions(s.removesuffix(':')),n,types,ctx,ir['actors'])
            if t!='bool':error(n,'Condition must be boolean')
            return x
        def action(s,n):
            if s.startswith('spawn '):
                m=re.fullmatch(r'spawn (\w+) at (.+)',s)
                if m:
                    try:
                        v=vector(ast.parse(m[2],mode='eval').body)
                        if v is not None:s='spawn '+m[1]+' at ['+', '.join(ast.unparse(x) for x in v)+']'
                    except (SyntaxError,ValueError):pass
            code=normalize(header+'\n  '+expressions(s)+'\n')[0]
            return legacy(root+code)['rules'][-1]['actions'][0]
        def parse(i,level,depth=0):
            if depth>16:error(n,'Maximum conditional nesting is 16')
            out=[]
            while i<len(body):
                ln,ind,s=body[i]
                if ind<level:break
                if ind>level:error(ln,'Unexpected indentation')
                if s in ('else','else:'):break
                m=re.fullmatch(r'(?:if|when) (.+)',s)
                if m:
                    g=condition(m[1],ln);i+=1
                    if i>=len(body):error(ln,'Missing conditional actions')
                    # Canonical flat when guards own the remainder at this level,
                    # until another same-level guard or else.
                    if body[i][1]==level:
                        yes=[]
                        while i<len(body) and body[i][1]==level and not re.match(r'(?:if|when) |else:?$',body[i][2]):
                            yes.append(action(body[i][2],body[i][0]));i+=1
                        if not yes:error(ln,'Empty guarded block')
                    elif body[i][1]>level:yes,i=parse(i,body[i][1],depth+1)
                    else:error(ln,'Empty guarded block')
                    no=[]
                    if i<len(body) and body[i][1]==level and body[i][2] in ('else','else:'):
                        i+=1
                        if i>=len(body) or body[i][1]<level:error(ln,'Empty else block')
                        if body[i][1]==level:
                            while i<len(body) and body[i][1]==level and not re.match(r'(?:if|when) |else:?$',body[i][2]):
                                no.append(action(body[i][2],body[i][0]));i+=1
                        else:no,i=parse(i,body[i][1],depth+1)
                        if not no:error(ln,'Empty else block')
                    out.append(['if',g,yes,no]);continue
                out.append(action(s,ln));i+=1
            return out,i
        if not body:return None
        actions,i=parse(0,body[0][1])
        if i!=len(body):error(body[i][0],'Unmatched else or indentation')
        return {'event':ev,'guard':None,'actions':actions,'line':n}
    for n,h,b in rules:
        r=compile_rule(n,h,b)
        if r:ir['rules'].append(r)
    if len(ir['rules'])>256:raise Diagnostic(1,'Too many rules')
    return ir
