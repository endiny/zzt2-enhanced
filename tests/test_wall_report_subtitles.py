"""Issue #2: execute stock report scheduling and stock two-row text paging.

The instruction runner is not PCSX2. Charset dispatch, presentation callbacks
and the report queue API are explicit hooks; text parsing/grid writes run native.
"""
import copy
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import en_catalog as catalog
from compile_chapter1_bank import wrap_bank
from prepare_en_playtest import preserve_automatic_cues
from news_mips import Machine, DELTA

PREFIX = 'chapter1/unmarked_ascent::M1_01_05.BIN:record@0x'
KEYS = [PREFIX + f'{off:08X}' for off in range(0x3f470, 0x3f5e0, 0x20)]


class WallReportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stock = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.index, cls.profiles, cls.rows = catalog.load()
        cls.targets = {key: wrap_bank(cls.rows[key].msgstr, 42, 2) for key in KEYS}

    def controller(self, text, text_address=0x810000):
        m = Machine(self.stock)
        font, ctx, codec = 0x850000, 0x860000, 0x870000
        m.write(m.r[28]-0x4884, codec)
        m.write(codec+8, 0x880000)
        m.hooks[0x880000] = lambda c: c.r.__setitem__(2, int(c.r[4] & 255 >= 128))
        for off, value in {0x1074:44, 0x1078:2, 0x108c:41, 0x1094:1,
                           0x109c:41, 0x10a4:1, 0x1084:15, 0x106c:1, 0x1070:1,
                           0x10ac:24, 0x10b0:24, 0x10b4:25, 0x10b8:27,
                           0x10c4:45, 0x10c8:390, 0x10cc:128}.items():
            m.write(font+off, value)
        for i in range(88):
            m.write(font+i, 32, 1)
        for off, value in {0:2, 4:font, 8:1, 0x194:1, 0x184:1, 0xc0:-1,
                           0xc8:text_address, 0x198:3, 0x19c:1}.items():
            m.write(ctx+off, value)
        # Actual style5 tuples, copied from ELF table by 1D21F4..1D2250.
        cfg = 0x3e1440-DELTA+5*46
        for i in range(24):
            m.write(ctx+0x1a4+i, self.stock[cfg+0x16+i], 1)
        m.put_string(text_address, text.encode('ascii'))
        m.write(ctx+0x1c4, 0x880100)
        m.write(ctx+0x1c8, 0x880110)
        m.hooks[0x880100] = lambda c: None
        m.hooks[0x880110] = lambda c: c.r.__setitem__(2, 0)  # never confirm
        # Style5 subtitle speed3 -> (3,1) through native 197030/194580.
        for frame in range(400):
            m.r[4] = ctx
            m.run(0x194380-DELTA, limit=300000)
            if m.read(ctx, 1) != 2:
                break
        m.frames_run = frame + 1
        lines = [bytes(m.read(font+row*44+i, 1) for i in range(44)).rstrip(b' \0')
                 for row in range(2)]
        return m, ctx, lines

    def test_all_twelve_cues_finish_without_confirmation_or_lost_bytes(self):
        durations = [141,91,200,217,220,179,291,177,68,174,210,198]
        for (key, text), duration in zip(self.targets.items(), durations):
            with self.subTest(cue=key):
                m, ctx, lines = self.controller(text)
                self.assertEqual(m.read(ctx, 1), 1)
                self.assertLess(m.frames_run, duration)
                self.assertEqual(lines, [s.encode('ascii') for s in text.split('\n')]
                                 + [b'']*(2-len(text.split('\n'))))

    def test_old_three_row_layout_reproduces_manual_wait(self):
        old = ('The heavy rain is expected to continue,\n'
               'and there are concerns that rising\n'
               'water levels will cause further damage.')
        m, ctx, lines = self.controller(old)
        self.assertEqual(m.read(ctx, 1), 3)
        self.assertEqual(lines, [s.encode('ascii') for s in old.split('\n')[:2]])
        for _ in range(5):
            m.r[4] = ctx
            m.run(0x194380-DELTA)
            self.assertEqual(m.read(ctx, 1), 3)

    def test_native_grid_boundary_including_full_glyph_quad(self):
        m, ctx, lines = self.controller('A'*42+'\n'+'B'*42)
        self.assertEqual(m.read(ctx, 1), 1)
        self.assertEqual(lines, [b'A'*42, b'B'*42])
        self.assertLessEqual(41*12+24, 21*25)

    def test_native_controller_reads_compact_bank_at_every_byte_alignment(self):
        text = 'We interrupt this program\nfor an emergency broadcast.'
        for alignment in range(4):
            with self.subTest(alignment=alignment):
                m, ctx, lines = self.controller(text, 0x810000 + alignment)
                self.assertEqual(m.read(ctx, 1), 1)
                self.assertEqual(lines, [line.encode('ascii') for line in text.split('\n')])

    def test_original_report_queues_twelve_fixed_intervals_in_order(self):
        overlay = next((ROOT/'extracted/jp').rglob('M1_01_05.BIN')).read_bytes()
        m = Machine(self.stock)
        # Execute only the report's cue-enqueue block. Other scene operations
        # (video, camera, coroutine entry/exit) are outside this test.
        m.mem.update({0x743b80+i:b for i,b in enumerate(overlay[0xc4d0:0xc960], 0xc4d0)})
        m.write(m.r[28]-0x4858, 214)
        queued = []
        def queue(cpu):
            config = 0x614b80
            queued.append((cpu.r[4], cpu.r[5], tuple(cpu.read(config+i, 2) for i in range(0,46,2))))
            cpu.r[2] = 1
        m.hooks[0x1993a0] = queue
        m.run(0x750050-DELTA, 0x75046c-DELTA)
        self.assertEqual([a for a,_,_ in queued], [2]*12)
        self.assertEqual([b for _,b,_ in queued], [0x743b80+o for o in range(0x3f470,0x3f5e0,0x20)])
        self.assertEqual([c[9] for _,_,c in queued], [141,91,200,217,220,179,291,177,68,174,210,198])
        self.assertTrue(all(c[10] == 4 and c[15:19] == (3,1,0,2) for _,_,c in queued))

    def test_profile_is_scoped_to_report_and_keeps_original_selectors(self):
        profile = self.profiles['wall_report_native42_2']
        self.assertEqual(set(profile['required_units']), set(KEYS))
        self.assertEqual({key for key,unit in self.index['units'].items()
                          if unit.get('profile') == 'wall_report_native42_2'}, set(KEYS))
        recipe = catalog.read(catalog.RECIPE)
        for entry in recipe['entries']:
            if entry['unit'] in KEYS:
                self.assertEqual(entry['layout_mode'], 'profile')
                self.assertEqual((entry['max_line_length'],entry['max_lines']), (42,2))

    def test_playtest_regeneration_keeps_strict_cues_and_other_baseline_entries(self):
        recipe = catalog.read(ROOT/'translation/recipes/en_before_full_playtest.json')
        before = copy.deepcopy(recipe)
        current = catalog.read(catalog.RECIPE)
        preserve_automatic_cues(recipe, current, self.index, self.profiles)
        expected = {entry['unit']:entry for entry in current['entries'] if entry['unit'] in KEYS}
        self.assertEqual({entry['unit']:entry for entry in recipe['entries'] if entry['unit'] in KEYS}, expected)
        self.assertEqual([e for e in recipe['entries'] if e['unit'] not in KEYS],
                         [e for e in before['entries'] if e['unit'] not in KEYS])


if __name__ == '__main__':
    unittest.main()
