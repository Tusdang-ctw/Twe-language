import sys,pathlib,unittest,json,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from extended2 import convert
from twe_extended2 import compile_source,Diagnostic
from twe import compile_source as original
P='game "Test"\nworld 2d [12,10]\n'
class Extended2(unittest.TestCase):
 def test_legacy_ir(self):
  for f in (ROOT/'bench/reference').glob('*.twn'):
   src=f.read_text(encoding='utf-8')
   self.assertEqual(compile_source(src),original(src),f.name)
 def test_digit_and_empty(self):
  ir=compile_source(convert(P+'var n = 0\non press 2\n  set n = n + 1\non tick\n'))
  self.assertEqual(ir['rules'][0]['event'],['press','Digit2'])
  self.assertEqual(len(ir['rules']),1)
 def test_scoped_entry_and_dynamic_hud(self):
  src=P+'var visits = 0\nactor walker\n  at: [-2,0]\n  move: "player"\nactor zone\n  at: [0,0]\n  on enter\n    set visits = visits + 1\n    hud "Visits {visits}"\n'
  ir=compile_source(convert(src))
  self.assertEqual(ir['rules'][0]['event'],['touch','walker','zone'])
  js='import {Game} from "./runtime/engine_extended2.mjs"; const g=new Game(JSON.parse(process.argv[1])); for(let i=0;i<35;i++)g.step(["KeyD"]); for(let i=0;i<60;i++)g.step([]); console.log(JSON.stringify([g.state.visits,g.hud]));g.reset();console.log(JSON.stringify(g.hud));'
  output=subprocess.check_output(['node','--input-type=module','-e',js,json.dumps(ir)],cwd=ROOT,text=True).splitlines()
  self.assertEqual(json.loads(output[0]),[1,['Visits {visits}']])
  self.assertEqual(json.loads(output[1]),[])
 def test_bad_hud_rejected(self):
  with self.assertRaises(Diagnostic):compile_source(P+'on start\n  hud "{missing}"\n')
 def test_guard_else(self):
  ir=compile_source(convert(P+'var n = 0\non press 1\n  when n == 0\n  set n = 1\n  else\n  set n = 0\n'))
  self.assertEqual(len(ir['rules'][0]['otherwise']),1)
if __name__=='__main__':unittest.main()
