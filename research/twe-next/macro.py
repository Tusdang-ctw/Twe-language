"""Compact component syntax lowers to typed game IR; no access to task prompts or answers."""
import re,json,ast
from nested import compile_source as compile_nested
from twe_extended2 import Diagnostic
from extended2 import expressions
def convert(src):
 if len(src)>200000:raise Diagnostic(1,'Source too large')
 lines=src.splitlines();out=[];block=None;actor=None;i=0
 while i<len(lines):
  raw=lines[i];i+=1;n=i;s=raw.strip()
  if not s or s.startswith('#'):continue
  ind=len(raw)-len(raw.lstrip())
  if not ind:
   block=None
   m=re.fullmatch(r'(actor|player|wall|chaser|template) ([A-Za-z_]\w*):?',s)
   if m:
    role,name=m.groups();out.append('actor '+name);fields=[];block='actor';actor=name
    if role in ('player','chaser'):fields.append(('move',json.dumps('player' if role=='player' else 'chase')))
    if role=='wall':fields.append(('solid','true'))
    if role=='template':fields.append(('grid','[0,0,1]'))
    while i<len(lines) and (not lines[i].strip() or lines[i][0].isspace()):
     t=lines[i].strip();i+=1
     if not t or t.startswith('#'):continue
     k,sep,v=t.partition(':')
     if not sep:
      m2=re.fullmatch(r'(at|size|speed|move|shape|color|solid|grid|count|spacing|initial) (.+)',t)
      if not m2:fields.append((None,t));continue
      k,v=m2.groups()
     fields.append((k.strip(),v.strip()))
    d={k:v for k,v in fields if k is not None}
    if 'count' in d or 'spacing' in d or 'initial' in d:
     if 'grid' in d and role!='template':raise Diagnostic(n,'Use grid or count/initial')
     if 'initial' in d and 'count' in d:raise Diagnostic(n,'Use count or initial')
     count=d.pop('count',d.pop('initial','1'))
     try:
      c=json.loads(count);space=json.loads(d.pop('spacing','1'))
     except ValueError:raise Diagnostic(n,'Count and spacing must be literals')
     if type(c)==bool:c=int(c)
     d['grid']=json.dumps([c,1,space])
    # Alias to a simple list of positions; regular arrays become grid, arbitrary arrays reject.
    if 'at' in d:
     try:
      v=json.loads(d['at'])
      if isinstance(v,list) and v and all(isinstance(x,list) and len(x)==2 for x in v):
       if len(v)==1:d['at']=json.dumps(v[0])
       else:
        delta=v[1][0]-v[0][0]
        if delta<=0 or any(x[1]!=v[0][1] or abs(x[0]-v[0][0]-j*delta)>1e-8 for j,x in enumerate(v)):raise Diagnostic(n,'Positions must be an equally spaced horizontal row')
        if 'grid' in d:raise Diagnostic(n,'Use positions or grid, not both')
        d['at']=json.dumps(v[0]);d['grid']=json.dumps([len(v),1,delta])
     except (ValueError,TypeError):pass
    seen=set()
    for k,v in fields:
     if k is None:out.append('  '+v);continue
     if k in ('count','spacing','initial'):continue
     if k in seen:
      if v!=d[k]:raise Diagnostic(n,'Conflicting actor field '+k)
      continue
     seen.add(k);out.append('  '+k+': '+d[k])
    if 'grid' in d and 'grid' not in seen:out.append('  grid: '+d['grid'])
    continue
   m=re.fullmatch(r'(win|lose) (?:if|when) (.+)',s)
   if m:out.extend(['on tick','  when '+expressions(m[2]),'  '+m[1]]);continue
   if s.startswith('every '):s='on '+s
   m=re.fullmatch(r'on (.+?): (.+)',s)
   if m:
    out.append('on '+m[1]);out.extend('  '+a.strip() for a in m[2].split(';') if a.strip());continue
   out.append(s);continue
  # Explicit arithmetic, clamps and toggle primitives.
  m=re.fullmatch(r'(add|subtract) ([A-Za-z_]\w*) (.+?)(?: (?:max|cap) (.+))?(?: (?:min|floor) (.+))?',s)
  if m:
   op,k,v,hi,lo=m.groups();v=k+(' + ' if op=='add' else ' - ')+'('+v+')'
   if hi:v='min('+v+', '+hi+')'
   if lo:v='max('+v+', '+lo+')'
   s='set '+k+' = '+v
  m=re.fullmatch(r'toggle ([A-Za-z_]\w*)',s)
  if m:s='set '+m[1]+' = not '+m[1]
  out.append(' '*ind+s)
 return '\n'.join(out)+'\n'
def compile_source(src):return compile_nested(convert(src))
