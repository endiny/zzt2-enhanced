"""Regression for the live captured stale uт? tail after a 42-byte clear."""
import struct,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import test_grid_pipeline as grid
from grid_clear_patch import START,END,DELTA

class ClearRussianRowsTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):grid.GridPipelineTests.setUpClass();cls.h=grid.GridPipelineTests()
 def test_reproduce_live_tail_then_clear_full_row_before_next_message(self):
  old='Зачем такая девушка подрабатывает?'
  new='Кто знает? Может, прихоть богатой\nдевочки.'
  baseline=bytearray(self.h.new);a=0x191ec0-DELTA
  baseline[a:a+8]=self.h.old[a:a+8]
  for data,fixed in ((bytes(baseline),False),(self.h.new,True)):
   m,f,c,w=self.h.create(new,data,cols=84,rows=2,size=24,step=25,origin=45)
   for i,b in enumerate(old.encode('cp932')):m.write(f+i,b,1)
   m.write(f+0x108c,41);m.write(f+0x109c,83)
   m.r[4]=f;m.run(0x191ec0-DELTA,limit=100000)
   self.h.control(m,c)
   lines=self.h.lines(m,f)
   expected=[s.encode('cp932') for s in new.split('\n')]
   if fixed:self.assertEqual(lines,expected)
   else:
    self.assertTrue(lines[0].startswith(expected[0]))
    self.assertNotEqual(lines[0],expected[0])
    self.assertTrue(lines[0].endswith(b'u\x84\x84?'),repr(lines[0]))
 def test_jp_ascii_and_partial_horizontal_clear_remain_stock(self):
  for text,left,right in (('日本語',0,41),('表を開く',0,41),('ABC def',0,41),('Русская строка',4,20)):
   results=[]
   for data in (self.h.old,self.h.new):
    m,f,c,w=self.h.create(text,data,cols=84,rows=2)
    raw=text.encode('cp932')
    for i,b in enumerate(raw):m.write(f+i,b,1)
    for off,v in ((0x1088,left),(0x108c,right),(0x1090,0),(0x1094,1)):m.write(f+off,v)
    m.r[4]=f;m.run(0x191ec0-DELTA,limit=100000)
    results.append(bytes(m.read(f+i,1) for i in range(0x10d4)))
   self.assertEqual(*results,text)
 def test_no_external_entries_into_compacted_rect_clear(self):
  d=self.h.old
  for off in range(0,len(d)-3,4):
   word=struct.unpack_from('<I',d,off)[0];pc=off+DELTA;op=word>>26
   if op in (2,3):target=(word&0x3ffffff)<<2
   elif op in (1,4,5,6,7):
    imm=word&65535;imm=imm if imm<32768 else imm-65536;target=pc+4+4*imm
   else:continue
   if START<target<END and not START<=pc<END:
    self.assertIn(pc,(0x192040,0x192048))
    replacement=struct.unpack_from('<I',self.h.new,pc-DELTA)[0]
    self.assertEqual((replacement&0x3ffffff)<<2,END)

if __name__=='__main__':unittest.main()
