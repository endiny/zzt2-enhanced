"""Native cooked-name lookup and exhaustive placement of the TMN catalog."""
import struct
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from build_chapter1 import pointer_patch
from global_text_bank import build_bank,BANK_VA
from news_mips import Machine,DELTA
from patch_tmn_savestate import render


class CookingAndTmnTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec,_=catalog.compile_current();cls.entries=spec['entries']+spec['executable_entries']
        cls.original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()

    def test_native_cooked_name_getter_for_every_recipe(self):
        entries=[e for e in self.entries if e['kind']=='cooked_dish_name']
        self.assertEqual(len(entries),66)
        self.assertEqual({r for e in entries for r in e['pointer_offsets']},set(range(0x344720,0x344828,4)))
        bank,addresses=build_bank(self.entries)
        patched,_=pointer_patch(self.original,entries,addresses,True)
        expected={ref:e['target_en'].encode('ascii') for e in entries for ref in e['pointer_offsets']}
        m=Machine(patched);m.mem.update({BANK_VA+i:c for i,c in enumerate(bank)})
        seen=set()
        for recipe in range(66):
            m.r[4]=recipe;m.run(0x337110-DELTA)
            index=self.original[0x344830+recipe*12+8];seen.add(index)
            self.assertEqual(m.string(m.r[2]),expected[0x344720+index*4])
        self.assertEqual(seen,set(range(66)))
        self.assertEqual(expected[0x344810],b'Curry')
        self.assertTrue(all(len(text)+1<=32 for text in expected.values()))
        for bad in [-1,66]:
            m.r[4]=bad;m.run(0x337110-DELTA);self.assertEqual(m.r[2],0)

    def test_every_tmn_record_has_two_visible_word_wrapped_rows(self):
        entries=[e for e in self.entries if e['kind']=='tmn_news']
        self.assertEqual(len(entries),170)
        self.assertEqual({r for e in entries for r in e['pointer_offsets']},set(range(0x334fa4,0x3364e4,32)))
        ram=bytes(DELTA)+self.original
        for entry in entries:
            text=entry['target_en'];lines=text.split('\n')
            self.assertLessEqual(len(lines),2);self.assertLessEqual(max(map(len,lines)),28)
            positions=render(ram,text)
            self.assertEqual(bytes(c for c,x,y in positions),text.replace('\n','').encode('ascii'))
            self.assertTrue(all(x>=0 and x+21<=300 and 0<=y<42 for c,x,y in positions))


if __name__=='__main__':unittest.main()
