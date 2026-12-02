"""Guarded result-only numeric spacing and single-column text positioning."""
import struct
from imenu_spacing_patch import Assembler

BASE=0x743b80
LOCAL_HELPER=0x747f20
CALLS=(0x74545c,0x74564c,0x745c18,0x745e60,0x74622c,0x74645c,0x74668c,
       0x746aa4,0x746c94,0x746e78,0x7470c0,0x7472b4,0x7474e4,0x747714,0x7478f8)
ORIGINS=((0x7452c4,88),(0x7454b4,128),(0x745a80,248),(0x745cc8,128),
         (0x746094,288),(0x7462c4,328),(0x7464f4,368),(0x74690c,112),
         (0x746afc,152),(0x746ce0,192),(0x746f28,152),(0x74711c,232),
         (0x74734c,272),(0x74757c,312),(0x747760,352))
LOOPS=(0x745c60,0x746274,0x7464a4,0x746ec0,0x7472fc,0x74752c,
       0x747db0,0x747e24,0x747eb0)

def helper_code(address):
    a=Assembler();a.at(address)
    a.label('trim');a.i(36,8,4,0);a.i(9,9,0,32)
    a.branch(5,8,9,'draw');a.emit(0)
    a.branch(4,0,0,'trim');a.i(9,4,4,1)
    a.label('draw');a.jump(0x32f100);a.emit(0);a.resolve()
    return b''.join(struct.pack('<I',a.blocks[p]) for p in sorted(a.blocks))

def apply(data,address=LOCAL_HELPER):
    result=bytearray(data);patches=[]
    def word(va,old,new):
        off=va-BASE;a=struct.pack('<I',old);b=struct.pack('<I',new)
        if result[off:off+4]!=a:raise ValueError('Result layout guard differs: '+hex(va))
        result[off:off+4]=b
        patches.append(dict(id=f'result_layout_{va:x}',offset=off,capacity=4,old_hex=a.hex(),new_hex=b.hex()))
    for va in CALLS:word(va,0x0c0cbc40,0x0c000000|address>>2)
    for va,y in ORIGINS:word(va,0x24060000|y,0x24060000|(y-2))
    for start in LOOPS:
        # Keep the native conversion and copy loop; omit only the inserted
        # space after every digit. Leading sprintf padding is trimmed at draw.
        word(start+16,0xa0a20001,0)
        word(start+20,0x24a50002,0x24a50001)
    code=helper_code(address)
    for i in range(0,len(code),4):word(address+i,0,struct.unpack_from('<I',code,i)[0])
    return bytes(result),patches
