"""Review-only evidence: native header draw and A/B/C page selection."""
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from frontend_sprite_layout import apply
from news_mips import Machine,DELTA

BASE=0x735f80


class ButtonConfigurationReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/OPTION.BIN').read_bytes()
        cls.current,_=apply(cls.source)
        cls.elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()

    def machine(self,data):
        machine=Machine(self.elf)
        machine.mem.update({BASE+i:v for i,v in enumerate(data)})
        return machine

    def test_real_draw_helper_reproduces_clipping_and_candidate_fits(self):
        candidate=catalog.read(ROOT/'translation/reviews/button_configuration_title_candidate.json')
        data=bytearray(self.current);offset=candidate['record_offset']
        self.assertEqual(data[offset:offset+12],bytes.fromhex(candidate['old_hex']))
        for patch,expected_x in [(False,519),(True,362)]:
            if patch:data[offset:offset+12]=bytes.fromhex(candidate['new_hex'])
            m=self.machine(data);draws=[]
            def draw(m):
                item=m.r[4];descriptor=m.read(item+0x70,4)
                draws.append((m.read(item,2),m.read(item+2,2),m.read(descriptor+2,2),m.read(descriptor+4,2)))
            m.hooks[0x32de40]=draw
            m.r[4]=BASE+offset;m.r[5]=0;m.r[6]=0
            m.run(0x736d80-DELTA)
            self.assertEqual(draws,[(expected_x,21,266,30)])
            self.assertEqual(expected_x+266<=640,patch)

    def test_native_page_selector_uses_three_separate_right_panels(self):
        for setting,expected in enumerate([0x4fb0,0x4fbc,0x4fc8]):
            m=self.machine(self.current);selected=[]
            m.r[16]=0x810000
            m.hooks[0x22d030]=lambda m:m.r.__setitem__(2,setting)
            m.hooks[0x736d80]=lambda m:selected.append(m.r[4])
            m.run(0x737d74-DELTA,end=0x737da0-DELTA)
            self.assertEqual(selected,[BASE+expected])
            sprite,x,y=struct.unpack_from('<Ihh',self.source,expected)
            self.assertEqual((sprite,x,y),(38+setting,448,138))
            descriptor=0x3c60+sprite*16
            texture,w,h,_,u,v,ex,ey=struct.unpack_from('<8H',self.source,descriptor)
            self.assertEqual((texture,w,h,u,v,ex,ey),(29079,171,291,180*setting,0,180*setting+171,291))

    def test_review_translation_is_fuzzy_and_not_in_active_raster_recipe(self):
        index,_,rows=catalog.load()
        keys={k for k in rows if k.startswith('graphics/button_configuration_review::')}
        self.assertEqual(len(keys),35)
        self.assertTrue(all('fuzzy' in rows[k].flags for k in keys))
        active=catalog.read(ROOT/'translation/graphics/frontend-menus.json')
        self.assertFalse(keys & {line['unit'] for selections in active['archives'].values()
                                for selected in selections for line in selected['lines']})
        for key in keys:catalog.validate_graphic_binding(index['units'][key])


if __name__=='__main__':unittest.main()
