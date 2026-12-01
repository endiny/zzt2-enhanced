"""Execute the real overlay hook and single-line fitter, including font restore."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from save_list_layout import apply, helper_code, START, END, BASE
from news_mips import Machine, DELTA
import en_catalog as catalog


class SaveListTests(unittest.TestCase):
    def draw(self, first, second):
        address = 0x880000
        original = (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/MCMENU.BIN').read_bytes()
        overlay, _ = apply(original, address)
        m = Machine(b'')
        for base, data in [(BASE, overlay), (address, helper_code(address))]:
            m.mem.update({base+i:c for i,c in enumerate(data)})
        for reg, text, pointer in [(16, first, 0x810000), (22, second, 0x820000)]:
            m.r[reg] = pointer if text is not None else 0
            if text is not None: m.put_string(pointer, text.encode('ascii'))
        m.r[18] = 128
        expected_registers = m.r[16:24].copy(); expected_sp = m.r[29]
        state = dict(size=(16,16), xy=None); draws=[]
        m.hooks[0x32f2e0] = lambda cpu: state.update(size=tuple(cpu.r[4:6]))
        m.hooks[0x32f620] = lambda cpu: state.update(xy=tuple(cpu.r[4:6]))
        m.hooks[0x32f100] = lambda cpu: draws.append((cpu.string(cpu.r[4]), state['size'], state['xy']))
        m.run(START-DELTA, end=END-DELTA)
        self.assertEqual(m.r[16:24], expected_registers)
        self.assertEqual(m.r[29], expected_sp); self.assertEqual(state['size'], (16,16))
        previous_end=236
        for text, (width,height), (x,y) in draws:
            self.assertGreaterEqual(x, previous_end)
            previous_end=x+(len(text)+1)*(width//2)
            self.assertLessEqual(previous_end, 620)
            self.assertEqual(height,16); self.assertEqual(y,182)
        return draws

    def test_reported_pair_stays_normal_height_on_one_line(self):
        draws=self.draw('Near Tomisaka West Interchange','Below the Overpass')
        self.assertEqual([row[1] for row in draws],[(14,16),(14,16)])
        self.assertEqual([row[2][0] for row in draws],[236,453])

    def test_long_pairs_and_missing_fields_fit(self):
        for first,second in [('Near Tomisaka West Interchange','Park in Front of the Community Center'),
                             (None,'Below the Overpass'),('Banquet Hall',None),('', ''),(None,None)]:
            with self.subTest(first=first,second=second):
                draws=self.draw(first,second)
                self.assertEqual([r[0].decode() for r in draws],[t for t in (first,second) if t])

    def test_current_location_catalog_has_no_automatic_wraps(self):
        spec,_=catalog.compile_current()
        locations=[e for e in spec['entries']+spec['executable_entries']
                   if e['file']=='MCMENU.BIN' and e['id'].startswith('MCMENU.BIN:record@')
                   and 0x4cb0<=int(e['id'].split('@')[1],16)<=0x5770]
        self.assertEqual(len(locations),86)
        longest=max((e['target_en'] for e in locations),key=len)
        self.draw(longest,longest)
        for e in locations:
            self.assertNotIn('\n', e['target_en'])


if __name__=='__main__': unittest.main()
