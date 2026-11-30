"""Actual resident helper code, pointer preservation and macro/layout guards."""
import json,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ru'),str(ROOT/'scripts'),str(Path(__file__).parent)]
import test_grid_pipeline as grid
from build_chapter1 import prepare,compile_entries
from resident_text_bank import BANK_VA,DELTA
from ru_layout import measure,wrap,document,LayoutError


class ChapterBankTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  grid.GridPipelineTests.setUpClass();cls.grid=grid.GridPipelineTests()
  cls.manifest,cls.disc,cls.members,cls.resources,cls.elf,cls.fat,cls.appended,cls.root_size,cls.spec=prepare()
  cls.helpers=cls.spec['resident_helpers']['entries'];cls.segment=cls.spec['resident_segment']
  cls.metrics=cls.grid.report['proposed_compact_metrics']
  cls.texts={r['id']:r['target_ru'] for r in __import__('build_font_probe').ru_records()}
 def machine(self,text='Я'):
  m,f,c,w=self.grid.create(text,self.elf,cols=50,rows=30,size=24,step=24)
  start=self.segment['bank_file_offset'];bank=self.elf[start:]
  m.mem.update({BANK_VA+i:b for i,b in enumerate(bank)})
  # The bank legitimately occupies the old test fixture's dummy codec area.
  m.write(m.r[28]-0x4884,0x890000);m.write(0x890008,0x8a0000)
  m.hooks[0x8a0000]=m.hooks[0x880000]
  def copy(cpu):
   raw=cpu.string(cpu.r[5]);cpu.put_string(cpu.r[4],raw);cpu.r[2]=cpu.r[4]
  m.hooks[0x2e4e30]=copy
  def strcmp(cpu):
   a,b=cpu.string(cpu.r[4]),cpu.string(cpu.r[5]);cpu.r[2]=(a>b)-(a<b)
  m.hooks[0x2e4ce8]=strcmp
  m.hooks[0x2e58d8]=lambda cpu:cpu.r.__setitem__(2,ord(chr(cpu.r[4]&255).upper()))
  m.hooks[0x2df828]=lambda cpu:cpu.r.__setitem__(2,int(cpu.string(cpu.r[4]).decode('ascii')))
  return m
 def choice(self,text):
  m=self.machine();m.put_string(BANK_VA,text.encode('cp932'))
  m.r[4:8]=[0x811000,0,BANK_VA,0]
  m.run(self.helpers['choice_entry']-DELTA,limit=400000)
  return m.read(0x811000,4),m.read(0x811004,4)
 def test_weighted_parser_plain_and_multiline(self):
  for text in ('Очень интересно.','Зачем такая девушка подрабатывает?','М-м... Мне неинтересно.','Первый ответ\nВторой ряд','○ Да!','ABC'):
   expected=max(measure(s,self.metrics)[0] for s in text.split('\n'))
   self.assertEqual(self.choice(text),((expected+23)//24,text.count('\n')+1),text)
 def test_timed_subtitles_never_rely_on_a_third_row(self):
  for e in self.spec['entries']:
   if e['kind']=='message':self.assertLessEqual(len(e['target_ru'].split('\n')),2,e['id'])
  intro=next(e for e in self.spec['entries'] if e['id']=='MES_01_00_00_005_EVE')
  self.assertIn('защиту от бедствий',intro['target_ru'])
  # Production controller with a two-row font must contain the final noun
  # before an automatic scene transition overwrites the previous message.
  m,f,c,w=self.grid.create(intro['target_ru'],cols=84,rows=2,size=24,step=25,origin=45)
  self.grid.control(m,c)
  self.assertEqual(self.grid.lines(m,f),[s.encode('cp932') for s in intro['target_ru'].split('\n')])
 def test_mild_font_preserves_metrics_boxes_and_other_font(self):
  from build_cyrillic_font import decode,bbox,LETTERS
  base=(ROOT/'build/ru/cyrillic-font/FONTALL.DAT').read_bytes()
  candidate=(ROOT/'build/ru/subtitle-weight/FONTALL.DAT').read_bytes()
  self.assertTrue(candidate!=base,'Weight candidate must differ from accepted glyphs');self.assertTrue(candidate[:501296]==base[:501296])
  for i,c in enumerate(LETTERS):
   off=32+(3481+i)*144
   a,b=decode(base[off:off+144]),decode(candidate[off:off+144])
   self.assertEqual(bbox(a),bbox(b),c)
   self.assertTrue(all(y>=x for ra,rb in zip(a,b) for x,y in zip(ra,rb)),c)
  imenu=__import__('build_font_probe').runtime_dat((ROOT/'build/ru/cyrillic-font/FONT_IMENU.DAT').read_bytes())
  self.assertEqual(self.resources['FONT/FONT_IMENU.DAT'],imenu)
 def test_every_addressed_choice_uses_pixel_width_with_safe_bounds(self):
  for e in self.spec['entries']:
   if not e['is_choice']:continue
   text=e['target_ru'];expected=max(measure(s,self.metrics)[0] for s in text.split('\n'))
   width,rows=self.choice(text)
   self.assertEqual((width,rows),((expected+23)//24,text.count('\n')+1),e['id'])
   self.assertLessEqual(width,22);self.assertLessEqual(rows,6)
   self.assertTrue(all(len(s.encode('cp932'))<70 for s in text.split('\n')))
 def test_memory_card_aliases_keep_the_seven_row_window_profile(self):
  included=[e for e in self.spec['entries'] if e['file']=='MCMENU.BIN']
  held=[e for e in self.spec['held_entries'] if e['file']=='MCMENU.BIN']
  self.assertEqual(len(included),40)
  self.assertEqual({e['id'] for e in held},{'MCMENU_CARD_28','MCMENU_CARD_29'})
  self.assertTrue(all(e['kind']=='memory_card' and e['layout_profile']=='memory_card_396_7rows' for e in included))
  for e in included:
   self.assertLessEqual(len(e['target_ru'].split('\n')),7)
   self.assertTrue(all(measure(line,self.metrics)[0]<=396 for line in e['target_ru'].split('\n')))
  first=next(e for e in included if e['id']=='MCMENU_CARD_00')
  self.assertEqual(first['ru_source_ids'],[1827,1868])
  self.assertIn('Идёт проверка карты памяти',first['target_ru'])
  self.assertIn('\n\nНе выключайте',first['target_ru'])
 def test_resident_memory_card_strings_reach_native_center_and_print(self):
  from check_cyrillic_font import slot
  overlay=self.resources['OVERLAY/DISC/MCMENU.BIN'];tested=[]
  for e in self.spec['entries']:
   if e['file']!='MCMENU.BIN' or '<' in e['target_ru']:continue
   m=self.machine();w=0x70c810
   for off,value in {8:104,12:64,0x10:432,0x14:168,0x48:0}.items():m.write(w+off,value)
   m.mem.update({0x735f80+i:v for i,v in enumerate(overlay)})
   ptr=struct.unpack_from('<I',overlay,e['pointer_offsets'][0])[0]
   m.r[16:21]=[24,24,ptr,0,216];m.hooks[0x32fd30]=lambda cpu:None
   m.run(0x735f80+0x1770-DELTA,0x735f80+0x17e8-DELTA)
   actual=[tuple(m.read(0x830000+i*48+off,2) for off in (0x1c,0x1e,0x20)) for i in range(m.read(m.r[28]-0x3a68,4))]
   expected=[]
   for row,line in enumerate(e['target_ru'].split('\n')):
    x=104+216-measure(line,self.metrics)[0]//2
    for c in line:
     index=ord(c) if ord(c)<128 else slot(c);gid=struct.unpack_from('<H',self.grid.tbl,index*2)[0]
     expected.append((gid,x,64+row*24));x+=measure(c,self.metrics)[0]
   self.assertEqual(actual,expected,e['id']);tested.append(e['id'])
  self.assertIn('MCMENU_CARD_00',tested)
 def test_color_commands_keep_rows_and_do_not_add_width(self):
  for text,plain in (('[C,1]Да.[C,15]','Да.'),('Нет.\n[C,2]Очень интересно.','Нет.\nОчень интересно.')):
   self.assertEqual(self.choice(text),self.choice(plain))
 def test_exact_name_copy_preserves_unknown_and_source(self):
  for source,target in [('藤宮','Фудзимия'),('春香','Харука'),('篠原','Синохара'),('星野','星野'),('PLAYER','PLAYER')]:
   m=self.machine();src=0x810000;dest=0x812000;m.put_string(src,source.encode('cp932'))
   m.write(src+32,0x12345678);m.write(dest+128,0x12345678)
   m.r[4:6]=[dest,src];m.run(self.helpers['name_copy']-DELTA)
   self.assertEqual(m.string(dest),target.encode('cp932'))
   self.assertEqual(m.string(src),source.encode('cp932'));self.assertEqual(m.read(src+32,4),0x12345678);self.assertEqual(m.read(dest+128,4),0x12345678)
 def test_real_pil_getter_prefers_runtime_record_and_formats_ru(self):
  m=self.machine();record=0x813000;name=0x814000;fmt=0x815000
  m.write(0x637a20,record);m.write(record+8,name);m.write(record+12,name+16)
  m.put_string(name,'藤宮'.encode('cp932'));m.put_string(name+16,'春香'.encode('cp932'))
  for mode,expected in ((1,'Фудзимия'),(0,'Харука')):
   m.write(fmt+0x30,1);m.r[4:7]=[fmt,fmt,mode]
   m.run(0x195060-DELTA,limit=300000)
   self.assertEqual(m.string(fmt+0xf8),expected.encode('cp932'))
  self.assertEqual(m.string(name),'藤宮'.encode('cp932'))
 def test_dynamic_name_choice_width(self):
  m=self.machine();m.write(0x637a20,0x813000);m.write(0x813008,0x814000);m.put_string(0x814000,'藤宮'.encode('cp932'))
  text='Это [PIL,1]?';m.put_string(BANK_VA,text.encode('cp932'));m.r[4:8]=[0x811000,0,BANK_VA,0]
  m.run(self.helpers['choice_entry']-DELTA,limit=400000)
  expected=measure('Это Фудзимия?',self.metrics)[0]
  self.assertEqual((m.read(0x811000,4),m.read(0x811004,4)),((expected+23)//24,1))
 def test_segment_heap_and_bss_clear(self):
  ph=struct.unpack_from('<I',self.elf,28)[0]+128*32
  values=struct.unpack_from('<8I',self.elf,ph)
  self.assertEqual(values[2],BANK_VA);self.assertEqual(values[1],self.segment['bank_file_offset']);self.assertEqual(values[6],5)
  self.assertEqual(self.elf[0x100120-DELTA:0x10012c-DELTA],self.grid.old[0x100120-DELTA:0x10012c-DELTA])
  self.assertGreater(self.segment['heap_start'],self.spec['resident_helpers']['code_end']);self.assertLess(self.segment['heap_start'],0x1000000)
 def test_every_pointer_and_original_jp_string(self):
  for e in self.spec['entries']:
   data=self.elf if e['file']=='SLPS_256.06' else self.resources[next(p for p in self.resources if Path(p).name==e['file'])]
   expected=e['expected_jp'].encode('cp932')+b'\0'
   self.assertEqual(data[e['offset']:e['offset']+len(expected)],expected)
   for ref in e['pointer_offsets']:self.assertEqual(struct.unpack_from('<I',data,ref)[0],e['new_address'])
   off=self.segment['bank_file_offset']+e['new_address']-BANK_VA;encoded=e['target_ru'].encode('cp932')+b'\0'
   self.assertEqual(self.elf[off:off+len(encoded)],encoded)
 def test_guarded_font_and_engine_integration(self):
  for name in ('FONTALL','FONT_IMENU'):
   self.assertEqual(self.resources[f'FONT/{name}.DAT'][:501296],(ROOT/f'extracted/jp/archives/ROOT/FONT/{name}.DAT').read_bytes())
  # All accepted code except the deliberately superseded choice entry survives.
  accepted=self.grid.new
  for lo,hi in ((0x32f100,0x32f230),(0x32f3e0,0x32f588),(0x191f18,0x191ff8),(0x193948,0x193ba8)):
   self.assertEqual(self.elf[lo-DELTA:hi-DELTA],accepted[lo-DELTA:hi-DELTA])
 def test_content_and_expanded_byte_limits(self):
  for e in self.spec['entries']:
   original=self.texts[e['ru_source_ids'][0]]
   self.assertEqual(original.split(),e['target_ru'].replace('<p>','\n').split())
   if e['kind']=='document':
    self.assertTrue(all(len(p.encode('cp932'))+1<=400 for p in e['target_ru'].split('<p>')))
  with self.assertRaises(LayoutError):wrap('А'*100,self.metrics,528,2,69)
 def test_real_document_page_count_and_copy_buffer(self):
  for e in self.spec['entries']:
   if e['kind']!='document':continue
   record=e['pointer_offsets'][0]-4+DELTA
   m=self.machine();m.r[4]=record;m.run(0x208b80-DELTA,limit=2000000)
   count=m.r[2];pages=e['target_ru'].split('<p>')
   self.assertEqual(count,len(pages),e['id'])
   actual=[]
   for page in range(count):
    m=self.machine();m.write(0x800000,0x810000);m.write(0x800004,0x820000)
    m.write(0x820000+419,0x12345678);m.r[4:7]=[0x800000,record,page]
    m.run(0x208840-DELTA,limit=2000000)
    raw=m.string(0x820000);self.assertLessEqual(len(raw)+1,419)
    self.assertEqual(m.read(0x820000+419,4),0x12345678)
    actual.append(raw.decode('cp932'))
   # Native stripping may omit angle headers; none of these RU documents use them.
   self.assertEqual(' '.join(actual).split(),e['target_ru'].replace('<p>','\n').split(),e['id'])

if __name__=='__main__':unittest.main()
