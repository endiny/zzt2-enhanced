"""Result values must remain on their native single row after expansion."""
import re
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
import test_imenu_spacing_patch as native_renderer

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

if __name__=='__main__':unittest.main()
