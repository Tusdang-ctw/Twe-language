"""Conservative authoring syntax normalization; never reads task specs or tests."""
import re,json
ALIASES={'position':'at','controller':'move','movement':'move','movement_speed':'speed','scale':'size','collidable':'solid'}
COLORS={'white':'#ffffff','black':'#000000','red':'#ff0000','green':'#008000','blue':'#0000ff','yellow':'#ffff00','cyan':'#00ffff','orange':'#ffa500','purple':'#800080','gray':'#808080','grey':'#808080'}
def normalize(source):
    if len(source)>200000:return source,[]
    out=[];changes=[];block=None;event=None;guard=False;body=False
    def add(s,old,n):
        out.append(s)
        if s!=old:changes.append({'line':n,'before':old,'after':s})
    for n,raw in enumerate(source.splitlines(),1):
        s=raw.strip()
        if not s or s.startswith('#'):
            out.append(raw);continue
        if not raw[0].isspace():
            if s.startswith('actor '):
                block='actor';s=s.removesuffix(':')
            elif s.startswith('on '):
                block='rule';s=s.removesuffix(':')
                s=re.sub(r'^on (?:key|keydown|key_press|press_key) ', 'on press ',s)
                s=re.sub(r'^on press ([A-Za-z])$',lambda m:'on press Key'+m[1].upper(),s)
                s=re.sub(r'^on press (space|enter)$',lambda m:'on press '+m[1].title(),s,flags=re.I)
                s=re.sub(r'^on every ([0-9.]+) (?:\(?seconds?\)?|s)$',r'on every \1',s)
                event=s;guard=body=False
            else:block=None
            add(s,raw,n);continue
        if block=='actor':
            m=re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*):\s*(.+)',s)
            if m:
                key=ALIASES.get(m[1],m[1]);v=m[2]
                if key in ('move','shape') and v in ('player','none','chase','box','ball'):v=json.dumps(v)
                if key=='color':
                    try:c=json.loads(v)
                    except ValueError:c=v
                    if isinstance(c,str):
                        if c.lower() in COLORS:v=json.dumps(COLORS[c.lower()])
                        elif re.fullmatch(r'#[0-9a-fA-F]{3}',c):v=json.dumps('#'+''.join(x*2 for x in c[1:]))
                        elif re.fullmatch(r'#[0-9a-fA-F]{6}',c):v=json.dumps(c)
                s=key+': '+v
            add('  '+s,raw,n)
        elif block=='rule':
            if s.startswith('when ') or s.startswith('if '):
                s='when '+s.split(' ',1)[1].removesuffix(':')
                if body:
                    # New guard means a new independent rule, in source order.
                    out.append(event);changes.append({'line':n,'before':'','after':event});guard=body=False
                guard=True
            else:
                m=re.fullmatch(r'(?:set )?([A-Za-z_][A-Za-z0-9_]*)\s*([+\-*/])=\s*(.+)',s)
                if m:s=f'set {m[1]} = {m[1]} {m[2]} ({m[3]})'
                elif re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*\s*=\s*.+',s):s='set '+s
                # In touch events the named actor is unambiguous only if names differ.
                m=re.fullmatch(r'(?:destroy|remove) ([A-Za-z_][A-Za-z0-9_]*)',s)
                e=event.split()
                if m and len(e)==4 and e[1]=='touch' and e[2]!=e[3]:
                    if m[1]==e[2]:s='remove self'
                    elif m[1]==e[3]:s='remove other'
                body=True
            add('  '+s,raw,n)
        else:add(raw,raw,n)
    return '\n'.join(out)+'\n',changes
