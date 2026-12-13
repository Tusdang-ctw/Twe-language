import sys,pathlib,unittest,json
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from twe import compile_source,Diagnostic
P='game "Test"\nworld 2d [20, 20]\n'
class Compiler(unittest.TestCase):
 def test_examples(self):
  for f in (ROOT/'examples').glob('*.twn'):
   with self.subTest(f=f): self.assertEqual(compile_source(f.read_text())['version'],1)
 def reject(self,s):
  with self.assertRaises(Diagnostic):compile_source(P+s)
 def test_errors(self):
  for s in ['actor a\n  foo: 1','var x = "hi"','var x = 1\non tick\n  set x = true','on tick\n  set x = 2','on touch a b\n  win','on tick\n  remove other','var x = 0\non tick\n  set x = __import__("os")','actor a\n  size: [0,1,1]','actor a\n  grid: [1000,1000,1]','actor a\n  move: "player"\n  grid: [2,1,1]','var x = 1\non tick\n  when x\n  win','hud "{unknown}"','on every 0\n  win','actor a\n  color: "red"','var x = 1\non tick\n  set x = self.x']:
   with self.subTest(s=s):self.reject(s)
 def test_expression(self):
  ir=compile_source(P+'var x = 1\nvar b = false\non tick\n  when x < 10 and not b\n  set x = clamp(x + 1, 0, 10)')
  self.assertEqual(ir['rules'][0]['guard'][0],'and')
 def test_deterministic_compiler(self):
  s=(ROOT/'examples'/'coin_maze.twn').read_text();self.assertEqual(json.dumps(compile_source(s)),json.dumps(compile_source(s)))
if __name__=='__main__':unittest.main()
