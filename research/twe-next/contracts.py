"""Formal scene contracts and deterministic source export.
Contracts contain literal requirements, not hidden tests or gameplay solutions."""
import re,json,copy
from inferred import compile_source
NUM=r'-?\d+(?:\.\d+)?'
VEC=r'\[\s*'+NUM+r'\s*,\s*'+NUM+r'\s*\]'
VEC3=r'\[\s*'+NUM+r'\s*,\s*'+NUM+r'\s*,\s*'+NUM+r'\s*\]'
def literal(x):return json.loads(x)
def quote(x):return json.dumps(x,ensure_ascii=True)
def public_contract(text,ir):
    # Restricted controlled-English extraction: only explicit literals and
    # explicitly named declarations; ambiguity leaves the source unchanged.
    text=text.split('\ngame "',1)[0]
    parts=[x.strip() for x in re.split(r'(?<=[.!?])\s+|;\s*',text) if x.strip()]
    states={};actors={};hud=set();evidence=[]
    def add(kind,name,field,val,clause):
        if kind=='state':states[name]=val
        elif kind=='actor':actors.setdefault(name,{})[field]=val
        evidence.append({'kind':kind,'name':name,'field':field,'value':val,'public_clause':clause})
    for x in parts:
        for m in re.finditer(r'\b([A-Za-z_]\w*)\s+(?:starts?|initially|initial value(?: is)?|is (?:boolean|numeric))\s+(true|false|'+NUM+r')\b',x,re.I):
            k,v=m.groups();add('state',k,'initial',literal(v.lower()),x)
        # A second boolean in a comma-separated explicit state list.
        if re.search(r'\b(?:starts?|initially)\s+(?:true|false|'+NUM+r')\b',x,re.I):
            for m in re.finditer(r',\s*([A-Za-z_]\w*)\s+(true|false)\b',x,re.I):
                add('state',m[1],'initial',literal(m[2].lower()),x)
    for x in parts:
        if not re.search(r'\bhud\b|\bdisplay\b',x,re.I):continue
        for k in states:
            if re.search(r'\b'+re.escape(k)+r'\b',x):hud.add(k)
        if len(states)==1 or (len(states)==2 and re.search(r'\bboth\b',x,re.I)) or re.search(r'\ball\b',x,re.I):hud.update(states)
    # Use only actors already explicitly generated, matched by exact name.
    names=list(ir['actors'])
    for k in names:
        for x in parts:
            if not re.search(r'\b'+re.escape(k)+r'\b',x):continue
            if re.search(r'\b(?:touching|on touch|each contact|touch collects|spawn exactly|every \d)\b',x,re.I):continue
            in_clause=[a for a in names if re.search(r'\b'+re.escape(a)+r'\b',x)]
            m=re.search(r'\b'+re.escape(k)+r'\s+(?:(?:starts?|begins?|starting|is)\s+)?(?:at\s+)?('+VEC+r')',x)
            if m:add('actor',k,'at',literal(m[1]),x)
            if len(in_clause)!=1:continue
            m=re.search(r'\b(?:starts?|begins?|starting)\s+at\s+('+VEC+r')',x,re.I)
            if m:add('actor',k,'at',literal(m[1]),x)
            m=re.search(r'\bspeed\s*(?:of\s+|=\s*)?('+NUM+r')\b',x,re.I)
            if m:add('actor',k,'speed',literal(m[1]),x)
            m=re.search(r'\bsize\s*(?:of\s+|=\s*)?('+VEC3+r')',x,re.I)
            if m:add('actor',k,'size',literal(m[1]),x)
            elif re.search(r'\bdefault size\b',x,re.I):add('actor',k,'size',[1,1,1],x)
            if re.search(r'\bnon[- ]solid\b',x,re.I):add('actor',k,'solid',False,x)
            elif re.search(r'\bsolid\b',x,re.I):add('actor',k,'solid',True,x)
            if re.search(r'\bball[- ]shaped\b|\bball\b',x,re.I):add('actor',k,'shape','ball',x)
            if re.search(r'\bplayer movement\b|\bplayer speed\b|\buses player\b',x,re.I):add('actor',k,'move','player',x)
            elif re.search(r'\bchasers?\b',x,re.I):add('actor',k,'move','chase',x)
            elif re.search(r'\bstationary\b',x,re.I):add('actor',k,'move','none',x)
            count=re.search(r'\b(?:place|create|count)\s+(\d+)\b',x,re.I)
            space=re.search(r'\b(?:spaced|spacing)\s+('+NUM+r')\b',x,re.I)
            if count and space and re.search(r'\b(?:positive x|along x|along the x)\b',x,re.I):
                add('actor',k,'grid',[int(count[1]),1,literal(space[1])],x)
            if re.search(r'\bspawn-only\b|\bno initial instances\b',x,re.I):add('actor',k,'grid',[0,0,1],x)
    return {'state':states,'actors':actors,'hud':sorted(hud),'evidence':evidence}
