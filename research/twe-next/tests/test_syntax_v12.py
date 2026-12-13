import sys,pathlib,unittest,json,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from extended import convert
from twe_extended import compile_source,Diagnostic
from twe import compile_source as original
from familiar import compile_familiar
from flat import compile_flat
from typed import scene_source,rule_source
P='game "Test"\nworld 2d [12,10]\n'
class Syntax(unittest.TestCase):
 def test_all_reference_ir_equal(self):
  for f in (ROOT/'bench/reference').glob('*.twn'):
   src=f.read_text(encoding='utf-8')
   self.assertEqual(compile_source(src),original(src),f.name)
 def test_group(self):
  src=P+'actor tiles\n  at: [-2, 1]\n  color: "#abcdef"\nactor tiles\n  at: [0, 1]\n  color: "#abcdef"\nactor tiles\n  at: [2, 1]\n  color: "#abcdef"\n'
  ir=compile_source(convert(src))
  self.assertEqual(ir['actors']['tiles']['grid'],[3,1,2])
 def test_conflicting_group_rejected(self):
  with self.assertRaises(Diagnostic):compile_source(convert(P+'actor a\n  at: [0,0]\nactor a\n  at: [1,0]\n  speed: 8\n'))
 def test_boolean_namespace_else(self):
  src=P+'var tile = false\nactor tile\n  at: [0,0]\nvar n = 0\non press KeyE\n  when !tile\n  set tile = true\n  set n = 1\n  else\n  set tile = false\n  set n = 2\n'
  ir=compile_source(convert(src));self.assertEqual(len(ir['rules'][0]['otherwise']),2)
  js='import {Game} from "./runtime/engine_extended.mjs"; const g=new Game(JSON.parse(process.argv[1]));g.step(["KeyE"]);let a=g.snapshot();g.step([]);g.step(["KeyE"]);console.log(JSON.stringify([a,g.snapshot()]));'
  a,b=json.loads(subprocess.check_output(['node','--input-type=module','-e',js,json.dumps(ir)],cwd=ROOT,text=True))
  self.assertEqual((a['state']['tile'],a['state']['n']),(True,1));self.assertEqual((b['state']['tile'],b['state']['n']),(False,2))
 def test_vectors(self):
  src=P+'actor token\n  grid: [0,0,1]\non start\n  spawn token at [1,2] + [2,3] * 2\n'
  ir=compile_source(convert(src));self.assertEqual(ir['rules'][0]['actions'][0][0],'spawn')
 def test_familiar(self):
  src='game("Test")\nworld("2d",12,10)\na=0\nhud(a)\nplayer("p",at=[0,0],speed=5)\nwith key("E"):\n    a += 1\nwin_if(a>=4)\n'
  self.assertEqual(compile_familiar(src)['actors']['p']['speed'],5)
 def test_flat(self):
  src='game "Test"\nworld 2d 12 10\nvar n = 0\nhud n\nplayer p at 0 0 speed 5\non key E: n += 2\nwin if n >= 4\n'
  self.assertEqual(compile_flat(src)['rules'][0]['event'],['press','KeyE'])
 def test_typed(self):
  scene={'title':'Test','dimension':'2d','size':[12,10],'state':[{'name':'n','initial':0}],'actors':[],'hud':['n']}
  r={'rules':[{'event':{'type':'key','key':'E'},'actions':[{'op':'add','var':'n','value':2,'max':5}]}]}
  self.assertEqual(original(scene_source(scene)+rule_source(r,scene))['rules'][0]['event'],['press','KeyE'])
if __name__=='__main__':unittest.main()
