"""Guarded RU FIT advance, continuous grid fragments and news measurement.

Code stays in owned print/advance/news-helper bodies; original glyph queue,
CP932 lookup, public single-char entry and all setters remain in place.
"""
import hashlib,json,struct,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(1,str(ROOT/'scripts'))
from mips_asm import Assembler
DELTA=0xfef80
from news_support_patch import apply_news_layout_patch
from grid_text_patch import apply_grid_patch
from choice_measure_patch import apply_choice_measure_patch
from grid_clear_patch import apply_grid_clear_patch
SOURCE_SHA='e2d83e6dbb649d18f2d0bfb94eee8631f3c85d54796b4a3d9198259bd9ac7964'
MEASURE=0x186be0
# Frozen compact equivalents of the original traversal and advance. Their
# equivalence is checked against the original JP instructions in RU tests.
STOCK_PRINT=bytes.fromhex('e0ffbd271000bfff0000b07f2d80800088c5838f3000638c0100022419006214000000000000049216008010010010267100033ce0cd638c010002240d0062108000822c0b004014a100822c050060140000000003004014e000822c0500401400000000000002920022040025208200010010268cbc0c0c0000000049bc0c08000000001000bfdf0000b07b0800e0032000bd27')
STOCK_ADVANCE=bytes.fromhex('88c5838f2000658c7100083ce0cd088d010009240d0009110200092413000911800089281f00001500000000040020155fff89243f00292d1a002011000000004800698c170020154c00698c4c00698c1400201100000000c24f05002128a9004328050021bd0c0800000000a1a30934234889005e002a2d02004011210029252d20200180008928030020114c00698cf1ff201500000000949e898feeff8910000000003800688c04000015380060ac2800688c21400501280068ac2800688c1000698c214005012a402801340068ac050000112c00698c2400688c21400901280060ac2c0068ac0800e00300000000')
STOCK_STATE_OFFSET=164

def make_code(report):
 a=Assembler()
 # Compact original CP932 print loop still calls the original public wrapper.
 for i,(word,) in enumerate(struct.iter_unpack('<I',STOCK_PRINT)):a.blocks[0x32f100+i*4]=word
 a.at(0x32f100+len(STOCK_PRINT));a.label('enabled')
 a.i(35,3,28,-0x3a78)
 a.i(15,12,0,0x71);a.i(35,13,12,-0x3220)
 a.branch(5,13,0,'disabled');a.i(35,13,12,-0x3470)
 a.branch(4,13,0,'disabled');a.emit(0)
 a.i(37,13,13,0x668);a.i(9,12,0,3481)
 a.branch(5,13,12,'disabled');a.i(35,2,3,0x18)
 a.i(35,12,3,0x20);a.i(9,12,12,-1);a.i(11,12,12,64)
 a.branch(4,12,0,'disabled');a.i(9,13,2,-1)
 a.i(11,13,13,64);a.branch(4,13,0,'disabled');a.emit(0)
 a.r(8,0,31);a.emit(0)
 a.label('disabled');a.r(8,0,31);a.move(2,0)
 a.label('fragment')
 a.move(24,31);a.jump('enabled',True);a.emit(0);a.move(31,24)
 a.branch(4,2,0,'old_position');a.emit(0)
 a.branch(6,4,0,'old_position');a.i(35,12,3,0x24)
 a.r(0x18,12,5,12);a.i(35,13,3,0x2c)
 a.branch(5,12,13,'old_position');a.emit(0)
 a.r(8,0,31);a.emit(0)
 a.label('old_position');a.jump(0x32f5b0);a.emit(0)
 print_end=a.pc
 if print_end>0x32f230:raise ValueError(('print extent',hex(print_end)))
 # Width override enters the exact compact original state/wrap logic.
 a.at(0x32f3e0);a.label('advance')
 a.move(25,31);a.jump('enabled',True);a.emit(0)
 a.branch(4,2,0,'fallback');a.move(5,2)
 a.jump('metric',True);a.emit(0)
 a.branch(4,2,0,'fallback');a.move(5,2)
 a.move(31,25);a.jump('original_state');a.emit(0)
 a.label('fallback');a.move(31,25);a.jump('original_advance');a.emit(0)
 start=a.pc;a.label('original_advance');old_start=0x32f3e0;old_end=old_start+len(STOCK_ADVANCE);delta=start-old_start
 a.labels['original_state']=start+STOCK_STATE_OFFSET
 for (word,) in struct.iter_unpack('<I',STOCK_ADVANCE):
  op=word>>26
  if op in (2,3):
   target=(word&0x3ffffff)<<2
   if old_start<=target<old_end:word=op<<26|((target+delta)>>2)
  a.emit(word)
 # Shared metric(code, step): 0 means retain ordinary advance.
 a.label('metric')
 a.i(9,12,0,32);a.branch(4,4,12,'space');a.i(13,12,0,0x8440)
 a.r(0x23,12,4,12);a.i(11,13,12,82)
 a.branch(4,13,0,'no_metric');a.emit(0)
 a.address(2,'metrics');a.r(0x21,2,2,12);a.i(36,2,2,0)
 a.branch(4,2,0,'no_metric');a.emit(0)
 a.label('scale');a.r(0x18,12,2,5);a.i(9,12,12,23);a.i(9,13,0,24)
 a.r(0x1b,0,12,13);a.r(0x12,2,0)
 a.r(8,0,31);a.emit(0)
 a.label('space');a.i(9,2,0,7);a.jump('scale');a.emit(0)
 a.label('no_metric');a.r(8,0,31);a.move(2,0)
 advance_end=a.pc
 if advance_end>0x32f588:raise ValueError(('advance extent',hex(advance_end)))
 # Only two external callers of this helper; both use font units after the
 # already-tested common news centering patch. The old internal call vanishes.
 a.at(MEASURE);a.label('measure')
 a.i(9,5,0,21);a.jump('measure_common');a.emit(0)
 a.label('measure_window');a.i(35,5,28,-0x3a78);a.i(35,5,5,0x20)
 a.label('measure_common');a.i(9,29,29,-80);a.i(63,31,29,64)
 for reg,off in [(16,0),(17,16),(18,32),(19,48)]:a.i(31,reg,29,off)
 a.move(16,4);a.move(17,0);a.move(18,0);a.move(19,5)
 a.label('measure_loop');a.i(36,4,16,0)
 a.branch(4,4,0,'measure_end');a.i(9,16,16,1)
 a.i(9,12,0,10);a.branch(4,4,12,'newline');a.i(11,12,4,0x80)
 a.branch(5,12,0,'measure_char');a.i(11,12,4,0xa1)
 a.branch(5,12,0,'measure_pair');a.i(11,12,4,0xe0)
 a.branch(5,12,0,'measure_char');a.emit(0)
 a.label('measure_pair');a.i(36,12,16,0);a.r(0,4,0,4,8)
 a.r(0x25,4,4,12);a.i(9,16,16,1)
 a.label('measure_char');a.jump('metric',True);a.move(5,19)
 a.branch(5,2,0,'measure_add');a.i(11,12,4,256)
 a.move(2,19);a.branch(4,12,0,'measure_add');a.emit(0);a.r(2,2,0,19,1)
 a.label('measure_add');a.r(0x21,17,17,2);a.jump('measure_loop');a.emit(0)
 a.label('newline');a.r(0x2a,12,18,17);a.r(0xb,18,17,12)
 a.jump('measure_loop');a.move(17,0)
 a.label('measure_end');a.r(0x2a,12,18,17);a.r(0xb,18,17,12);a.move(2,18)
 for reg,off in [(16,0),(17,16),(18,32),(19,48)]:a.i(30,reg,29,off)
 a.i(55,31,29,64);a.r(8,0,31);a.i(9,29,29,80)
 measurement_end=a.pc
 a.label('metrics');table=bytearray(84)
 for c,m in report['proposed_compact_metrics'].items():table[int.from_bytes(c.encode('cp932'),'big')-0x8440]=m['advance']
 for (word,) in struct.iter_unpack('<I',table):a.emit(word)
 if a.pc>MEASURE+0x13c:raise ValueError(('measurement extent',hex(a.pc)))
 a.resolve()
 return a,{'print_end':print_end,'advance_end':advance_end,'measurement_end':measurement_end,'data_end':a.pc,'entries':a.labels}

