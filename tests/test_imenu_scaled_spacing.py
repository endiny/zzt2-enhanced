"""Run actual scaled helpers/lookup/queue, including sizes outside native24."""
import math
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import test_imenu_spacing_patch as native
from imenu_spacing_patch import apply_imenu_spacing_patch, make_code, scaled_helper_code, metric_table
from audit_imenu_spacing import glyphs

HELPER=0x880000


class ScaledSpacingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        native.ImenuSpacingTests.setUpClass()
        cls.original=native.ImenuSpacingTests.original
        cls.patched,_=apply_imenu_spacing_patch(cls.original,HELPER)
        cls.helper=scaled_helper_code(HELPER)

    def driver(self,**config):
        d=native.ImenuSpacingTests('test_current_help_both_rows_have_no_ink_overlap')
        d.patched=self.patched;d.entries=make_code(HELPER)[1]['entries']
        original_factory=d.machine
        def factory(data,**kwargs):
            m,w=original_factory(data,**(config|kwargs))
            m.write(w+0x10,4096)  # Isolate metrics from deliberate right-edge wrapping.
            for i,value in enumerate(self.helper):m.write(HELPER+i,value,1)
            return m,w
        d.machine=factory
        return d

    def test_real_queue_positions_and_scaled_ink_across_sizes(self):
        table=metric_table();ink,_=glyphs('FONT_IMENU')
        for size in (12,16,18,20,21,22,24,28,32,48):
            d=self.driver(size=size,step=size)
            for text in (b'Equip or remove clothing and',b'other equipment.',b'Waiter Uniform',b"Waiter's Pants",b'mwMW'):
                positions,_,_=d.print_text(text)
                records=d.real_queue(text)
                self.assertEqual([(x,y) for _,x,y,_,_ in records],[(x,y) for _,x,y in positions])
                cursor=0;last_right=-1
                for code,x,y in positions:
                    self.assertEqual(x,cursor,(size,text,chr(code)))
                    if ink[chr(code)]:
                        left=min(gx for gx,_ in ink[chr(code)])
                        right=max(gx for gx,_ in ink[chr(code)])
                        self.assertGreaterEqual(x+math.floor(left*size/24),last_right)
                        last_right=x+math.ceil((right+1)*size/24)
                    index=code-32
                    metric=12+(table[index//2]>>(4*(index%2))&15)
                    cursor+=max(size//2,math.ceil(metric*size/24))

    def test_mode1_and_asymmetric_steps(self):
        for size,step,mode in ((20,24,0),(24,20,0),(20,20,1),(24,24,1)):
            d=self.driver(size=size,step=step,mode=mode)
            positions,_,_=d.print_text(b'mW')
            self.assertEqual(positions[1][1],max(step//2,math.ceil(20*size/24)))

    def test_actual_grid_color_fragments_and_repeated_rows_at_size20(self):
        d=self.driver(size=20,step=20)
        m,w=d.queue_machine()
        font,stride=0x850000,20
        for offset,value in {0x1074:stride,0x1098:0,0x109c:19,0x10a0:0,0x10a4:1}.items():
            m.write(font+offset,value)
        for row,text in enumerate((b'remove',b'equipment.')):
            for column in range(stride):
                m.write(font+row*stride+column,text[column] if column<len(text) else 0,1)
                m.write(font+0x834+row*stride+column,15 if column<3 else 17,1)
        expected=d.real_queue(b'remove\nequipment.')
        for _ in range(2):
            m.write(m.r[28]-0x3a68,0)
            m.r[21],m.r[22]=font,128
            m.run(0x1919f0-0xfef80,0x191ac8-0xfef80)
            self.assertEqual(d.records(m),expected)

    def test_other_fonts_and_invalid_dimensions_keep_legacy_positions(self):
        for config in (dict(name=b'FONT\\FONTALL.DAT',size=20,step=20),dict(size=0),dict(step=0),dict(size=129),dict(step=-2),dict(mode=2),dict(fullwidth=1),dict(halfwidth=0)):
            d=self.driver(**config)
            old,_,_=d.print_text(b'mwMW',data=self.original)
            new,_,_=d.print_text(b'mwMW')
            self.assertEqual(new,old,config)


if __name__=='__main__':unittest.main()
