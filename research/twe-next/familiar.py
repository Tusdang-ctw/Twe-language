"""Familiar Python-like declarative syntax. Parses AST; never executes Python."""
import ast,json,re
from twe import compile_source,Diagnostic
from normalize import normalize
def fail(node,msg):raise Diagnostic(getattr(node,'lineno',1),msg)
def literal(node):
    try:return ast.literal_eval(node)
    except (ValueError,TypeError,SyntaxError):fail(node,'Expected a literal value')
def name(node):
    if isinstance(node,ast.Name):return node.id
    if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',node.value):return node.value
    fail(node,'Expected an identifier or quoted identifier')
def call(node):
    if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name):fail(node,'Expected a supported call')
    if any(k.arg is None for k in node.keywords):fail(node,'No keyword expansion')
    return node.func.id,node.args,{k.arg:k.value for k in node.keywords}
def expr(node):
    if isinstance(node,ast.Constant) and isinstance(node.value,bool):return str(node.value).lower()
    if isinstance(node,ast.Name):return {'True':'true','False':'false'}.get(node.id,node.id)
    s=ast.unparse(node)
    # Replace Python booleans by AST-aware tokenization, preserving strings.
    import tokenize,io
    tokens=list(tokenize.generate_tokens(io.StringIO(s).readline))
    return tokenize.untokenize([t._replace(string={'True':'true','False':'false'}.get(t.string,t.string)) if t.type==tokenize.NAME else t for t in tokens]).strip()
def dump(v):return json.dumps(v,ensure_ascii=True)
def key(n):
    s=str(literal(n))
    return 'Key'+s.upper() if len(s)==1 and s.isalpha() else {'space':'Space','enter':'Enter'}.get(s.lower(),s)
def convert(source):
    if len(source)>200000:raise Diagnostic(1,'Source exceeds limit')
    # Original source remains supported. This branch is generic, not task dependent.
    if re.search(r'(?m)^\s*game\s+"',source):
        return normalize(source)[0]
    try:tree=ast.parse(source)
    except SyntaxError as e:raise Diagnostic(e.lineno or 1,'Invalid declarative syntax: '+e.msg)
    lines=[];state=set()
    def rule(event,body,guard=None):
        if not body:raise Diagnostic(1,'Empty event')
        lines.append('on '+event)
        if guard is not None:lines.append('  when '+expr(guard))
        for a in body:lines.append('  '+action(a))
    def action(node):
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            return 'set '+node.targets[0].id+' = '+expr(node.value)
        if isinstance(node,ast.AugAssign) and isinstance(node.target,ast.Name):
            op={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/'}.get(type(node.op))
            if op:return 'set '+node.target.id+' = '+node.target.id+' '+op+' ('+expr(node.value)+')'
        if isinstance(node,ast.Expr):
            f,a,k=call(node.value)
            if not k:
                if f in ('win','lose') and not a:return f
                if f in ('remove','destroy') and len(a)==1:return 'remove '+name(a[0])
                if f=='message' and len(a)==1:return 'message '+dump(literal(a[0]))
                if f=='spawn' and len(a)==2:return 'spawn '+name(a[0])+' at '+expr(a[1])
        fail(node,'Supported actions: assignment, +=, -=, win(), lose(), remove(other), spawn(actor,[x,z]), message("text")')
    for n in tree.body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            k=n.targets[0].id
            if k in state:fail(n,'Duplicate state '+k)
            state.add(k);lines.append('var '+k+' = '+dump(literal(n.value)));continue
        if isinstance(n,ast.With) and len(n.items)==1 and n.items[0].optional_vars is None:
            f,a,k=call(n.items[0].context_expr)
            if k:fail(n,'No keyword arguments in events')
            if f in ('start','tick') and not a:event=f
            elif f=='every' and len(a)==1:event='every '+str(literal(a[0]))
            elif f in ('key','press') and len(a)==1:event='press '+key(a[0])
            elif f=='touch' and len(a)==2:event='touch '+name(a[0])+' '+name(a[1])
            else:fail(n,'Unknown event; use start(), tick(), every(seconds), key("E"), touch(a,b)')
            if len(n.body)==1 and isinstance(n.body[0],ast.If) and not n.body[0].orelse:
                rule(event,n.body[0].body,n.body[0].test)
            else:rule(event,n.body)
            continue
        if not isinstance(n,ast.Expr):fail(n,'Expected declaration or with event')
        f,a,k=call(n.value)
        if f=='game' and len(a)==1 and not k:lines.append('game '+dump(literal(a[0])))
        elif f=='world' and len(a)==3 and not k:lines.append('world '+str(literal(a[0])).lower()+' '+dump([literal(a[1]),literal(a[2])]))
        elif f=='world' and len(a)==2 and not k:lines.append('world '+str(literal(a[0])).lower()+' '+dump(literal(a[1])))
        elif f in ('actor','player','wall','chaser') and len(a)==1:
            fields={i:literal(v) for i,v in k.items()}
            if f=='player':fields.setdefault('move','player')
            if f=='wall':fields.setdefault('solid',True)
            if f=='chaser':fields.setdefault('move','chase')
            if 'count' in fields:
                if 'grid' in fields:fail(n,'Use count or grid, not both')
                fields['grid']=[fields.pop('count'),1,fields.pop('spacing',1)]
            if 'spacing' in fields:fail(n,'spacing requires count')
            lines.append('actor '+name(a[0]))
            for i,v in fields.items():lines.append('  '+i+': '+dump(v))
        elif f=='hud' and not k:
            for v in a:
                if isinstance(v,ast.Name):s=v.id+': {'+v.id+'}'
                else:
                    s=literal(v)
                    if isinstance(s,str) and s in state:s=s+': {'+s+'}'
                lines.append('hud '+dump(s))
        elif f in ('win_if','lose_if') and len(a)==1 and not k:
            lines.extend(['on tick','  when '+expr(a[0]),'  '+f.split('_')[0]])
        elif f=='ground' and len(a)==1 and not k:lines.append('ground '+dump(literal(a[0])))
        else:fail(n,'Unknown declaration: '+f)
    return normalize('\n'.join(lines)+'\n')[0]
def compile_familiar(source):return compile_source(convert(source))
