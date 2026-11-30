"""Regression: real queued text -> staging -> grid -> glyph queue.

Only charset dispatch and depth/color setup are modeled API hooks. The
controller, scalar copier, grid writer, geometry setters and print execute.
"""
import json,math,random,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ru'),str(ROOT/'scripts'),str(Path(__file__).parent)]
from font_runtime_patch import apply_patch,DELTA
from grid_text_patch import START,END,COLOR_START,COLOR_END
from mips import Machine
class GridPipelineTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.old=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();cls.report=json.loads((ROOT/'build/ru/cyrillic-font/report.json').read_text(encoding='utf-8'))
  cls.new,cls.info=apply_patch(cls.old,cls.report);cls.tbl=(ROOT/'build/ru/cyrillic-font/FONTALL.TBL').read_bytes()
 def create(self,text,data=None,cols=36,rows=2,align=0,size=20,step=24,origin=-160):
  m=Machine(data or self.new);font,ctx,codec,w=0x850000,0x860000,0x870000,0x70c810
  m.write(m.r[28]-0x4884,codec);m.write(codec+8,0x880000)
  def charset(cpu):
   c=cpu.r[4]&255;cpu.r[2]=int(0x81<=c<=0x9f or 0xe0<=c<=0xfc)
  m.hooks[0x880000]=charset
  for off,v in {0x1074:cols,0x1078:rows,0x108c:cols-1,0x1094:rows-1,0x109c:cols-1,0x10a4:rows-1,0x1084:15,0x106c:1,0x1070:1,0x10ac:size,0x10b0:24,0x10b4:step,0x10b8:24,0x10c4:origin,0x10c8:60,0x10cc:128}.items():m.write(font+off,v)
  for i in range(cols*rows):m.write(font+i,32,1)
  for off,v in {0:2,4:font,0x194:1,0x184:1,0xc0:-1,0xc8:0x810000,0x1d0:align}.items():m.write(ctx+off,v)
  # Exact default event tuples from the stock choice setup table3e1420.
  for i,values in enumerate(((2,0,1,0),(2,0,0,0),(2,0,0,0))):
   for j,v in enumerate(values):m.write(ctx+0x1a4+i*8+j*2,v,2)
  m.put_string(0x810000,text.encode('cp932'));m.r[4]=ctx
  m.write(m.r[28]-0x3a78,w);m.write(0x70cde0,0);m.write(0x70cb90,0x820000);m.mem.update({0x820000+i:v for i,v in enumerate(self.tbl)})
  for off,v in {0x10:4096,0x14:1000,0x18:size,0x1c:24,0x20:step,0x24:24,0x30:1,0x4c:1}.items():m.write(w+off,v)
  m.write(m.r[28]-0x3a68,0);m.write(m.r[28]-0x3a70,1000);m.write(m.r[28]-0x3a64,0x830000)
  m.write(m.r[28]-0x6168,0x8140);m.write(m.r[28]-0x6170,0xffff)
  return m,font,ctx,w
 def control(self,m,ctx):m.r[4]=ctx;m.run(0x193ca0-DELTA,limit=300000)
 def lines(self,m,font):
  stride=m.read(font+0x1074,4);rows=m.read(font+0x1078,4)
  return [bytes(m.read(font+r*stride+i,1) for i in range(stride)).rstrip(b' \0') for r in range(rows)]
 def render(self,m,font):
  m.hooks[0x21a350]=lambda cpu:cpu.r.__setitem__(2,0)
  # Window selection is modeled; its public query and all font setters run.
  m.hooks[0x32fcc0]=lambda cpu:cpu.write(cpu.r[28]-0x3a78,0x70c810)
  m.r[4]=font;m.run(0x191940-DELTA,limit=300000)
  return [tuple(m.read(0x830000+i*48+off,2,off in (0x1e,0x20)) for off in (0x1c,0x1e,0x20,0x22,0x24)) for i in range(m.read(m.r[28]-0x3a68,4))]
 def test_reproduce_old_inventory_cut_and_new_full_rows(self):
  text='Надеть или снять одежду и\nдругое снаряжение.'
  old,font,ctx,w=self.create(text,self.old);self.control(old,ctx)
  self.assertTrue(self.lines(old,font)[0].startswith('Надеть или снять од'.encode('cp932')))
  self.assertNotEqual(self.lines(old,font),[s.encode('cp932') for s in text.split('\n')])
  m,font,ctx,w=self.create(text,origin=80);self.control(m,ctx)
  self.assertEqual(self.lines(m,font),[s.encode('cp932') for s in text.split('\n')])
  records=self.render(m,font)
  for row,line in enumerate(text.split('\n')):
   rr=[r for r in records if r[2]==60+row*24];self.assertGreaterEqual(len(rr),len(line));self.assertTrue(all(r[0]==1 for r in rr[len(line):]))
  self.assertEqual(sorted({r[2] for r in records}),[60,84])
 def test_choice_negative_origin_and_scaled_advance(self):
  text='Очень интересно.\nЗачем такая девушка подрабатывает?\nМ-м... Мне неинтересно.'
  m,font,ctx,w=self.create(text,cols=48,rows=3,align=2,size=20,step=24,origin=-160);self.control(m,ctx)
  self.assertEqual(self.lines(m,font),[s.encode('cp932') for s in text.split('\n')])
  self.assertEqual(m.read(ctx+0x1d0,1),2,'Restore alignment after the controller call')
  records=self.render(m,font)
  for row,line in enumerate(text.split('\n')):
   x=12;rr=[r for r in records if r[2]==60+row*24]
   self.assertTrue(all(r[0]==1 for r in rr[len(line):]))
   for index,c in enumerate(line):
    record=rr[index];self.assertEqual((record[1],record[2]),(x,60+row*24),(c,record))
    width=self.report['proposed_compact_metrics'].get(c)
    x+=math.ceil(width['advance']*20/24) if width else math.ceil(7*20/24) if c==' ' else 12
   self.assertLess(x,640)
 def test_original_jp_and_ascii_grid_behavior_stays_identical(self):
  for text in ('ABC def','日本語です\n次の行です','ABC 日本語かな','表を開く'):
   a,font,ctx,w=self.create(text,self.old,cols=36);b,_,_,_=self.create(text,cols=36)
   self.control(a,ctx);self.control(b,ctx)
   self.assertEqual(bytes(a.read(font+i,1) for i in range(0x10d4)),bytes(b.read(font+i,1) for i in range(0x10d4)),text)
   self.assertEqual(a.read(ctx+0x1d0,1),b.read(ctx+0x1d0,1))
 def test_reverse_migration_preserves_all_old_rows_and_colors(self):
  rng=random.Random(88)
  for cols,rows in ((1,1),(36,2),(64,25),(84,25),(50,30),(48,35)):
   m,font,ctx,w=self.create('Я',cols=cols,rows=rows);original={}
   for row in range(rows):
    for col in range(cols):
     a,b=rng.randrange(256),rng.randrange(19);m.write(font+row*cols+col,a,1);m.write(font+0x834+row*cols+col,b,1);original[row,col]=a,b
   m.r[4]=font;m.run(self.info['grid']['entries']['resize']-DELTA)
   self.assertEqual(m.r[2],1);self.assertEqual(m.read(font+0x1074,4),min(84,2100//rows))
   for row in range(rows):
    stride=min(84,2100//rows)
    for col in range(stride):
     self.assertEqual((m.read(font+row*stride+col,1),m.read(font+0x834+row*stride+col,1)),original.get((row,col),(0,0)))
 def test_unrolled_copy_replacement_equals_stock_for_lengths_0_to_80(self):
  for length in (0,1,2,8,9,16,40,79,80):
   results=[]
   for data in (self.old,self.new):
    m=Machine(data);ctx=0x860000;source=0x810000
    m.mem.update({source+i:(i*17+31)&255 for i in range(80)})
    m.write(ctx+12,15);m.r[16:20]=[length,0,source,ctx]
    m.run(0x193930-DELTA,0x193710-DELTA)
    results.append((bytes(m.read(ctx+i,1) for i in range(0xb0)),m.r[17:19]))
   self.assertEqual(*results,length)
 def test_russian_in_later_rows_and_typewriter_updates(self):
  text='Надеть или снять одежду и\nдругое снаряжение.'
  m,font,ctx,w=self.create(text,align=2,origin=80)
  m.write(ctx+0x198,1);m.write(ctx+0x19c,1)
  for _ in range(300):
   self.control(m,ctx)
   self.assertEqual(m.read(ctx+0x1d0,1),2)
   if m.read(ctx,1)==1:break
  self.assertEqual(self.lines(m,font),[s.encode('cp932') for s in text.split('\n')])
 def test_split_pair_colors_reproduces_triangle_and_previous_text_leak(self):
  samples=('Ты знаешь? Говорят, эта Фудзимия из','Зачем такая девушка подрабатывает?')
  bypass=bytearray(self.new);off=self.info['grid']['entries']['pair_colors']-DELTA
  struct.pack_into('<II',bypass,off,0x03e00008,0)
  struct.pack_into('<II',bypass,0x32f164-DELTA,0x92020000,0x00042200)
  for text in samples:
   raw=text.encode('cp932');expected=[]
   for char in text:
    from check_cyrillic_font import slot
    expected.append(struct.unpack_from('<H',self.tbl,2*(ord(char) if ord(char)<128 else slot(char)))[0])
   for boundary in range(1,len(raw)):
    for data,fixed in ((bytes(bypass),False),(self.new,True)):
     m,font,ctx,w=self.create(text,data,cols=48,origin=80)
     self.control(m,ctx);m.put_string(0x60b910,raw)
     for i in range(boundary,84):m.write(font+0x834+i,16,1)
     records=self.render(m,font);gids=[r[0] for r in records]
     if fixed:
      self.assertEqual(gids[:len(expected)],expected,(text,boundary))
      self.assertTrue(all(gid==1 for gid in gids[len(expected):]),(text,boundary,gids))
      self.assertEqual(self.lines(m,font)[0],raw)
     elif boundary==45 and text==samples[0]:
      self.assertIn(243,gids,'Split CP932 pair maps to the triangle glyph')
      self.assertNotEqual(gids[:len(expected)],expected)
 def test_event_viewport_after_completed_print_reproduces_then_preserves_text(self):
  baseline=bytearray(self.new);off=self.info['grid']['entries']['viewport']-DELTA
  struct.pack_into('<II',baseline,off,0x03e00008,0)
  samples=(('Ты знаешь? Говорят, эта Фудзимия из\nочень богатой семьи.',22,'Ты знаешь? Говорят, эта Ф'),('Зачем такая девушка подрабатывает?',25,'Зачем такая девушка подраб'))
  from check_cyrillic_font import slot
  for text,cols,old_prefix in samples:
   for data,fixed in ((bytes(baseline),False),(self.new,True)):
    m,font,ctx,w=self.create(text,data,cols=84,origin=80)
    self.control(m,ctx);self.assertEqual(m.read(ctx,1),1)
    raw=[line.encode('cp932') for line in text.split('\n')]
    raw+= [b'']*(2-len(raw))
    self.assertEqual(self.lines(m,font),raw)
    full=self.render(m,font)
    # Actual stock event crop setter. Controller is already idle and will
    # not run its widening prologue again when the choice window appears.
    for frame in range(4):
     m.r[4:9]=[font,0,0,cols,2];m.run(0x1921c0-DELTA)
     self.assertEqual(m.read(font+0x109c,4),cols*2-1)
     m.write(m.r[28]-0x3a68,0);records=self.render(m,font)
     self.assertEqual(self.lines(m,font),raw,'The source stays complete')
     line=text.split('\n')[0] if fixed else old_prefix
     expected=[struct.unpack_from('<H',self.tbl,2*(ord(c) if ord(c)<128 else slot(c)))[0] for c in line]
     gids=[r[0] for r in records if r[2]==60]
     self.assertEqual(gids[:len(expected)],expected,(text,fixed,frame))
     self.assertTrue(all(gid==1 for gid in gids[len(expected):]),(text,fixed,frame,gids))
 def test_hidden_russian_row_does_not_expand_japanese_viewport(self):
  m,font,ctx,w=self.create('日本語',cols=84,rows=25,origin=80);self.control(m,ctx)
  for i,b in enumerate('Я'.encode('cp932')):m.write(font+24*84+i,b,1)
  m.r[4:9]=[font,0,0,22,2];m.run(0x1921c0-DELTA)
  self.render(m,font);self.assertEqual(m.read(font+0x109c,4),43)
 def test_ru_viewport_retains_original_pixel_window_culling(self):
  text='Зачем такая девушка подрабатывает?'
  m,font,ctx,w=self.create(text,cols=84,origin=80);self.control(m,ctx)
  m.r[4:9]=[font,0,0,25,2];m.run(0x1921c0-DELTA)
  m.write(w+0x10,150);records=self.render(m,font)
  self.assertTrue(records)
  self.assertTrue(all(r[1]-80<150 for r in records))
  self.assertEqual(len(records),len(text),'Trailing grid spaces must not produce phantom rows')
  self.assertEqual(m.read(w+0x10,4),150)
 def test_ru_viewport_fix_preserves_japanese_and_horizontal_scroll(self):
  for text,left in (('日本語',0),('表を開く',0),('Зачем такая девушка подрабатывает?',1)):
   m,font,ctx,w=self.create(text,cols=84,origin=80);self.control(m,ctx)
   m.r[4:9]=[font,left,0,22,2];m.run(0x1921c0-DELTA)
   bounds=[m.read(font+o,4) for o in (0x1098,0x109c,0x10a0,0x10a4)]
   self.render(m,font)
   self.assertEqual([m.read(font+o,4) for o in (0x1098,0x109c,0x10a0,0x10a4)],bounds)
 def test_all_probe_dialogues_with_reused_scratch_and_split_colors(self):
  entries=json.loads((ROOT/'translation/ru/font_probe.json').read_text(encoding='utf-8'))['entries'][:8]
  scratch={}
  for entry in entries:
   text=entry['target_ru'];m,font,ctx,w=self.create(text,cols=48,origin=80)
   m.mem.update(scratch);m.write(ctx+0x198,1);m.write(ctx+0x19c,1)
   for _ in range(500):
    self.control(m,ctx)
    if m.read(ctx,1)==1:break
   for row,line in enumerate(text.split('\n')):
    for i in range(49,84):m.write(font+0x834+row*84+i,16,1)
   records=self.render(m,font)
   from check_cyrillic_font import slot
   for row,line in enumerate(text.split('\n')):
    expected=[struct.unpack_from('<H',self.tbl,2*(ord(c) if ord(c)<128 else slot(c)))[0] for c in line]
    gids=[r[0] for r in records if r[2]==60+row*24]
    self.assertEqual(gids[:len(expected)],expected,entry['id'])
    self.assertTrue(all(gid==1 for gid in gids[len(expected):]),entry['id'])
   scratch={address:m.read(address,1) for address in range(0x60b910,0x60b990)}
 def test_controller_unrolled_copy_replacement_matches_stock(self):
  for length in (0,1,2,8,9,16,40,79,80):
   results=[]
   for data in (self.old,self.new):
    m=Machine(data);ctx=0x860000
    m.mem.update({ctx+0x10+i:(i*17+31)&255 for i in range(80)})
    m.r[21]=ctx;m.r[17]=length
    m.run(0x193e20-DELTA,0x194028-DELTA)
    results.append((bytes(m.read(m.r[29]+0x8c+i,1) for i in range(length)),m.read(ctx+0xbc,4)))
   self.assertEqual(*results,length)
 def test_no_external_entries_into_replaced_unrolled_loop(self):
  for off in range(0,len(self.old)-3,4):
   word=struct.unpack_from('<I',self.old,off)[0];pc=off+DELTA;op=word>>26
   if op in (2,3):target=(word&0x3ffffff)<<2
   elif op in (1,4,5,6,7):
    imm=word&65535;imm=imm if imm<32768 else imm-65536;target=pc+4+4*imm
   else:continue
   for start,end in ((START,END),(COLOR_START,COLOR_END)):
    if start<target<end and not start<=pc<end:self.fail(f'External entry {pc:x}->{target:x}')
if __name__=='__main__':unittest.main()
