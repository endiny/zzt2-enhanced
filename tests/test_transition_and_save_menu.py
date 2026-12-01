"""Byte boundaries and actual MCMENU selection code for the reported fixes."""
import struct
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from memory_card_patch import apply, TABLE, STRIDE, YES_NO_IDS
from prepare_transition_titles import prepare
from prepare_inventory_menu_buttons import prepare_archives
from extract import archive_entries
from news_mips import Machine, DELTA
import en_catalog as catalog


class ConfirmationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT/'extracted/jp/archives/ROOT/OVERLAY/DISC/MCMENU.BIN').read_bytes()
        cls.changed, cls.patches = apply(cls.original)

    def machine(self, data):
        m = Machine(b'')
        m.mem.update({0x735f80+i: c for i, c in enumerate(data)})
        return m

    def test_actual_initializer_for_every_descriptor(self):
        for i in range(46):
            start = TABLE+i*STRIDE
            ident = self.original[start]
            old_default = struct.unpack_from('<i', self.original, start+0x24)[0]
            m = self.machine(self.changed)
            m.r[4:6] = [0x800000, 0x735f80+start]
            m.run(0x736a40-DELTA)
            expected = 0 if ident in YES_NO_IDS else old_default
            self.assertEqual(m.read(0x800000, 4, True), expected)
            self.assertEqual(m.read(0x800008, 4, True), expected)
            if ident in YES_NO_IDS:
                self.assertEqual(m.read(0x80000c, 4), 2)

    def test_actual_directional_input_still_reaches_no_and_yes(self):
        m = self.machine(self.changed)
        m.r[4:6] = [0x800000, 0x735f80+TABLE+10*STRIDE]
        m.run(0x736a40-DELTA)
        # Native input callback: down only, then up only.
        for button, expected in [(0x404000, 1), (0x101000, 0)]:
            m.hooks[0x2da3c0] = lambda cpu: cpu.r.__setitem__(2, int(cpu.r[5] == button))
            m.r[4:6] = [0x800000, 1]
            m.run(0x736920-DELTA)
            self.assertEqual(m.read(0x800000, 4), expected)

    def test_only_eighteen_default_words_change(self):
        allowed = {p['offset'] for p in self.patches}
        self.assertEqual(len(allowed), 18)
        for at, (a, b) in enumerate(zip(self.original, self.changed)):
            if a != b:
                self.assertIn(at//4*4, allowed)
        damaged = bytearray(self.original); damaged[TABLE+10*STRIDE+0x28] = 99
        with self.assertRaises(ValueError):
            apply(damaged)

    def test_confirmation_native_header_and_archive_directory_preserved(self):
        files, report = prepare_archives(spec_path='translation/ui/memory_card_buttons.json')
        for asset in report['archives']:
            p = ROOT/'extracted/jp/archives/ROOT'/asset['file']
            old, new = p.read_bytes(), files[asset['file']]
            row = asset['approved_payloads'][0]
            begin, end = row['offset']+row['start'], row['offset']+row['end']
            self.assertEqual(old[:begin], new[:begin]); self.assertEqual(old[end:], new[end:])
            donor_path = ROOT/'extracted/undub/archives/ROOT'/asset['file']
            donor = donor_path.read_bytes()
            member = next(r for r in archive_entries(donor_path, donor_path) if r['path'] == row['member'])
            self.assertEqual(new[begin:end], donor[member['offset']+64:member['offset']+member['size']])


class TransitionTests(unittest.TestCase):
    def test_missing_scene_copy_is_rejected(self):
        read = catalog.read
        def missing(path):
            value = read(path)
            if str(path).endswith('transition-titles.json'):
                value['scenes'].pop()
            return value
        with patch.object(catalog, 'read', side_effect=missing):
            with self.assertRaisesRegex(ValueError, 'cover every'):
                prepare()

    def test_all_chapter_cards_fit_and_change_only_native_image_bytes(self):
        files, report = prepare()
        self.assertEqual(len(files), 39); self.assertEqual(len(report['payloads']), 78)
        self.assertEqual(report['catalog_units'],57)
        self.assertEqual({name.split('/')[0] for name in files},
                         {f'AREA{i:02}' for i in range(1,7)})
        for name, new in files.items():
            old = (ROOT/'extracted/jp/archives/ROOT'/name).read_bytes()
            self.assertEqual(len(old), len(new))
            cursor = 0
            for row in sorted((r for r in report['payloads'] if r['file'] == name), key=lambda r:r['start']):
                self.assertLessEqual(row['width'], 248)
                self.assertGreaterEqual(row['height'], 15)
                self.assertEqual(old[cursor:row['start']], new[cursor:row['start']])
                self.assertNotEqual(old[row['start']:row['end']], new[row['start']:row['end']])
                cursor = row['end']
            self.assertEqual(old[cursor:], new[cursor:])


if __name__ == '__main__':
    unittest.main()
