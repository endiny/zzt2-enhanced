"""Bind ITEM_0202 to the real two-row IMENU consumer and test scaled output."""
import struct
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from catalog_items import read_items
from news_mips import Machine,DELTA
import test_imenu_scaled_spacing as scaled

class ToyLightLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.elf=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.overlay=(ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/IMENU.BIN').read_bytes()
        cls.item=next(r for r in read_items('jp') if r['item_id']==202)
        spec,_=catalog.compile_current()
        cls.description=next(e['target_en'] for e in spec['executable_entries'] if e['id']=='ITEM_0202.description')

    def machine(self):
        m=Machine(self.elf);m.mem.update({0x716280+i:b for i,b in enumerate(self.overlay)})
        return m

    def test_native_consumer_fetches_the_exact_item_description(self):
        m=self.machine();obj=0x800000
        m.write(0x6165c0+202*4,self.item['record_offset']+DELTA+8)
        m.write(obj+0x88,202);m.r[20]=obj
        m.run(0x71b0e4-DELTA,end=0x71b0f8-DELTA)
        self.assertEqual(m.r[19],self.item['description']['offset']+DELTA)

    def test_inventory_constructor_uses_native_two_row_profile(self):
        m=self.machine();instance=0x800000;m.write(instance+0x14,202,2);m.r[16]=instance
        m.hooks[0x2d2bb0]=lambda m:m.r.__setitem__(2,0x810000)
        for target in (0x2d2da0,0x1d0990,0x733a90):m.hooks[target]=lambda m:None
        calls=[]
        def create(m):calls.append(m.r[4:7]);m.r[2]=7
        m.hooks[0x1d0f30]=create
        m.run(0x71f4bc-DELTA,end=0x71f4d0-DELTA)
        self.assertEqual(calls,[[6,1,4]])
        pointer=struct.unpack_from('<I',self.elf,0x2e1560+6*16)[0]-DELTA
        values=struct.unpack_from('<8i',self.elf,pointer+0x44)
        self.assertEqual(values[:7],(1,18,2,20,20,20,26))

    def test_all_description_glyphs_reach_exactly_two_rows_with_margin(self):
        scaled.ScaledSpacingTests.setUpClass();runner=scaled.ScaledSpacingTests()
        driver=runner.driver(size=20,step=20);factory=driver.machine
        def bounded(data,**kwargs):
            m,w=factory(data,**kwargs);m.write(w+0x10,360);m.write(w+0x14,52)
            m.write(w+0x1c,20);m.write(w+0x24,26);return m,w
        driver.machine=bounded
        positions,_,_=driver.print_text(self.description.encode('ascii'))
        self.assertEqual(len(self.description.splitlines()),2)
        self.assertEqual(len(positions),len(self.description.replace('\n','')))
        self.assertEqual({y for _,x,y in positions},{0,26})
        self.assertTrue(all(x+20<=352 and y+20<=52 for _,x,y in positions))

if __name__=='__main__':unittest.main()
