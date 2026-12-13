"""Public-only language guidance and candidate checks."""
import re
def hints(text):
 t=text.lower();out=['Use exact names and numeric values. Do not copy example actors or rules unless requested.']
 if re.search(r'\b(?:spaced|spacing|row|grid|copies|instances)\b',t):out.append('Repeated objects: actor NAME with grid: [number,1,spacing]. Include the requested count, spacing and speed. Do not write repeated identical declarations.')
 if re.search(r'\b(?:spawn|spawn-only)\b',t):out.append('Spawn-only type uses grid: [0,0,1]. Spawn is an action, NEVER an actor property. Periodic spawning: on every N with action spawn NAME at [x,z].')
 if re.search(r'\b(?:countdown|seconds|timer|timed|survive|every|once per)\b',t):out.append('Time is seconds. on tick runs 60 times per second, so do not increment/decrement a seconds counter there. Use on every 1 for whole seconds; use time in conditions. Separate win and lose rules.')
 if re.search(r'\b(?:touch|contact|pickup|collect|entry|entries)\b',t):out.append('Touch event fires once per entry: on touch FIRST SECOND. It does not repeat while overlapping. Remove other removes second actor. Use separate win conditions when required.')
 if re.search(r'\b(?:press|toggle|holding|key)\b',t):out.append('on press Space, on press KeyE, etc. are edge-triggered, not repeated while held. Declare exact state names. Only implement requested key events.')
 if re.search(r'\b(?:capped|cap|floor|bounded|minimum|maximum|floored)\b',t):out.append('For bounded arithmetic use min(v + n, limit) or max(v - n, limit).')
 if re.search(r'\bno\s+(?:win/lose|win or lose|timers|input|actors)\b',t):out.append('Respect explicit negative requirements: omit unrequested actors, timers, inputs, and win/lose rules.')
 return '\n'.join(out)
def walk(actions):
 for a in actions:
  yield a
  if a[0]=='if':yield from walk(a[2]);yield from walk(a[3])
def assess(text,ir,contract):
    """Score candidates by public literal requirements and broad mechanic presence.
    Not a behavioral evaluator; no task IDs, checks, or reference solutions."""
    checks=[]
    def add(label,ok,weight=1):checks.append({'label':label,'pass':bool(ok),'weight':weight})
    t=text.split('\ngame "',1)[0];low=t.lower()
    rules=ir['rules'];events=[r['event'] for r in rules]
    acts=[a for r in rules for a in walk(r['actions']+r.get('otherwise',[]))]
    for k,v in contract['state'].items():add('state '+k,k in ir['state'] and type(ir['state'][k])==type(v) and ir['state'][k]==v,2)
    for k,d in contract['actors'].items():
        for f,v in d.items():add(k+'.'+f,ir['actors'].get(k,{}).get(f)==v,2)
    for k in contract['hud']:add('HUD '+k,any('{'+k+'}' in h for h in ir['hud']),1)
    if re.search(r'\bno actors (?:needed|required)\b',low):add('no actors',not ir['actors'],3)
    if re.search(r'\bno (?:win/lose|win or lose|win and lose)\b',low):add('no win/lose',not any(a[0] in ('win','lose') for a in acts),3)
    else:
        if re.search(r'\bwin\b|\bwins\b',low):add('win action',any(a[0]=='win' for a in acts),2)
        if re.search(r'\blose\b|\bloses\b',low):add('lose action',any(a[0]=='lose' for a in acts),2)
    if re.search(r'\bno (?:[^.]{0,30} or )?timers\b',low):add('no timer',not any(e[0]=='every' for e in events),2)
    if re.search(r'\bno input (?:needed|required|necessary)\b',low):add('no key events',not any(e[0]=='press' for e in events),2)
    if re.search(r'\b(?:touch|touching|contact|entry|entries|collects|pickup)\b',low):add('touch event',any(e[0]=='touch' for e in events),2)
    if re.search(r'\b(?:countdown|once per full second|once per second)\b',low):add('whole-second timer',any(e[0]=='every' and e[1]==1 for e in events),2)
    for m in re.finditer(r'\bevery\s+(\d+(?:\.\d+)?)\s+seconds?\b',low):
        add('timer '+m[1],any(e[0]=='every' and e[1]==float(m[1]) for e in events),2)
    for m in re.finditer(r'\b(Space|Enter|[A-Z])\s+(?:key\s+)?press(?:es)?\b|\b(?:press|pressing)\s+(Space|Enter|[A-Z])\b',t):
        k=m[1] or m[2];k='Key'+k if len(k)==1 else k
        add('key '+k,any(e==['press',k] for e in events),2)
    if re.search(r'\bspawn\b',low) and not re.search(r'\bno spawning\b',low):add('spawn action',any(a[0]=='spawn' for a in acts),2)
    if re.search(r'\b(?:removes?|disappears?|collects and removes)\b',low):add('remove action',any(a[0]=='remove' for a in acts),1)
    if re.search(r'\bno (?:win/lose|win or lose)\b',low) and re.search(r'\bmovement\b',low):
        # Mere sandbox must not introduce contact removal absent a removal request.
        if not re.search(r'\b(?:remove|disappear|collect)\b',low):add('no unrequested removal',not any(a[0]=='remove' for a in acts),2)
    return sum(c['weight'] for c in checks if c['pass']),sum(c['weight'] for c in checks),checks
