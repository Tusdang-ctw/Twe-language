import sys,pathlib,unittest,json
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from twe import compile_source,Diagnostic
from normalize import normalize
from structured import convert
P='game "Demo"\nworld 2d [12,10]\n'
class Authoring(unittest.TestCase):
 def test_canonical_unchanged(self):
  for f in (ROOT/'bench/reference').glob('*.twn'):
   src=f.read_text(encoding='utf-8');out,changes=normalize(src)
   self.assertEqual(compile_source(src),compile_source(out),str(f))
 def test_aliases_and_whitespace(self):
  src=P+'var value = 0\nactor a:\n    position: [1, 2]\n    color: blue\n    controller: player\non key Q:\n    value += 1\n'
  out,changes=normalize(src);ir=compile_source(out)
  self.assertEqual(ir['actors']['a']['move'],'player')
  self.assertEqual(ir['actors']['a']['color'],'#0000ff')
  self.assertEqual(ir['rules'][0]['event'],['press','KeyQ'])
  self.assertEqual(len(normalize(out)[1]),0)
  self.assertTrue(changes)
 def test_separate_guards(self):
  src=P+'var n = 1\non tick\n  when n == 1\n    win\n  when n == 2\n    lose\n'
  out,_=normalize(src);ir=compile_source(out)
  self.assertEqual(len(ir['rules']),2)
 def test_unknown_still_rejected(self):
  for src in ['actor a\n  nonexistent: 1','on tick\n  teleport hero','var a = 1\non tick\n  set a = unknown','actor a\n  move: player\nactor a\n  at: [1,2]']:
   with self.subTest(src=src),self.assertRaises(Diagnostic):compile_source(normalize(P+src)[0])
 def test_structured_transport(self):
  raw=json.dumps(dict(game='Demo',mode='2d',world=[12,10],vars=[dict(name='n',value=0)],actors=[],hud=['Count {n}'],rules=[dict(event='press Enter',do=['set n = n + 1'])]))
  ir=compile_source(convert(raw))
  self.assertEqual(ir['rules'][0]['event'],['press','Enter'])
 def test_structured_unknown_fields(self):
  raw=json.dumps(dict(game='Demo',mode='2d',world=[12,10],vars=[],actors=[dict(name='x',at=[0,0],unknown=5)],hud=[],rules=[]))
  with self.assertRaises(ValueError):convert(raw)
if __name__=='__main__':unittest.main()
