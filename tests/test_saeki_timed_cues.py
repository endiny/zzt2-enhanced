"""Actual S08/S09 cue dispatch and native paging with no confirmation input."""
import copy
import json
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import en_catalog as catalog
import test_wall_report_subtitles as wall
from compile_chapter1_bank import wrap_bank
from news_mips import Machine, DELTA
from prepare_en_playtest import preserve_automatic_cues

REPORT = [f'segments/S09/unmarked::M2_03_00.BIN:record@0x{o:08X}'
          for o in range(0x2ece0, 0x2ee60, 0x20)]
CHASE = [f'segments/S08/scene_detention::MES_02_02_00_{i}_EVE' for i in (472, 477, 473)]
DURATIONS = [141,91,200,217,220,179,291,177,68,174,210,198]


class SaekiTimedCueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        wall.WallReportTests.setUpClass()
        cls.helper = wall.WallReportTests()
        cls.stock = cls.helper.stock
        cls.index, cls.profiles, cls.rows = catalog.load()

    def queue_block(self, file, start, end):
        overlay = (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC'/file).read_bytes()
        base = struct.unpack_from('<I', overlay, 8)[0]
        m = Machine(self.stock)
        m.mem.update({base+i:c for i,c in enumerate(overlay[start-base:end-base], start-base)})
        m.write(m.r[28]-0x4858, 214)
        queued = []
        def queue(cpu):
            queued.append((cpu.r[4], cpu.r[5],
                           tuple(cpu.read(0x614b80+i, 2) for i in range(0,46,2))))
            cpu.r[2] = 1
        m.hooks[0x1993a0] = queue
        m.run(start-DELTA, end-DELTA)
        return queued

    def test_report_is_exact_jp_duplicate_of_reviewed_first_report(self):
        for source, target in zip(wall.KEYS, REPORT):
            self.assertEqual(self.rows[source].msgid, self.rows[target].msgid)
            self.assertEqual(self.rows[source].msgstr, self.rows[target].msgstr)

    def test_report_original_code_keeps_all_twelve_intervals_and_style5(self):
        cues = self.queue_block('M2_03_00.BIN', 0x74ab38, 0x74ae70)
        self.assertEqual([c[0] for c in cues], [2]*12)
        self.assertEqual([c[1] for c in cues], [0x743b80+o for o in range(0x2ece0,0x2ee60,0x20)])
        self.assertEqual([c[2][9] for c in cues], DURATIONS)
        self.assertTrue(all(c[2][10] == 4 and c[2][15:19] == (3,1,0,2) for c in cues))

    def test_all_report_cues_finish_in_first_window_before_original_deadlines(self):
        for key, duration in zip(REPORT, DURATIONS):
            text = wrap_bank(self.rows[key].msgstr, 42, 2)
            m, ctx, lines = self.helper.controller(text)
            self.assertEqual(m.read(ctx, 1), 1, key)
            self.assertLess(m.frames_run, duration, key)
            self.assertEqual(lines, [s.encode('ascii') for s in text.split('\n')]+[b'']*(2-len(text.split('\n'))))

    def test_reported_old_damage_and_emergency_screens_reproduce_manual_wait(self):
        for old in ('Damage is spreading mainly through\nwestern Tomisaka,\n'
                    'with buildings frequently collapsing\nin the raging floodwaters.',
                    'Emergency! A dangerous criminal has\nescaped!\nSend backup immediately!'):
            m, ctx, _ = self.helper.controller(old)
            self.assertEqual(m.read(ctx, 1), 3)

    def test_all_six_police_dispatch_paths_use_channel2_style5(self):
        paths = [(0x74689c,0x7468d4,0x7961c0),(0x7468dc,0x746914,0x7961a0),
                 (0x746d40,0x746d84,0x7961e0),(0x7473cc,0x747414,0x7961c0),
                 (0x74741c,0x74745c,0x7961a0),(0x747934,0x747978,0x7961e0)]
        for start, end, record in paths:
            cues = self.queue_block('M2_02_00.BIN', start, end)
            self.assertEqual(len(cues), 1)
            self.assertEqual(cues[0][:2], (2, record))
            self.assertEqual(cues[0][2][15:19], (3,1,0,2))

    def test_police_lines_finish_without_page_input_with_short_and_maximum_names(self):
        for key in CHASE:
            text = wrap_bank(self.rows[key].msgstr, 42, 2)
            self.assertLessEqual(len(text.split('\n')), 2)
            for surname, given in [('Saeki','Yuko'), ('X'*20,'Y'*20)]:
                expanded = text.replace('[PIL,2]',surname).replace('[PIF,2]',given)
                m, ctx, lines = self.helper.controller(expanded)
                self.assertEqual(m.read(ctx, 1), 1, (key, surname))
                self.assertEqual(lines, [s.encode('ascii') for s in expanded.split('\n')]+[b'']*(2-len(expanded.split('\n'))))
        emergency = wrap_bank(self.rows[CHASE[-1]].msgstr, 42, 2)
        self.assertIn('Send backup immediately!', emergency)

    def test_strict_profiles_and_regeneration_keep_all_fifteen_cues(self):
        recipe = catalog.read(catalog.RECIPE)
        original = copy.deepcopy(recipe)
        wanted = set(REPORT+CHASE)
        for entry in recipe['entries']:
            if entry['unit'] in wanted:
                profile = self.profiles[self.index['units'][entry['unit']]['profile']]
                self.assertTrue(profile['automatic_cues'])
                self.assertEqual((entry['max_line_length'],entry['max_lines']), (42,2))
                entry['layout_mode'] = 'playtest_unverified'
        preserve_automatic_cues(recipe, original, self.index, self.profiles)
        self.assertEqual(recipe, original)


if __name__ == '__main__':
    unittest.main()