def expression(e):
    op,*a=e
    if op=='const':return quote(a[0])
    if op=='var':return a[0]
    if op=='entity':return a[0]+'.'+a[1]
    if op=='count':return 'count('+quote(a[0])+')'
    if op=='neg':return '(-'+expression(a[0])+')'
    if op=='not':return '(not '+expression(a[0])+')'
    if op in ('+','-','*','/','%','==','!=','<','<=','>','>=','and','or'):return '('+(' '+op+' ').join(expression(x) for x in a)+')'
    if op in ('abs','min','max','clamp'):return op+'('+', '.join(expression(x) for x in a)+')'
    raise ValueError('Unsupported expression '+op)
def source(ir):
    out=['game '+quote(ir['title']),'world '+ir['mode']+' '+quote(ir['area'])]
    if ir['ground']!='#25364b':out.append('ground '+quote(ir['ground']))
    for k,v in ir['state'].items():out.append('var '+k+' = '+quote(v))
    for k,a in ir['actors'].items():
        out.append('actor '+k)
        for f,v in a.items():out.append('  '+f+': '+quote(v))
    for h in ir['hud']:out.append('hud '+quote(h))
    def actions(seq,ind):
        for a in seq:
            op=a[0]
            if op=='if':
                out.append(ind+'if '+expression(a[1]));actions(a[2],ind+'  ')
                if a[3]:out.append(ind+'else');actions(a[3],ind+'  ')
            elif op=='set':out.append(ind+'set '+a[1]+' = '+expression(a[2]))
            elif op=='remove':out.append(ind+'remove '+a[1])
            elif op=='spawn':out.append(ind+'spawn '+a[1]+' at ['+expression(a[2])+', '+expression(a[3])+']')
            elif op in ('message','hud'):out.append(ind+op+' '+quote(a[1]))
            elif op in ('win','lose'):out.append(ind+op)
            else:raise ValueError('Unsupported action '+op)
    for r in ir['rules']:
        out.append('on '+' '.join(str(x) for x in r['event']))
        if r['guard'] is not None:
            out.append('  if '+expression(r['guard']));actions(r['actions'],'    ')
            if r.get('otherwise'):out.append('  else');actions(r['otherwise'],'    ')
        else:actions(r['actions'],'  ')
    return '\n'.join(out)+'\n'
def apply(ir,contract):
    d=copy.deepcopy(ir);changes=[]
    expected=contract['state'];missing=[k for k in expected if k not in d['state']];extra=[k for k in d['state'] if k not in expected]
    # Unambiguous 1:1 rename only; actor and variable namespaces are independent.
    if len(missing)==len(extra)==1 and type(expected[missing[0]])==type(d['state'][extra[0]]):
        old,new=extra[0],missing[0]
        d['state'][new]=d['state'].pop(old)
        def change_expr(e):
            if e is None:return
            if e[0]=='var' and e[1]==old:e[1]=new
            for x in e[1:]:
                if isinstance(x,list):change_expr(x)
        def change_actions(seq):
            for a in seq:
                if a[0]=='set':
                    if a[1]==old:a[1]=new
                    change_expr(a[2])
                elif a[0]=='if':change_expr(a[1]);change_actions(a[2]);change_actions(a[3])
                elif a[0]=='spawn':change_expr(a[2]);change_expr(a[3])
                elif a[0] in ('hud','message'):a[1]=a[1].replace('{'+old+'}','{'+new+'}')
        for r in d['rules']:
            change_expr(r['guard']);change_actions(r['actions']);change_actions(r.get('otherwise',[]))
        d['hud']=[s.replace('{'+old+'}','{'+new+'}') for s in d['hud']]
        changes.append({'rename_state':[old,new]})
    for k,v in expected.items():
        if k in d['state'] and type(v)==type(d['state'][k]) and d['state'][k]!=v:
            changes.append({'state':k,'before':d['state'][k],'after':v});d['state'][k]=v
    for k,fields in contract['actors'].items():
        if k not in d['actors']:continue
        for f,v in fields.items():
            if d['actors'][k].get(f)!=v:
                changes.append({'actor':k,'field':f,'before':d['actors'][k].get(f),'after':v});d['actors'][k][f]=v
    for k in contract['hud']:
        if k in d['state'] and not any('{'+k+'}' in h for h in d['hud']):
            d['hud'].append(k+': {'+k+'}');changes.append({'hud_added':k})
    code=source(d);compile_source(code)
    return code,changes
