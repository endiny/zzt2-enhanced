"""Execute patched RU instructions, original lookup/queue and conversion pairs."""
import hashlib,json,random,struct,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts/ru'),str(ROOT/'scripts'),str(Path(__file__).parent)]
from font_runtime_patch import apply_patch,DELTA,MEASURE
from check_cyrillic_font import LETTERS,slot
from mips import Machine
class RuntimeFontTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
  cls.report=json.loads((ROOT/'build/ru/cyrillic-font/report.json').read_text(encoding='utf-8'))
  cls.patched,cls.info=apply_patch(cls.original,cls.report)
  cls.table=(ROOT/'build/ru/cyrillic-font/FONTALL.TBL').read_bytes()
 def machine(self,data=None,step=24,mode=0,extended=True):
  m=Machine(data or self.patched);w=0x800000
  m.write(m.r[28]-0x3a78,w);m.write(0x70cde0,mode)
  tbl=self.table if extended else (ROOT/'extracted/jp/archives/ROOT/FONT/FONTALL.TBL').read_bytes()
  m.mem.update({0x820000+i:v for i,v in enumerate(tbl)});m.write(0x70cb90,0x820000)
  for off,v in {0x10:10000,0x14:1000,0x18:step,0x1c:24,0x20:step,0x24:24,0x30:1,0x48:0,0x4c:1}.items():m.write(w+off,v)
  m.write(m.r[28]-0x3a68,0);m.write(m.r[28]-0x3a70,1000);m.write(m.r[28]-0x3a64,0x830000)
  m.write(m.r[28]-0x6168,0x8140);m.write(m.r[28]-0x6170,0xffff)
  return m,w
 def width(self,c,step):
  if c in LETTERS:return (self.report['proposed_compact_metrics'][c]['advance']*step+23)//24
  if c==' ':return (7*step+23)//24
  return step//2 if ord(c)<128 or 0xff61<=ord(c)<=0xff9f else step
 def queue(self,text,step=24):
  m,w=self.machine(step=step);m.put_string(0x810000,text.encode('cp932'));m.r[4]=0x810000;m.run(0x32f100-DELTA)
  records=[tuple(m.read(0x830000+i*48+off,2) for off in (0x1c,0x1e,0x20,0x22,0x24)) for i in range(m.read(m.r[28]-0x3a68,4))]
  return records,m,w
 def test_all_cyrillic_cp932_lookup_actual_original_code(self):
  m,w=self.machine()
  for i,c in enumerate(LETTERS):
   m.r[4]=int.from_bytes(c.encode('cp932'),'big');m.run(0x331c00-DELTA)
   self.assertEqual(m.r[2],3481+i,c)
 def test_real_print_queue_advance_and_lf_at_21_and_24(self):
  for step in (21,24):
   text='Ёжик, йод, дождь и щука.\nДверь заперта. EN 日本語'
   rows,m,w=self.queue(text,step);expected=[];x=y=0
   for c in text:
    if c=='\n':x=0;y+=24;continue
    index=ord(c) if ord(c)<128 else slot(c)
    gid=struct.unpack_from('<H',self.table,index*2)[0]
    expected.append((gid,x,y,step,24));x+=self.width(c,step)
   self.assertEqual(rows,expected)
 def test_print_stops_at_nul_trail_without_reading_old_tail(self):
  for lead in (0x82,0x84,0xe0):
   m,w=self.machine();prefix='Да'.encode('cp932')
   m.put_string(0x810000,prefix+bytes([lead,0])+b'OLD TEXT')
   m.r[4]=0x810000;m.run(0x32f100-DELTA)
   self.assertEqual(m.read(m.r[28]-0x3a68,4),2)
   self.assertEqual(m.read(w+0x28,4),sum(self.width(c,24) for c in 'Да'))
 def test_advance_matches_original_outside_ru_override(self):
  rng=random.Random(312);cases=[ord('A'),ord('m'),0x82a4,0x8140,0xa1,0xdf,-1]
  for i in range(250):
   mode=rng.randrange(4);step=rng.choice((21,24));code=rng.choice(cases)
   old,w=self.machine(self.original,step,mode);new,_=self.machine(step=step,mode=mode)
   for off,v in {0x28:rng.randrange(600),0x2c:24,0x38:rng.randrange(2),0x48:rng.randrange(2),0x4c:rng.randrange(2)}.items():old.write(w+off,v);new.write(w+off,v)
   for m in (old,new):m.r[4]=code;m.run(0x32f3e0-DELTA)
   self.assertEqual({i:v for i,v in old.mem.items() if w<=i<w+0x58},{i:v for i,v in new.mem.items() if w<=i<w+0x58})
 def test_advance_disabled_with_original_font_table(self):
  for c in LETTERS+' ':
   old,w=self.machine(self.original,extended=False);new,_=self.machine(extended=False)
   for m in (old,new):m.r[4]=int.from_bytes(c.encode('cp932'),'big');m.run(0x32f3e0-DELTA)
   self.assertEqual(old.read(w+0x28,4),new.read(w+0x28,4))
 def test_news_measurement_matches_actual_advance_at_21(self):
  for text in ['','Ёжик, йод.','Дождь\nДверь заперта.','EN 日本語 ｶﾅ','ЩЩЩЩЩ\nЁё Йй\n','a\nb\nc\nd\ne\nf\nдлиннее']:
   m,w=self.machine(step=21);m.put_string(0x810000,text.encode('cp932'));m.r[4]=0x810000;m.run(MEASURE-DELTA)
   self.assertEqual(m.r[2],max((sum(self.width(c,21) for c in line) for line in text.split('\n')),default=0),text)
 def test_fragment_continuity_and_row_reset(self):
  m,w=self.machine();fragment=self.info['entries']['fragment']
  for col,row,text in [(0,0,'Дверь '),(12,0,'заперта.'),(0,1,'Ёжик '),(10,1,'и щука.')]:
   m.r[4:6]=[col,row];m.run(fragment-DELTA);m.put_string(0x810000,text.encode('cp932'));m.r[4]=0x810000;m.run(0x32f100-DELTA)
  expected,_,_=self.queue('Дверь заперта.\nЁжик и щука.')
  actual=[tuple(m.read(0x830000+i*48+off,2) for off in (0x1c,0x1e,0x20,0x22,0x24)) for i in range(m.read(m.r[28]-0x3a68,4))]
  self.assertEqual(actual,expected)
 def test_conversion_count_is_file_size_not_arena_end(self):
  for count in (3481,3547,3548):
   for arena_slack in (0,512,65536):
    m,w=self.machine();m.r[20]=32+count*144;m.r[2]=0x900000+32+count*144+arena_slack;m.r[17]=144
    m.run(0x330288-DELTA,0x3302c8-DELTA)
    self.assertEqual(m.r[16],(count+1)//2);self.assertEqual(m.r[20],0)
 def test_original_pair_conversion_first_middle_last_exact(self):
  data=(ROOT/'build/ru/cyrillic-font/FONTALL.DAT').read_bytes()+bytes(144)
  for pair in (0,1740,1741,1773):
   m,w=self.machine();base=0x850000;start=pair*288;raw=data[32+start:32+start+288]
   m.mem.update({base+start+i:v for i,v in enumerate(raw)})
   m.write(0x70cb8c,base);m.r[17]=144;m.r[19]=pair*2;m.r[18]=pair*2+1;m.r[20]=0;m.r[16]=1;m.r[22]=288
   def memcpy(cpu):
    dest,src,size=cpu.r[4:7];block=bytes(cpu.read(src+i,1) for i in range(size))
    for i,v in enumerate(block):cpu.write(dest+i,v,1)
    cpu.r[2]=dest
   m.hooks[0x2e29f0]=memcpy
   m.run(0x3302d4-DELTA,0x330408-DELTA)
   expected=bytearray()
   for a,b in zip(raw[144:],raw[:144]):expected.extend(((b&3)|((a&3)<<2)|((b&12)<<2)|((a&12)<<4),((b&48)>>4)|((a&48)>>2)|((b&192)>>2)|(a&192)))
   actual=bytes(m.read(base+start+i,1) for i in range(288));self.assertEqual(actual,expected,(pair,[(i,a,b) for i,(a,b) in enumerate(zip(actual,expected)) if a!=b][:10],m.r[4:7],m.r[17:23]))
 def test_original_grid_color_runs_with_cyrillic(self):
  m,w=self.machine();font=0x850000;stride=96
  for off,v in {0x1074:stride,0x1098:0,0x109c:stride-1,0x10a0:0,0x10a4:1}.items():m.write(font+off,v)
  for row,text in enumerate(['Дверь заперта.','Ёжик и щука.']):
   raw=text.encode('cp932')
   for col in range(stride):
    m.write(font+row*stride+col,raw[col] if col<len(raw) else 0,1)
    m.write(font+0x834+row*stride+col,15 if col<6 else 17,1)
  m.r[21],m.r[22]=font,128;m.run(0x1919f0-DELTA,0x191ac8-DELTA)
  actual=[tuple(m.read(0x830000+i*48+off,2) for off in (0x1c,0x1e,0x20,0x22,0x24)) for i in range(m.read(m.r[28]-0x3a68,4))]
  expected,_,_=self.queue('Дверь заперта.\nЁжик и щука.')
  self.assertEqual(actual,expected)
 def test_no_external_direct_entry_into_replaced_bodies(self):
  spans=[(0x32f100,0x32f230),(0x32f3e0,0x32f588),(MEASURE,MEASURE+0x13c)]
  for offset in range(0,len(self.original)-3,4):
   word=struct.unpack_from('<I',self.original,offset)[0];pc=offset+DELTA;op=word>>26
   if op in (2,3):target=(word&0x3ffffff)<<2
   elif op in (1,4,5,6,7):
    imm=word&65535;imm=imm if imm<32768 else imm-65536;target=pc+4+imm*4
   else:continue
   for start,end in spans:
    if start<target<end and not start<=pc<end:self.fail(f'External entry {pc:x} -> {target:x}')
 def test_entire_loader_with_runtime_dat_and_bounded_reads(self):
  from build_font_probe import runtime_dat
  dat=runtime_dat((ROOT/'build/ru/cyrillic-font/FONTALL.DAT').read_bytes())
  table=self.table;heap=[0xa00000];allocations=[];reads=[];font_range=[]
  class LoaderMachine(Machine):
   def __init__(self,data):super().__init__(data);self.code_cache={}
   def read(self,address,size,signed_value=False):
    if font_range and font_range[1]<=address<font_range[1]+512:raise AssertionError(f'Font overread at {address:x}')
    if DELTA<=address<DELTA+len(self.data) and address not in self.mem:
     key=(address,size,signed_value)
     if key not in self.code_cache:self.code_cache[key]=int.from_bytes(self.data[address-DELTA:address-DELTA+size],'little',signed=signed_value)
     return self.code_cache[key]
    return super().read(address,size,signed_value)
  m=LoaderMachine(self.patched)
  def allocate(align,size):
   address=(heap[0]+align-1)//align*align;heap[0]=address+size;allocations.append((address,size));return address
  def resource(cpu):
   name=cpu.string(cpu.r[4]).decode('ascii').replace('\\','/');raw={'FONT/FONTALL.DAT':dat,'FONT/FONTALL.TBL':table}[name]
   address=allocate(64,len(raw));cpu.mem.update({address+i:v for i,v in enumerate(raw)});cpu.write(cpu.r[5],address);cpu.r[2]=len(raw);reads.append((name,address,len(raw)))
   if name.endswith('.DAT'):font_range[:]=[address,address+len(raw)]
  def alloc(cpu):cpu.r[2]=allocate(cpu.r[4],cpu.r[5])
  def memcpy(cpu):
   dest,src,size=cpu.r[4:7];block=bytes(cpu.read(src+i,1) for i in range(size));cpu.mem.update({dest+i:v for i,v in enumerate(block)});cpu.r[2]=dest
  def strncpy(cpu):
   raw=cpu.string(cpu.r[5])[:cpu.r[6]];cpu.mem.update({cpu.r[4]+i:v for i,v in enumerate(raw+b'\0')});cpu.r[2]=cpu.r[4]
  def noop(cpu):cpu.r[2]=1
  m.hooks.update({0x2c93d0:resource,0x2c5840:noop,0x2d0290:alloc,0x2d01d0:lambda cpu:cpu.r.__setitem__(2,0),0x2d01f0:lambda cpu:cpu.r.__setitem__(2,heap[0]),0x330ad0:noop,0x32f680:noop,0x331de0:noop,0x2e53e8:strncpy,0x2e29f0:memcpy})
  m.put_string(0x910000,b'FONT\\FONTALL.DAT');m.put_string(0x910100,b'FONT\\FONTALL.TBL');m.r[4:6]=[0x910000,0x910100]
  m.run(0x3300f0-DELTA,limit=15000000)
  self.assertEqual(m.r[2],1);self.assertEqual(len(reads),2)
  expected=bytearray(dat[:32])
  for pair in range(1774):
   raw=dat[32+pair*288:32+(pair+1)*288]
   for a,b in zip(raw[144:],raw[:144]):expected.extend(((b&3)|((a&3)<<2)|((b&12)<<2)|((a&12)<<4),((b&48)>>4)|((a&48)>>2)|((b&192)>>2)|(a&192)))
  base=reads[0][1];self.assertEqual(bytes(m.read(base+i,1) for i in range(len(dat))),expected)
  tbl=reads[1][1];self.assertEqual(bytes(m.read(tbl+i,1) for i in range(len(table))),table)
  self.assertEqual(m.read(0x70cb88,4),base);self.assertEqual(m.read(0x70cb90,4),tbl)
 def test_actual_mcmenu_copy_center_position_and_print_all_boot_rows(self):
  from build_font_probe import prepare
  parts=prepare();overlay=parts[3]['OVERLAY/DISC/MCMENU.BIN'];elf=parts[4];spec=parts[-1]
  for e in spec['entries']:
   if e['file']!='MCMENU.BIN':continue
   m,w=self.machine(elf);m.write(w+8,104);m.write(w+12,64);m.write(w+0x10,432);m.write(w+0x14,168)
   m.mem.update({0x735f80+i:v for i,v in enumerate(overlay)})
   ptr=struct.unpack_from('<I',overlay,e['pointer_offsets'][0])[0]
   m.r[16:21]=[24,24,ptr,0,216]
   m.hooks[0x32fd30]=lambda cpu:None
   m.run(0x735f80+0x1770-DELTA,0x735f80+0x17e8-DELTA)
   actual=[tuple(m.read(0x830000+i*48+off,2) for off in (0x1c,0x1e,0x20,0x22,0x24)) for i in range(m.read(m.r[28]-0x3a68,4))]
   expected=[]
   for row,line in enumerate(e['target_ru'].split('\n')):
    x=104+216-sum(self.width(c,24) for c in line)//2
    for c in line:
     idx=ord(c) if ord(c)<128 else slot(c);gid=struct.unpack_from('<H',self.table,idx*2)[0]
     expected.append((gid,x,64+row*24,24,24));x+=self.width(c,24)
   self.assertEqual(actual,expected,e['id'])
 def test_guard_rejects_different_executable(self):
  bad=bytearray(self.original);bad[0x230180]^=1
  with self.assertRaises(ValueError):apply_patch(bad,self.report)
if __name__=='__main__':unittest.main()
