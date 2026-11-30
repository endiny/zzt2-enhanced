"""Actual choice setup, measured native cells and captured 50x30 font profile."""
import json,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ru'),str(ROOT/'scripts'),str(Path(__file__).parent)]
import test_grid_pipeline as grid
from choice_measure_patch import START,END
from choice_support_patch import apply_choice_color_patch
from font_runtime_patch import DELTA

class ChoiceLayoutTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  grid.GridPipelineTests.setUpClass();cls.helper=grid.GridPipelineTests()
  cls.new=apply_choice_color_patch(cls.helper.new)[0]
 def measure(self,text,data=None):
  h=self.helper;m,font,ctx,w=h.create(text,data or self.new,cols=50,rows=30,size=24,step=24)
  m.r[4:8]=[0x811000,0,0x810000,0]
  entry=0x193520 if data is not None else h.info['choice_measure']['entries']['choice_measure']
  m.run(entry-DELTA,limit=300000)
  return (m.read(0x811000,4),m.read(0x811004,4))
 def test_measured_ru_widths_and_stock_rows(self):
  for text,expected in [('Очень интересно.',9),('Зачем такая девушка подрабатывает?',18),('М-м... Мне неинтересно.',13)]:
   self.assertEqual(self.measure(text),(expected,1))
  self.assertEqual(self.measure('Очень интересно.\nМ-м... Мне неинтересно.'),(13,2))
 def test_ascii_jp_and_mixed_jp_keep_original_measurement(self):
  for text in ('', 'Very interesting.', 'Why is a girl like her working here?', '日本語です', '表を開く', 'Русский 日本語'):
   self.assertEqual(self.measure(text),self.measure(text,self.helper.old),text)
 def test_live_50_by_30_profile_preserves_all_three_full_options(self):
  text='Очень интересно.\nЗачем такая девушка подрабатывает?\nМ-м... Мне неинтересно.'
  h=self.helper;m,f,c,w=h.create(text,self.new,cols=50,rows=30,origin=176,size=24,step=24)
  h.control(m,c)
  self.assertEqual(m.read(f+0x1074,4),70)
  self.assertEqual(h.lines(m,f)[:3],[x.encode('cp932') for x in text.split('\n')])
  self.assertTrue(all(not x for x in h.lines(m,f)[3:]))
  m.r[4:9]=[f,0,0,18,3];m.run(0x1921c0-DELTA)
  q=h.render(m,f)
  from check_cyrillic_font import slot
  for row,line in enumerate(text.split('\n')):
   expected=[struct.unpack_from('<H',h.tbl,2*(ord(c) if ord(c)<128 else slot(c)))[0] for c in line]
   self.assertEqual([v[0] for v in q if v[2]==60+row*24],expected)
  self.assertEqual(m.read(f+0x109c,4),69)
 def test_markup_falls_back_to_original_parser_output(self):
  h=self.helper;m,f,c,w=h.create('Очень [C,1] интересно.',self.new,cols=50,rows=30)
  def parser(cpu):cpu.write(cpu.r[4],99);cpu.write(cpu.r[4]+4,3)
  m.hooks[0x193520]=parser
  m.r[4:8]=[0x811000,0,0x810000,0]
  m.run(h.info['choice_measure']['entries']['choice_measure']-DELTA)
  self.assertEqual((m.read(0x811000,4),m.read(0x811004,4)),(99,3))
 def test_scalar_clear_equivalent_for_actual_and_other_valid_profiles(self):
  for cols,rows in ((1,1),(8,4),(9,2),(50,30),(70,30),(84,25)):
   blocks=[]
   for data in (self.helper.old,self.new):
    m,f,c,w=self.helper.create('Я',data,cols=cols,rows=rows)
    for i in range(2100):m.write(f+i,17,1);m.write(f+0x834+i,19,1)
    m.r[4]=f;m.run(0x192060-DELTA,limit=100000)
    blocks.append(bytes(m.read(f+i,1) for i in range(0x10d4)))
   self.assertEqual(*blocks,(cols,rows))
 def test_no_external_entries_into_compacted_clear(self):
  d=self.helper.old
  for off in range(0,len(d)-3,4):
   word=struct.unpack_from('<I',d,off)[0];pc=off+DELTA;op=word>>26
   if op in (2,3):target=(word&0x3ffffff)<<2
   elif op in (1,4,5,6,7):
    imm=word&65535;imm=imm if imm<32768 else imm-65536;target=pc+4+4*imm
   else:continue
   if START<target<END and not START<=pc<END:self.fail(f'External entry {pc:x}->{target:x}')

if __name__=='__main__':unittest.main()