def apply_patch(original,report):
 if hashlib.sha256(original).hexdigest()!=SOURCE_SHA:raise ValueError('Unexpected JP ELF')
 a,info=make_code(report);patched,_=apply_news_layout_patch(original);patched=bytearray(patched)
 for start,end in [(0x32f100,0x32f230),(0x32f3e0,0x32f588),(MEASURE,MEASURE+0x13c)]:
  patched[start-DELTA:end-DELTA]=b''.join(struct.pack('<I',a.blocks.get(va,0)) for va in range(start,end,4))
 # Original public single-char wrapper is retained; grid runs keep completed X.
 struct.pack_into('<I',patched,0x191b0c-DELTA,3<<26|a.labels['fragment']>>2)
 for off in (0x8700c,0x86f04):struct.pack_into('<I',patched,off,3<<26|MEASURE>>2)
 # Pin conversion length to the successful reader's actual return value.
 for va,expected,new in [(0x3301cc,0,0x0040a02d),(0x330288,0x0000a02d,0x0280102d),(0x33028c,0x8c63cb88,0x0000a02d),(0x330290,0x00431023,0)]:
  assert struct.unpack_from('<I',original,va-DELTA)[0]==expected,hex(va)
  struct.pack_into('<I',patched,va-DELTA,new)
 patched,grid_info=apply_grid_patch(patched,original);info['grid']=grid_info
 patched,choice_info=apply_choice_measure_patch(patched,original,a.labels['measure_common']);info['choice_measure']=choice_info
 patched,clear_info=apply_grid_clear_patch(patched,original);info['grid_clear']=clear_info
 assert len(patched)==len(original)
 info['runtime_verified']=False
 return bytes(patched),info
if __name__=='__main__':
 report=json.loads((ROOT/'build/ru/cyrillic-font/report.json').read_text(encoding='utf-8'))
 data=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes();new,info=apply_patch(data,report)
 out=ROOT/'build/ru/font-patch';out.mkdir(parents=True,exist_ok=True);(out/'SLPS_256.06').write_bytes(new)
 (ROOT/'analysis/ru/font/fit_patch.json').write_text(json.dumps(info,indent=2)+'\n')
 print({k:hex(v) for k,v in info.items() if isinstance(v,int) and not isinstance(v,bool)})
