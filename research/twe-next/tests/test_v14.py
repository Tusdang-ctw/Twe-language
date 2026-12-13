import unittest,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from planar_v14 import compile_source
from inferred import compile_source as old
from twe_extended2 import Diagnostic
from example_bank import EXAMPLES
P='game "Test"\nworld 3d [16,12]\n'
class V14(unittest.TestCase):
 def test_legacy_ir(self):
  for f in (ROOT/'bench/reference').glob('*.twn'):
   src=f.read_text(encoding='utf-8');self.assertEqual(compile_source(src),old(src),f.name)
 def test_actor_alias(self):
  ir=compile_source(P+'var rover = actor rover\n  at: [1,2]\n  move: "player"\n')
  self.assertEqual(ir['actors']['rover']['at'],[1,2])
  self.assertNotIn('rover',ir['state'])
 def test_redundant_label(self):
  self.assertIn('stone',compile_source(P+'actor stone (stone)\n')['actors'])
  with self.assertRaises(Diagnostic):compile_source(P+'actor stone (other)\n')
 def test_planar_unit_height(self):
  self.assertEqual(compile_source('game "Plane"\nworld 3d [18,12,1]\n')['area'],[18,12])
  with self.assertRaises(Diagnostic):compile_source('game "Plane"\nworld 3d [18,12,4]\n')
 def test_comments_and_quoted_hash(self):
  ir=compile_source(P+'actor stone # comment\n  color: "#abc123" # keep color\n')
  self.assertEqual(ir['actors']['stone']['color'],'#abc123')
 def test_actor_count_and_touch_shorthand(self):
  ir=compile_source(P+'var n = 0\nactor rover\n  move: "player"\nactor leaf\n  at: [3,0]\non touch leaf\n  set n = count(leaf)\n')
  self.assertEqual(ir['rules'][0]['event'],['touch','rover','leaf'])
  self.assertEqual(ir['rules'][0]['actions'][0][2],['count','leaf'])
 def test_unknown_still_rejected(self):
  for src in ['actor leaf\n  mystery: true\n','var alias = actor stone\n','on touch ghost\n  win\n']:
   with self.subTest(src=src),self.assertRaises(Diagnostic):compile_source(P+src)
 def test_examples(self):
  for f in (ROOT/'examples/extended').glob('*.twn'):
   self.assertEqual(compile_source(f.read_text(encoding='utf-8')),old(f.read_text(encoding='utf-8')))
  for k,s in EXAMPLES.items():
   with self.subTest(k=k):compile_source(s)
if __name__=='__main__':unittest.main()
