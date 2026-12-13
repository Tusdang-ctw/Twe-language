import pathlib,sys,unittest,json,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from inferred import compile_source,infer
from twe_extended2 import Diagnostic
from contracts import source,public_contract,apply
P='game "Lab"\nworld 2d [18,12]\n'
def sim(ir,trace):
 js='import {Game} from "./runtime/engine_nested.mjs"; const g=new Game(JSON.parse(process.argv[1]));const a=[];for(const x of JSON.parse(process.argv[2])){for(let i=0;i<x.ticks;i++)g.step(x.keys);a.push(g.snapshot())}console.log(JSON.stringify(a));'
 return json.loads(subprocess.check_output(['node','--input-type=module','-e',js,json.dumps(ir),json.dumps(trace)],cwd=ROOT,text=True))
class V13(unittest.TestCase):
 def test_nested_branch_after_update(self):
  src=P+'var stock = 1\non press E\n  if stock < 6\n    stock += 3\n    if stock > 6\n      stock = 6\n  else\n    stock = 0\n'
  ir=compile_source(src)
  a=sim(ir,[{'keys':['KeyE'],'ticks':1},{'keys':[],'ticks':1},{'keys':['KeyE'],'ticks':1},{'keys':[],'ticks':1},{'keys':['KeyE'],'ticks':1}])
  self.assertEqual([x['state']['stock'] for x in a],[4,4,6,6,0])
 def test_nested_terminal_stops_following_actions(self):
  ir=compile_source(P+'var n = 0\non press E\n  if n == 0\n    win\n  n = 9\n')
  a=sim(ir,[{'keys':['KeyE'],'ticks':1}])[0];self.assertEqual(a['status'],'win');self.assertEqual(a['state']['n'],0)
 def test_inferred_state_explicit_literal(self):
  src=P+'on press Q\n  set active = true\n'
  out,added=infer(src);self.assertEqual(added,['var active = false'])
  ir=compile_source(src);self.assertFalse(ir['state']['active'])
  self.assertTrue(sim(ir,[{'keys':['KeyQ'],'ticks':1}])[0]['state']['active'])
 def test_inference_conflict_and_unknown(self):
  for src in ['on start\n  set a = true\non tick\n  set a = 1\n','on tick\n  set a = missing + 1\n']:
   with self.subTest(src=src),self.assertRaises(Diagnostic):compile_source(P+src)
 def test_macros(self):
  src=P+'var n = 0\nvar flag = false\nplayer walker\n  at: [-5,0]\n  speed: 3\nactor tiles\n  at: [-2,1]\n  count: 3\n  spacing: 2\ntemplate orb\n  at: [0,0]\nwall panel\n  at: [4,0]\non press E\n  add n 4 cap 5\n  toggle flag\non press Q\n  subtract n 3 floor 0\n'
  ir=compile_source(src)
  self.assertEqual(ir['actors']['tiles']['grid'],[3,1,2]);self.assertEqual(ir['actors']['orb']['grid'][0],0)
  self.assertEqual(ir['actors']['walker']['move'],'player');self.assertTrue(ir['actors']['panel']['solid'])
  a=sim(ir,[{'keys':['KeyE'],'ticks':1},{'keys':[],'ticks':1},{'keys':['KeyE'],'ticks':1},{'keys':[],'ticks':1},{'keys':['KeyQ'],'ticks':1}])
  self.assertEqual(a[-1]['state'],{'n':2,'flag':False})
 def test_export_behavior(self):
  src=P+'var stock = 2\non press E\n  if stock < 6\n    stock += 3\n    if stock > 6\n      stock = 6\n  else\n    stock = 0\n'
  ir=compile_source(src);roundtrip=compile_source(source(ir))
  trace=[{'keys':['KeyE'],'ticks':1},{'keys':[],'ticks':1},{'keys':['KeyE'],'ticks':1}]
  self.assertEqual(sim(ir,trace),sim(roundtrip,trace))
 def test_public_contract_independent_example(self):
  src=P+'var stock = 0\nactor cart\n  at: [0,0]\n  move: "player"\n'
  ir=compile_source(src);c=public_contract('Cart demo. Actor cart starts at [-3,2], uses player movement at speed 7. stock starts 8, show on HUD.',ir)
  out,changes=apply(ir,c);new=compile_source(out)
  self.assertEqual(new['state']['stock'],8);self.assertEqual(new['actors']['cart']['at'],[-3,2]);self.assertEqual(new['actors']['cart']['speed'],7);self.assertIn('stock: {stock}',new['hud'])
 def test_contract_does_not_invent_behavior(self):
  ir=compile_source(P+'var tokens = 0\non press E\n  set tokens = tokens + 1\n')
  c=public_contract('tokens starts 2. Win after a secret condition.',ir)
  out,changes=apply(ir,c);new=compile_source(out)
  self.assertEqual(new['state']['tokens'],2);self.assertEqual(new['rules'][0]['actions'],ir['rules'][0]['actions'])
if __name__=='__main__':unittest.main()
