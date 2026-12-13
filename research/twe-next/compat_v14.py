"""Source-only syntax compatibility. No public request or benchmark access."""
import re,json
from inferred import compile_source as previous
from twe_extended2 import Diagnostic
IDENT=r'[A-Za-z_][A-Za-z_0-9]*'
def preprocess(src):
    if len(src)>200000:raise Diagnostic(1,'Source too large')
    # Remove line comments outside strings, preserve original indentation.
    out=[];actors={};player_names=set();current=None
    for n,raw in enumerate(src.splitlines(),1):
        parts=re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')',raw)
        buf=''
        for j,part in enumerate(parts):
            if j%2==0 and '#' in part:
                buf+=part.split('#',1)[0];break
            buf+=part
        # Leave full comment-only lines out; no effect on semantics.
        s=buf.strip()
        if not s:continue
        ind=buf[:len(buf)-len(buf.lstrip())].replace('\t','  ')
        if not ind:
            m=re.fullmatch(r'var ('+IDENT+r')\s*=\s*actor ('+IDENT+r'):?',s)
            if m:
                if m[1]!=m[2]:raise Diagnostic(n,'Actor alias must equal its declared name')
                s='actor '+m[1]
            m=re.fullmatch(r'(actor|player|wall|chaser|template) ('+IDENT+r'):?',s)
            current=m[2] if m else None
            if m:
                actors[current]={}
                if m[1]=='player':player_names.add(current)
        elif current:
            if re.fullmatch(r'(?:move|controller|movement):\s*["\']?player["\']?',s):player_names.add(current)
            m=re.fullmatch(r'(at|position):\s*\(([^()]*)\)',s)
            if m:s=m[1]+': ['+m[2]+']'
        out.append(ind+s)
    lines=[]
    for raw in out:
        s=raw.strip();ind=raw[:len(raw)-len(raw.lstrip())]
        # count(actor) is an actor-namespace lookup, independent of state.
        parts=re.split(r'("(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\')',s)
        for i in range(0,len(parts),2):
            parts[i]=re.sub(r'\bcount\(('+IDENT+r')\)',lambda m:'count('+json.dumps(m[1])+')' if m[1] in actors else m[0],parts[i])
        s=''.join(parts)
        if not ind:
            m=re.fullmatch(r'on touch ('+IDENT+r'):?',s)
            if m and len(player_names)==1 and m[1] not in player_names and m[1] in actors:
                s='on touch '+next(iter(player_names))+' '+m[1]
            m=re.fullmatch(r'on (?:key|press) ["\']?([A-Za-z0-9]+)["\']?:?',s)
            if m:
                key=m[1];key={'space':'Space','enter':'Enter','left':'ArrowLeft','right':'ArrowRight','up':'ArrowUp','down':'ArrowDown'}.get(key.lower(),key)
                s='on press '+key
        lines.append(ind+s)
    return '\n'.join(lines)+'\n'
def compile_source(src):
    # Existing syntax is always preferred; compatibility path must compile fully.
    try:return previous(src)
    except Diagnostic as original:
        adjusted=preprocess(src)
        if adjusted==src:raise
        try:return previous(adjusted)
        except Diagnostic:raise original
