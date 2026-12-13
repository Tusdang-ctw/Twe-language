"""Optional inferred state for event writes, with explicit default initialization.
No user prompt access; only generated source is inspected."""
import ast,re,json
from twe_extended2 import Diagnostic
from macro import compile_source as macro_compile
def infer(source):
    declared=set(re.findall(r'(?m)^\s*var ([A-Za-z_]\w*)\s*=',source))
    types={};event=False;writes={}
    for n,raw in enumerate(source.splitlines(),1):
        s=raw.strip()
        if not s or s.startswith('#'):continue
        if not raw[0].isspace():event=s.startswith('on ') or s.startswith('every ')
        if not event or not raw[0].isspace():continue
        m=re.fullmatch(r'(?:set )?([A-Za-z_]\w*)\s*=\s*(.+)',s)
        if not m or m[1] in declared:continue
        k,v=m.groups();writes.setdefault(k,[]).append(n)
        v=v.strip()
        if v in ('true','false','True','False'):typ='bool'
        else:
            try:x=ast.literal_eval(v)
            except (ValueError,SyntaxError,TypeError):continue
            if type(x) not in (int,float):continue
            typ='number'
        types.setdefault(k,set()).add(typ)
    # Only literal assignments infer a type; ambiguous or unknown state still rejected.
    additions=[]
    for k,t in types.items():
        if len(t)!=1:raise Diagnostic(writes[k][0],'Conflicting implicit state types for '+k)
        additions.append('var '+k+' = '+('false' if 'bool' in t else '0'))
    return '\n'.join(additions)+'\n'+source if additions else source,additions
def compile_source(src):
    return macro_compile(infer(src)[0])
