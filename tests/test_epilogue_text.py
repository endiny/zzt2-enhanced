"""Spoiler-free structural and native-code checks for all ending variants."""
import re
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import en_catalog as catalog
from epilogue_text import apply, helper_code, audit_pages, wrap, expanded
from news_mips import Machine, DELTA


class EpilogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=(ROOT/'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.address=0x900000
        cls.patched,cls.patches=apply(cls.original,cls.address)

    def test_real_typewriter_hook_handles_ascii_sjis_and_halfwidth(self):
        for raw,code,length in [(b'A\0',65,1),(b'Z\0',90,1),(b'\x82\xa0\0',0x82a0,2),
                                (b'\xb1\0',0xb1,1),(b'\xe0\x40\0',0xe040,2)]:
            m=Machine(self.patched)
            m.mem.update({self.address+i:c for i,c in enumerate(helper_code(self.address))})
            m.mem.update({0x810000+i:c for i,c in enumerate(raw)})
            m.r[16]=7;m.r[17]=0x810000;before=m.r[29];codes=[]
            m.hooks[0x32f230]=lambda cpu:codes.append(cpu.r[4])
            m.run(0x348848-DELTA,end=0x348860-DELTA)
            self.assertEqual(codes,[code]);self.assertEqual(m.r[16],7+length)
            self.assertEqual(m.r[17],0x810000);self.assertEqual(m.r[29],before)

    def test_patches_are_guarded_and_bounded(self):
        allowed={i for row in self.patches for i in range(row['offset'],row['offset']+row['capacity'])}
        self.assertTrue(all(a==b or i in allowed for i,(a,b) in enumerate(zip(self.original,self.patched))))
        bad=bytearray(self.original);bad[0x348848-DELTA]^=1
        with self.assertRaises(ValueError):apply(bad,self.address)

    def test_entire_source_id_set_and_page_compositions_are_covered(self):
        spec,_=catalog.compile_current()
        entries=spec['entries']+spec['executable_entries']
        rows=[e for e in entries if e.get('kind')=='epilogue_fragment']
        ids={e['id'] for e in rows if e['id'].startswith('MES_EPILOGUE_')}
        originals={m.group().decode() for m in re.finditer(rb'MES_EPILOGUE_[A-Za-z0-9_]+(?=\x00)',self.original)}
        self.assertEqual(ids,originals);self.assertEqual(len(ids),298)
        report=audit_pages(self.original,entries)
        self.assertEqual(len(report['routes']),13)
        self.assertLessEqual(report['maximum_rows'],16)
        with self.assertRaises(ValueError):audit_pages(self.original,rows[:-1])

    def test_dynamic_names_reserve_space_without_changing_commands(self):
        text='A '*20+'[PIL,1] [PIF,1]'
        laid=wrap(text)
        self.assertEqual(re.findall(r'\[[^]]+\]',laid),['[PIL,1]','[PIF,1]'])
        self.assertTrue(all(len(expanded(line))<=46 for line in laid.split('\n')))
        with self.assertRaises(ValueError):wrap('X'*47)

    def test_native_renderer_reaches_all_sixteen_rows(self):
        m=Machine(self.original);window=0x800000
        m.write(0x4929f0-0x3a78,window);m.write(0x70cde0,0)
        for off,value in {0x10:600,0x14:320,0x18:20,0x1c:20,0x20:24,0x24:20,0x4c:1}.items():
            m.write(window+off,value)
        positions=[]
        for char in '\n'.join(['X'*46]*16).encode():
            if char==10:
                m.r[4]=char;m.run(0x232990)
            else:
                m.r[6]=window
                reached=m.run(0x2329cc,(0x232a18,0x232c68))
                if reached==0x232a18:positions.append((m.read(window+0x28,4,True),m.read(window+0x2c,4,True)))
            m.r[4]=char;m.run(0x230460)
        self.assertEqual(len(positions),46*16)
        self.assertEqual({y for x,y in positions},set(range(0,320,20)))
        self.assertTrue(all(x+20<=600 and y+20<=320 for x,y in positions))


if __name__=='__main__':unittest.main()
