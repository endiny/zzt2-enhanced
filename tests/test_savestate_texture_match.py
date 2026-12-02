"""A transparent first tile must not prevent bounded VRAM texture matching."""
import struct
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from patch_map_savestate import patch_texture,pixel_address

class TextureMatchTests(unittest.TestCase):
    def test_blank_first_tile_and_nonzero_anchor_for_both_index_depths(self):
        for bits in (4,8):
            w,h=160,144;count=w*h
            values=[0 if x<32 and y<16 else (x*7+y*11)%(1<<bits) for y in range(h) for x in range(w)]
            def packed(v):return bytes(v) if bits==8 else bytes(v[i]|v[i+1]<<4 for i in range(0,len(v),2))
            header=bytearray(64);header[35]=4 if bits==4 else 5
            struct.pack_into('<HH',header,36,w,h);struct.pack_into('<I',header,24,len(packed(values)))
            old=bytes(header)+packed(values)+b'palette';changed=values[:];changed[20*w+40]^=3
            new=bytes(header)+packed(changed)+b'palette';ee=bytearray(17)+bytearray(old)
            gs=bytearray(4194813);struct.pack_into('<I',gs,0,9);base=425+0x20000
            for y in range(h):
                for x in range(w):
                    at=pixel_address(x,y,bits,2);v=values[y*w+x]
                    if bits==8:gs[base+at]=v
                    else:gs[base+at//2]|=v<<(4*(at%2))
            report=patch_texture(ee,gs,old,new,pages=2)
            self.assertEqual(report['gs_file_base'],hex(base));self.assertEqual(ee[17:],new)
            at=pixel_address(40,20,bits,2)
            value=gs[base+at] if bits==8 else gs[base+at//2]>>(4*(at%2))&15
            self.assertEqual(value,changed[20*w+40])

if __name__=='__main__':unittest.main()
