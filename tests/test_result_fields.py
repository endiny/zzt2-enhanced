"""Result values must remain on their native single row after expansion."""
import re
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
import test_imenu_spacing_patch as native_renderer
import result_value_layout as result_layout
from news_mips import Machine,DELTA

class ResultFieldsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec,_=catalog.compile_current()
        cls.fields={int(e['id'].split('@')[1],16):e['target_en'] for e in spec['entries']
                    if e['file']=='GAMERESULT.BIN'}
        cls.names={e['id']:e['target_en'] for e in spec['executable_entries'] if e['id'].startswith('CHAR_')}
        cls.renderer=native_renderer.ImenuSpacingTests()
        native_renderer.ImenuSpacingTests.setUpClass()

    def test_compiler_keeps_all_fourteen_fields_on_one_line(self):
        offsets=list(range(0x4cb0,0x4d51,0x20))+list(range(0x4e30,0x4f11,0x20))
        self.assertEqual(len(offsets),14)
        for off in offsets:self.assertNotIn('\n',self.fields[off],hex(off))

    def test_actual_native_ascii_advance_fits_names_and_numeric_extremes(self):
        expansions=[]
        for n in range(1,7):
            last=self.names[f'CHAR_{n-1:03d}.surname'];first=self.names[f'CHAR_{n-1:03d}.given']
            text=self.fields[0x4cb0+(n-1)*0x20]
            expansions.append(text.replace(f'[PIL,{n}]',last).replace(f'[PIF,{n}]',first))
        for off in range(0x4e30,0x4f11,0x20):
            expansions.append(self.fields[off].replace('[V0]','99999999').replace('[V1]','59').replace('[V2]','59'))
        expansions.append('MMMMMMMMM MMMMMMMM')
        for text in expansions:
            positions,_,_=self.renderer.print_text(text.encode(),name=b'FONT\\FONTALL.DAT',size=20,step=20)
            self.assertEqual(len(positions),len(text),text)
            self.assertEqual({y for _,x,y in positions},{0},text)
            self.assertTrue(all(x+20<=320 for _,x,y in positions),text)

    def test_result_numeric_copy_omits_added_spaces_at_all_nine_sites(self):
        original=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/GAMERESULT.BIN').read_bytes()
        patched,changes=result_layout.apply(original)
        for va in result_layout.LOOPS:
            m=Machine(self.renderer.original)
            m.mem.update({result_layout.BASE+i:v for i,v in enumerate(patched)})
            m.put_string(0x810000,b' 16');m.r[4]=0x810000;m.r[5]=0x820000;m.r[3]=32;m.r[2]=32
            m.run(va+4-DELTA,end=va+32-DELTA)
            self.assertEqual(bytes(m.read(0x820000+i,1) for i in range(3)),b' 16')
            self.assertEqual(m.r[5],0x820003)
        allowed={i for c in changes for i in range(c['offset'],c['offset']+4)}
        self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(original,patched))))

    def test_draw_trims_only_leading_padding(self):
        address=0x900000;code=result_layout.helper_code(address)
        for raw,expected in [(b'    16 km',b'16 km'),(b'  37 times',b'37 times'),
                             (b'Shinohara Kazuya',b'Shinohara Kazuya'),(b'   ',b'')]:
            m=Machine(self.renderer.original);m.mem.update({address+i:v for i,v in enumerate(code)})
            m.put_string(0x810000,raw);m.r[4]=0x810000;draw=[]
            m.hooks[0x32f100]=lambda m:draw.append(m.string(m.r[4]))
            m.run(address-DELTA)
            self.assertEqual(draw,[expected])

if __name__=='__main__':unittest.main()
