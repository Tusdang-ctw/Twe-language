"""Flat declarative game source. No indentation, execution, or task-specific logic."""
import re,json
from twe import compile_source,Diagnostic
from normalize import normalize
def convert(source):
    if len(source)>200000:raise Diagnostic(1,'Source exceeds limit')
    # Accept canonical block syntax as a backwards-compatible alternative.
    if re.search(r'(?m)^\s*(?:actor \w+|on (?:tick|start|every [\d.]+|press \w+|touch \w+ \w+))\s*\n[ \t]+\S',source):
        return normalize(source)[0]
    out=[]
    def fail(n,m):raise Diagnostic(n,m)
    def act(s):
        s=s.strip()
        s=re.sub(r'^([A-Za-z_]\w*)\s*([+\-*/])=\s*(.+)$',r'set \1 = \1 \2 (\3)',s)
        if re.fullmatch(r'[A-Za-z_]\w*\s*=\s*.+',s):s='set '+s
        s=re.sub(r'(?<![=!])!(?!=)', 'not ',s)
        return s
    for n,raw in enumerate(source.splitlines(),1):
        s=raw.strip()
        if not s or s.startswith('#'):continue
        if s.startswith('game '):
            v=s[5:].strip();out.append('game '+(v if v.startswith('"') else json.dumps(v)));continue
        if s.startswith('world '):
            m=re.fullmatch(r'world (2d|3d)\s+(-?[\d.]+)\s+(-?[\d.]+)',s,re.I)
            out.append(f'world {m[1].lower()} [{m[2]},{m[3]}]' if m else s);continue
        if s.startswith('var '):out.append(s.replace('True','true').replace('False','false'));continue
        if s.startswith('hud '):
            v=s[4:].strip()
            if v.startswith('"'):out.append(s)
            else:
                for k in re.split(r'[\s,]+',v):
                    if not re.fullmatch(r'[A-Za-z_]\w*',k):fail(n,'hud expects variable names')
                    out.append('hud '+json.dumps(k+': {'+k+'}'))
            continue
        m=re.fullmatch(r'(player|actor|wall|chaser) ([A-Za-z_]\w*)\s*(.*)',s)
        if m:
            role,name,tail=m.groups();f={}
            if role=='player':f['move']='player'
            if role=='wall':f['solid']=True
            if role=='chaser':f['move']='chase'
            # Values are literals; fields have known fixed arity.
            tok=re.findall(r'"(?:\\.|[^"\\])*"|\[[^\]]*\]|[^\s]+',tail)
            def val(x):
                try:return json.loads(x)
                except ValueError:return x
            i=0
            while i<len(tok):
                k=tok[i];i+=1
                if k in ('ball','box'):f['shape']=k;continue
                if k in ('solid','nonsolid'):f['solid']=k=='solid';continue
                if k not in ('at','size','grid','speed','shape','move','color','count','spacing'):fail(n,'Unknown actor option '+k)
                if i>=len(tok):fail(n,'Missing value for '+k)
                a=val(tok[i]);i+=1
                if k in ('at','size','grid') and not isinstance(a,list):
                    arity=2 if k=='at' else 3
                    if i+arity-1>len(tok):fail(n,'Incomplete vector '+k)
                    a=[a,*[val(x) for x in tok[i:i+arity-1]]];i+=arity-1
                if k in f:fail(n,'Duplicate actor option '+k)
                f[k]=a
            if 'count' in f:
                if 'grid' in f:fail(n,'Use count or grid')
                f['grid']=[f.pop('count'),1,f.pop('spacing',1)]
            if 'spacing' in f:fail(n,'spacing needs count')
            out.append('actor '+name)
            for k,v in f.items():out.append('  '+k+': '+json.dumps(v))
            continue
        m=re.fullmatch(r'(win|lose) if (.+)',s)
        if m:out+=['on tick','  when '+m[2],'  '+m[1]];continue
        if s.startswith('on ') or s.startswith('every '):
            if s.startswith('every '):s='on '+s
            if ':' not in s:fail(n,'Use event: actions')
            header,actions=s.split(':',1);header=header.strip();guard=None
            if ' if ' in header:header,guard=header.split(' if ',1)
            if header.startswith('on key '):header='on press '+header[7:]
            out.append(header)
            if guard:out.append('  when '+guard.strip())
            # split semicolons outside quoted messages
            parts=re.findall(r'(?:[^;"\n]|"(?:\\.|[^"\\])*")+',actions)
            if not parts:fail(n,'Event must have actions')
            out.extend('  '+act(x) for x in parts if x.strip());continue
        if s.startswith('ground '):out.append(s);continue
        fail(n,'Unknown declaration '+s[:80])
    return normalize('\n'.join(out)+'\n')[0]
def compile_flat(source):return compile_source(convert(source))
