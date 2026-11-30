"""Scroll font palette rows alongside native character rows; no glyph changes."""
import struct
from imenu_spacing_patch import Assembler, DELTA

ENTRY=0x192dd0
ORIGINAL=struct.pack('<II',0x27bdff80,0x00c8082a)


def helper_code(address):
    # Original ABI: font=a0, first column=a1, first row=a2,
    # last column=a3, last row=t0 (inclusive). RA/arguments remain untouched.
    a=Assembler();a.at(address)
    # Only automatic line overflow from the text writer. The public explicit
    # row-copy wrapper retains its original row-bound palette behavior.
    a.i(15,9,0,0x19);a.i(13,9,9,0x2cb8)
    a.branch(4,31,9,'automatic');a.i(15,9,0,0x19)
    a.i(13,9,9,0x2d74);a.branch(5,31,9,'original');a.emit(0)
    a.label('automatic')
    a.branch(1,5,0,'original');a.emit(0)  # bltz first column
    a.branch(1,6,0,'original');a.emit(0)
    a.r(0x2a,15,7,5);a.branch(5,15,0,'original');a.emit(0)
    a.r(0x2a,15,6,8);a.branch(4,15,0,'original');a.i(35,9,4,0x1074)
    a.branch(6,9,0,'original');a.emit(0)
    a.i(11,15,9,0x835);a.branch(4,15,0,'original');a.emit(0)
    a.i(11,15,8,0x834);a.branch(4,15,0,'original');a.emit(0)
    a.r(0x2a,15,7,9);a.branch(4,15,0,'original');a.i(35,15,4,0x1078)
    a.r(0x2a,15,8,15);a.branch(4,15,0,'original');a.emit(0)
    # All visited cells must fit the fixed 0x834-byte palette plane.
    a.i(9,15,8,1);a.r(0x18,15,9,15);a.i(11,15,15,0x835)
    a.branch(4,15,0,'original');a.move(10,6)
    a.label('row')
    a.r(0x18,11,10,9);a.r(0x21,11,11,5)
    a.i(9,11,11,0x834);a.r(0x21,11,11,4)
    a.r(0x21,12,11,9);a.r(0x23,13,7,5);a.i(9,13,13,1)
    a.label('column')
    a.i(36,14,12,0);a.i(40,14,11,0)
    a.i(9,12,12,1);a.i(9,11,11,1);a.i(9,13,13,-1)
    a.branch(7,13,0,'column');a.emit(0)
    a.i(9,10,10,1);a.r(0x2a,15,10,8)
    a.branch(5,15,0,'row');a.emit(0)
    a.label('original')
    a.emit(0x27bdff80);a.emit(0x00c8082a)
    a.jump(ENTRY+8);a.emit(0)
    a.resolve()
    return b''.join(struct.pack('<I',a.blocks[pc]) for pc in range(address,a.pc,4))


def apply_scroll_patch(data,address):
    offset=ENTRY-DELTA
    if data[offset:offset+len(ORIGINAL)]!=ORIGINAL:
        raise ValueError('Unexpected native font scroll prologue')
    for caller in (0x192cb0,0x192d6c):
        if struct.unpack_from('<I',data,caller-DELTA)[0]!=(0x0c000000|(ENTRY>>2)):
            raise ValueError('Unexpected automatic line-scroll caller')
    patched=bytearray(data)
    new=struct.pack('<II',0x08000000|(address>>2),0)
    patched[offset:offset+len(new)]=new
    return bytes(patched),[dict(id='font_scroll_palette_rows',kind='engine_patch',offset=offset,capacity=len(new),old_hex=ORIGINAL.hex(),new_hex=new.hex())]
