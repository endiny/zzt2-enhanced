"""RU-only grid capacity and safe origin hooks in a compacted staging loop.

The eight-byte unrolled copier is routed to its existing scalar equivalent.
All actual grid writer, text-controller, charset and glyph-queue code stays.
"""
import hashlib,struct
from mips_asm import Assembler
DELTA=0xfef80
START,END=0x193948,0x193ba8
COLOR_START,COLOR_END=0x193e38,0x193fd8
# Whole source is checked by the top-level RU font patch; this owned region
# is also byte-guarded independently against the extracted stock executable.

def make_code():
 a=Assembler();a.at(START);a.jump(0x193ba8);a.emit(0)
 a.label('resize')
 # a0=font; reverse migration preserves every old byte/color on every row.
 a.i(35,8,4,0x1074);a.i(9,9,8,-1);a.i(11,9,9,84)
 a.branch(4,9,0,'invalid');a.i(35,9,4,0x1078)
 a.branch(6,9,0,'invalid');a.i(9,10,0,2100)
 a.r(0x1b,0,10,9);a.r(0x12,10,0)
 a.r(0x2b,11,10,8);a.branch(5,11,0,'invalid');a.i(11,11,10,85)
 a.branch(5,11,0,'capacity');a.emit(0);a.i(9,10,0,84)
 a.label('capacity')
 a.branch(4,8,10,'bounds');a.i(9,9,9,-1)
 a.label('row');a.r(0x18,11,9,8);a.r(0x21,11,11,4)
 a.r(0x18,12,9,10);a.r(0x21,12,12,4);a.i(9,13,10,-1)
 a.label('column');a.r(0x2a,14,13,8)
 a.branch(4,14,0,'blank');a.r(0x21,15,11,13)
 a.i(36,14,15,0);a.i(36,15,15,0x834);a.jump('store');a.emit(0)
 a.label('blank');a.move(14,0);a.move(15,0)
 a.label('store');a.r(0x21,2,12,13);a.i(40,14,2,0);a.i(40,15,2,0x834)
 a.i(9,13,13,-1);a.branch(1,13,1,'column');a.emit(0)
 a.i(9,9,9,-1);a.branch(1,9,1,'row');a.emit(0)
 a.i(43,10,4,0x1074)
 a.label('bounds');a.i(9,10,10,-1);a.i(43,10,4,0x108c);a.i(43,10,4,0x109c)
 a.r(8,0,31);a.i(9,2,0,1)
 a.label('invalid');a.r(8,0,31);a.move(2,0)
 a.label('prepare')
 # Called in the real controller's prologue. Its original stack owns +0x78:
 # this eight-byte gap after saved ra is unused by the stock controller.
 a.move(21,4);a.i(9,8,0,-1);a.i(43,8,29,0x78)
 a.branch(4,21,0,'prepare_end');a.i(15,8,0,0x71)
 a.i(35,8,8,-0x3220);a.branch(5,8,0,'prepare_end');a.emit(0)
 a.i(35,8,21,0xb8)
 a.branch(5,8,0,'staged');a.i(35,8,21,0x188)
 a.branch(5,8,0,'scan_start');a.i(35,9,21,0x180)
 a.r(0,8,0,9,1);a.r(0x21,8,8,9);a.r(0,8,0,8,2);a.r(0x21,8,8,21)
 a.jump('scan_start');a.i(35,8,8,0xc8)
 a.label('staged');a.i(35,8,21,0xb0);a.i(9,9,0,80);a.r(0x18,8,8,9)
 a.r(0x21,8,8,21);a.i(9,8,8,0x10)
 a.label('scan_start');a.branch(4,8,0,'prepare_end');a.i(9,9,0,512)
 a.label('scan');a.i(36,10,8,0);a.i(9,11,0,1)
 a.branch(4,10,0,'prepare_end');a.emit(0)
 a.branch(4,10,11,'prepare_end');a.i(9,11,0,0x84)
 a.branch(4,10,11,'found');a.i(9,8,8,1)
 # Skip the trail of every other CP932 pair, so a JP trail byte84 is not RU.
 a.i(11,11,10,0x81);a.branch(5,11,0,'next');a.i(11,11,10,0xa0)
 a.branch(5,11,0,'pair');a.i(11,11,10,0xe0)
 a.branch(5,11,0,'next');a.emit(0)
 a.label('pair');a.i(9,8,8,1)
 a.label('next');a.i(9,9,9,-1);a.branch(7,9,0,'scan');a.emit(0)
 a.jump('prepare_end');a.emit(0)
 a.label('found');a.i(35,4,21,4)
 a.branch(4,4,0,'prepare_end');a.move(25,31)
 a.jump('resize',True);a.emit(0);a.move(31,25)
 a.branch(4,2,0,'prepare_end');a.i(36,8,21,0x1d0)
 a.i(43,8,29,0x78);a.i(40,0,21,0x1d0)
 a.label('prepare_end');a.r(8,0,31);a.emit(0)
 a.label('restore')
 a.i(35,8,29,0x78);a.branch(1,8,0,'restored');a.emit(0)
 a.i(40,8,21,0x1d0)
 a.label('restored');a.i(55,31,29,0x70)
 a.jump(0x194358);a.emit(0)
 a.label('origin')
 # Preserve the stock lookup. Clamp only a RU row with an unsafe left origin.
 a.i(9,29,29,-16);a.i(63,31,29,0);a.jump(0x32f010,True);a.emit(0)
 a.jump('pair_colors',True);a.emit(0)
 a.i(43,14,29,0x88)
 a.branch(4,2,0,'origin_end');a.move(12,21)
 a.i(35,13,21,0x1074);a.i(35,14,21,0x10a0);a.r(0x18,14,14,13)
 a.r(0x21,12,12,14);a.i(35,14,21,0x1098);a.r(0x21,12,12,14);a.r(0x23,13,13,14)
 a.label('skip_space');a.i(36,14,12,0);a.i(9,15,0,32)
 a.branch(5,14,15,'first_ink');a.i(9,13,13,-1)
 a.branch(7,13,0,'skip_space');a.i(9,12,12,1)
 a.label('first_ink');a.i(9,15,0,0x84)
 a.branch(5,14,15,'origin_end');a.i(35,12,21,0x10c4)
 a.i(10,13,12,12);a.branch(4,13,0,'origin_end');a.i(9,12,0,12)
 a.i(43,12,21,0x10c4)
 a.label('origin_end');a.i(55,31,29,0);a.r(8,0,31);a.i(9,29,29,16)
 if a.pc>END:raise ValueError(('RU grid helpers overflow',hex(a.pc)))
 # Compact the controller's other unrolled copier into its scalar tail.
 origin_end=a.pc
 a.at(COLOR_START);a.jump(COLOR_END);a.emit(0)
 a.label('pair_colors');a.move(14,0)
 # Keep v0 (the window lookup result) and all saved registers intact.
 a.i(15,8,0,0x71);a.i(35,8,8,-0x3220)
 a.branch(5,8,0,'colors_return');a.i(35,9,21,0x1074)
 a.i(9,8,9,-1);a.i(11,8,8,84)
 a.branch(4,8,0,'colors_return');a.i(35,11,21,0x1078)
 a.branch(6,11,0,'colors_return');a.i(9,8,0,2100)
 a.r(0x1b,0,8,11);a.r(0x12,8,0);a.r(0x2b,8,8,9)
 a.branch(5,8,0,'colors_return');a.move(8,21)
 a.move(14,0);a.move(15,0)
 a.label('color_row');a.r(0x21,12,8,9)
 a.label('color_byte');a.r(0x2b,13,8,12)
 a.branch(4,13,0,'next_color_row');a.emit(0)
 a.i(36,10,8,0);a.i(9,8,8,1);a.i(9,13,0,0x84)
 a.branch(4,10,13,'ru_pair');a.i(11,13,10,0x81)
 a.branch(5,13,0,'color_byte');a.i(11,13,10,0xa0)
 a.branch(5,13,0,'skip_color_pair');a.i(11,13,10,0xe0)
 a.branch(5,13,0,'color_byte');a.emit(0)
 a.jump('skip_color_pair');a.emit(0)
 a.label('ru_pair');a.r(0x2b,13,8,12)
 a.branch(4,13,0,'next_color_row');a.emit(0)
 a.i(36,13,8,0x833);a.i(40,13,8,0x834)
 a.i(35,13,21,0x10a0);a.r(0x2a,13,15,13)
 a.branch(5,13,0,'skip_color_pair');a.i(35,13,21,0x10a4)
 a.r(0x2a,13,13,15);a.branch(5,13,0,'skip_color_pair');a.emit(0)
 a.i(9,14,0,1)
 a.label('skip_color_pair');a.jump('color_byte');a.i(9,8,8,1)
 a.label('next_color_row');a.move(8,12);a.i(9,11,11,-1);a.i(9,15,15,1)
 a.branch(7,11,0,'color_row');a.emit(0)
 a.label('viewport')
 # The event VM reapplies native JP-cell crop every frame, even after the
 # controller has stopped. Keep physical font-window clipping; remove the
 # incompatible byte crop for a visible RU row with zero horizontal scroll.
 a.branch(4,14,0,'colors_return');a.i(35,8,21,0x1098)
 a.branch(5,8,0,'colors_return');a.i(9,8,9,-1)
 a.i(43,8,21,0x109c)
 a.label('colors_return');a.r(8,0,31);a.emit(0)
 a.label('safe_pair')
 # Entered by J from the print loop, with trail loaded in its delay slot.
 # A NUL trail is the end of a malformed fragment, never the next text.
 a.branch(5,2,0,'valid_pair');a.r(0,4,0,4,8)
 a.jump(0x32f184);a.emit(0)
 a.label('valid_pair')
 a.r(0x25,4,4,2);a.jump(0x32f170);a.emit(0)
 a.label('print_fragment')
 # The renderer's unused sp+78 flag belongs to this invocation only.
 # Trim padding only from the last color run in a RU viewport. Otherwise
 # wide byte capacity makes spaces wrap the pen onto phantom extra rows.
 a.i(35,8,29,0x78);a.branch(4,8,0,'print_fragment_tail');a.i(35,9,21,0x109c)
 a.r(0x2a,9,9,20);a.branch(4,9,0,'print_fragment_tail');a.move(10,4)
 a.label('fragment_end');a.i(36,11,10,0)
 a.branch(4,11,0,'trim_padding');a.emit(0)
 a.jump('fragment_end');a.i(9,10,10,1)
 a.label('trim_padding');a.i(9,10,10,-1);a.r(0x2b,11,10,4)
 a.branch(5,11,0,'print_fragment_tail');a.emit(0)
 a.i(36,11,10,0);a.i(9,12,0,32)
 a.branch(5,11,12,'print_fragment_tail');a.emit(0)
 a.i(40,0,10,0);a.jump('trim_padding');a.emit(0)
 a.label('print_fragment_tail');a.jump(0x32f100);a.emit(0)
 if a.pc>COLOR_END:raise ValueError(('RU color helpers overflow',hex(a.pc)))
 a.resolve();return a,{'entries':a.labels,'code_end':origin_end,'extent':[START,END],'color_extent':[COLOR_START,COLOR_END],'color_end':a.pc}

def apply_grid_patch(data,original):
 a,info=make_code();result=bytearray(data)
 for start,end in ((START,END),(COLOR_START,COLOR_END)):
  assert data[start-DELTA:end-DELTA]==original[start-DELTA:end-DELTA]
  result[start-DELTA:end-DELTA]=b''.join(struct.pack('<I',a.blocks.get(pc,0)) for pc in range(start,end,4))
 for va,expected,word in [(0x191b18,0x0c0cbc40,3<<26|a.labels['print_fragment']>>2),(0x32f164,0x92020000,2<<26|a.labels['safe_pair']>>2),(0x32f168,0x00042200,0x92020000),(0x193cb4,0x0080a82d,3<<26|a.labels['prepare']>>2),(0x194350,0xdfbf0070,2<<26|a.labels['restore']>>2),(0x1919d0,0x0c0cbc04,3<<26|a.labels['origin']>>2)]:
  assert struct.unpack_from('<I',data,va-DELTA)[0]==expected,hex(va)
  struct.pack_into('<I',result,va-DELTA,word)
 return bytes(result),info
