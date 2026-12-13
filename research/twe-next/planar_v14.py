"""Additional explicit planar syntax forms, with strict legacy fallback."""
import re,json
from compat_v14 import compile_source as previous,preprocess
from twe_extended2 import Diagnostic
def planar(src):
 out=[]
 for raw in preprocess(src).splitlines():
  if not raw[:1].isspace():
   m=re.fullmatch(r'world (2d|3d) (\[.*\])',raw)
   if m:
    try:v=json.loads(m[2])
    except ValueError:v=None
    # The optional third dimension is the unit plane height, not a 3D volume.
    if isinstance(v,list) and len(v)==3 and type(v[2]) in (int,float) and v[2]==1:
     raw='world '+m[1]+' '+json.dumps(v[:2])
   m=re.fullmatch(r'actor ([A-Za-z_]\w*) \(([A-Za-z_]\w*)\)',raw)
   if m and m[1]==m[2]:raw='actor '+m[1]
  out.append(raw)
 return '\n'.join(out)+'\n'
def compile_source(src):
 try:return previous(src)
 except Diagnostic as e:
  try:return previous(planar(src))
  except Diagnostic:raise e
