"""Clear the entire requested RU row, including bytes beyond the native crop."""
import struct
from mips_asm import Assembler
DELTA=0xfef80
START,END=0x191f18,0x191ff8

def make_code():
 a=Assembler();a.at(START);a.jump(END);a.emit(0)
 a.label('clear_ru')
 a.branch(4,4,0,'original_return');a.emit(0)
 a.i(15,8,0,0x71);a.i(35,8,8,-0x3220)
 a.branch(5,8,0,'stock_clear');a.i(35,8,4,0x1088)
 a.branch(5,8,0,'stock_clear');a.i(35,9,4,0x1074)
 a.i(9,8,9,-1);a.i(11,8,8,84)
 a.branch(4,8,0,'stock_clear');a.i(35,10,4,0x1078)
 a.branch(6,10,0,'stock_clear');a.i(9,8,0,2100)
 a.r(0x1b,0,8,10);a.r(0x12,8,0);a.r(0x2b,8,8,9)
 a.branch(5,8,0,'stock_clear');a.i(35,11,4,0x1090)
 a.branch(1,11,0,'stock_clear');a.i(35,12,4,0x1094)
 a.r(0x2a,8,12,10);a.branch(4,8,0,'stock_clear');a.emit(0)
 a.label('row');a.r(0x2a,8,12,11)
 a.branch(5,8,0,'stock_clear');a.r(0x18,13,11,9)
 a.r(0x21,13,13,4);a.r(0x21,14,13,9)
 a.label('scan');a.r(0x2b,8,13,14)
 a.branch(4,8,0,'next_row');a.emit(0)
 a.i(36,8,13,0);a.i(9,13,13,1);a.i(9,15,0,0x84)
 a.branch(4,8,15,'wide');a.i(11,15,8,0x81)
 a.branch(5,15,0,'scan');a.i(11,15,8,0xa0)
 a.branch(5,15,0,'pair');a.i(11,15,8,0xe0)
 a.branch(5,15,0,'scan');a.emit(0)
 a.label('pair');a.jump('scan');a.i(9,13,13,1)
 a.label('next_row');a.jump('row');a.i(9,11,11,1)
 a.label('wide');a.i(9,9,9,-1);a.i(43,9,4,0x108c)
 a.label('stock_clear');a.jump(0x191ec8);a.emit(0)
 a.label('original_return');a.jump(0x192050);a.emit(0)
 if a.pc>END:raise ValueError(('Clear helper overflow',hex(a.pc)))
 a.resolve();return a,{'entries':a.labels,'extent':[START,END],'code_end':a.pc}

def apply_grid_clear_patch(data,original):
 a,info=make_code();result=bytearray(data)
 assert data[START-DELTA:END-DELTA]==original[START-DELTA:END-DELTA]
 result[START-DELTA:END-DELTA]=b''.join(struct.pack('<I',a.blocks.get(va,0)) for va in range(START,END,4))
 site=0x191ec0-DELTA;assert data[site:site+8]==struct.pack('<II',0x10800063,0)
 struct.pack_into('<I',result,site,2<<26|a.labels['clear_ru']>>2)
 # Old overflow preflight branches, unreachable from the compacted entry,
 # must not retain targets into the newly owned helper.
 for va,expected in ((0x192040,0x11c0ffc7),(0x192048,0x1000ffbf)):
  assert struct.unpack_from('<I',data,va-DELTA)[0]==expected
  struct.pack_into('<I',result,va-DELTA,2<<26|END>>2)
 return bytes(result),info
