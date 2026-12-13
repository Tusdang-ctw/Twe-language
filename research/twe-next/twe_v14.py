#!/usr/bin/env python3
"""Twe Next v1.4 experimental compiler and standalone game builder."""
import argparse,pathlib,sys,json,re,subprocess,os
from twe_extended2 import Diagnostic
from planar_v14 import compile_source
from inferred import infer
ROOT=pathlib.Path(__file__).resolve().parent
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
 for cmd in ('verify','ir','build'):
  q=sub.add_parser(cmd);q.add_argument('source',type=pathlib.Path);q.add_argument('--infer-state',action='store_true')
  if cmd=='build':q.add_argument('--out',type=pathlib.Path,required=True)
 sub.add_parser('test');a=p.parse_args()
 if a.cmd=='test':return subprocess.call([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT)
 try:
  src=a.source.read_text(encoding='utf-8-sig');added=[]
  normalized,added=infer(src)
  if added and not a.infer_state:raise Diagnostic(1,"Implicit state requires --infer-state: "+", ".join(added))
  if a.infer_state:src=normalized
  ir=compile_source(src)
 except (Diagnostic,OSError,ValueError,TypeError,RecursionError) as e:print(str(e),file=sys.stderr);return 1
 for v in added:print('Experimental inferred state: '+v,file=sys.stderr)
 if a.cmd=='verify':print('OK: source compiled');return 0
 if a.cmd=='ir':print(json.dumps(ir,separators=(',',':')));return 0
 a.out.mkdir(parents=True,exist_ok=True)
 js='\n'.join((ROOT/'runtime'/f).read_text(encoding='utf-8') for f in ('engine_nested.mjs','render.mjs','app_extended2.mjs'))
 js=re.sub(r'^import [^;]+;', '', js, flags=re.M).replace('export class ','class ').replace('export const ','const ')
 payload=json.dumps(ir,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
 js=js.replace("await (await fetch('./game.json')).json()",payload)
 html=(ROOT/'runtime/index.html').read_text(encoding='utf-8').replace('<script type="module" src="app.mjs"></script>','<script type="module">'+js+'</script>')
 (a.out/'index.html').write_text(html,encoding='utf-8');(a.out/'game.json').write_text(json.dumps(ir,indent=2),encoding='utf-8')
 print('Built '+str(a.out.resolve()));return 0
if __name__=='__main__':sys.exit(main())
