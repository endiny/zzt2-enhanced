"""Native two-row paging with the subtitle event tuples captured from EE RAM."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import test_grid_pipeline as grid
from mips import DELTA

class NativeSubtitlePagingTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):grid.GridPipelineTests.setUpClass();cls.h=grid.GridPipelineTests()
 def test_three_lines_wait_clear_and_resume_without_losing_text(self):
  text='Первая строка.\nВторая строка.\nТретья строка.'
  m,f,c,w=self.h.create(text,cols=84,rows=2,size=24,step=25,origin=45)
  m.write(c+8,1);m.write(c+0x198,1);m.write(c+0x19c,1)
  # Live subtitle ctx0x610D90: on LF / bottom LF / end marker.
  for i,values in enumerate(((2,0,1,2),(3,1,0,2),(3,0,0,2))):
   for j,v in enumerate(values):m.write(c+0x1a4+i*8+j*2,v,2)
  m.write(c+0x1c4,0x880100);m.write(c+0x1c8,0x880110)
  m.hooks[0x880100]=lambda cpu:None  # presentation callback only
  confirm=[False]
  m.hooks[0x880110]=lambda cpu:cpu.r.__setitem__(2,int(confirm[0]))
  def frame():m.r[4]=c;m.run(0x194380-DELTA,limit=300000)
  for _ in range(300):
   frame()
   if m.read(c,1)==3:break
  self.assertEqual(m.read(c,1),3)
  self.assertEqual(self.h.lines(m,f),[s.encode('cp932') for s in text.split('\n')[:2]])
  before=self.h.lines(m,f)
  for _ in range(5):frame()
  self.assertEqual(self.h.lines(m,f),before,'No input must hold the complete first page')
  confirm[0]=True;frame();confirm[0]=False
  for _ in range(300):
   frame()
   if m.read(c,1)==3:break
  self.assertEqual(self.h.lines(m,f),['Третья строка.'.encode('cp932'),b''])
  self.assertEqual(m.read(c,1),3)
  confirm[0]=True
  for _ in range(10):
   frame()
   if m.read(c,1)==1:break
  self.assertEqual(m.read(c,1),1)

if __name__=='__main__':unittest.main()
