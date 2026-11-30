"""RU native24 choice width, retaining stock parser for rows and dynamic markup.

Owns the cleared-grid eight-byte unroll; its scalar equivalent stays stock.
"""
import struct
from mips_asm import Assembler
DELTA=0xfef80
START,END=0x1920a8,0x192170

def make_code(measure):
 a=Assembler();a.at(START);a.jump(END);a.emit(0)
 a.label('choice_measure')
 a.i(9,29,29,-32);a.i(63,31,29,16);a.i(43,4,29,0);a.i(43,6,29,4)
 a.jump(0x193520,True);a.emit(0)
 a.i(35,8,29,4);a.move(11,0)
 a.label('scan');a.i(36,9,8,0)
 a.branch(4,9,0,'measured');a.i(9,10,0,91)
 a.branch(4,9,10,'return');a.i(11,10,9,0x80)
 a.branch(5,10,0,'next');a.i(9,10,0,0x84)
 a.branch(5,9,10,'return');a.i(9,8,8,1)
 a.i(9,11,0,1)
 a.label('next');a.jump('scan');a.i(9,8,8,1)
 a.label('measured');a.branch(4,11,0,'return');a.i(35,4,29,4)
 a.jump(measure,True);a.i(9,5,0,24)
 a.i(9,8,0,24);a.i(9,2,2,23);a.r(0x1b,0,2,8);a.r(0x12,2,0)
 a.i(35,8,29,0);a.i(43,2,8,0)
 a.label('return');a.i(55,31,29,16);a.r(8,0,31);a.i(9,29,29,32)
 if a.pc>END:raise ValueError(('Choice helper overflow',hex(a.pc)))
 a.resolve();return a,{'entries':a.labels,'extent':[START,END],'code_end':a.pc,'width_unit':'ceil(native24_pixels / 24)','fallback':'stock for non-RU, JP or dynamic markup'}

def apply_choice_measure_patch(data,original,measure):
 a,info=make_code(measure);result=bytearray(data)
 assert data[START-DELTA:END-DELTA]==original[START-DELTA:END-DELTA]
 result[START-DELTA:END-DELTA]=b''.join(struct.pack('<I',a.blocks.get(va,0)) for va in range(START,END,4))
 site=0x1d3244-DELTA
 assert struct.unpack_from('<I',data,site)[0]==0x0c064d48
 struct.pack_into('<I',result,site,3<<26|a.labels['choice_measure']>>2)
 return bytes(result),info
