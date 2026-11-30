"""Execute real JP recoloring bytes, including all six menu call sites."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from choice_color_patch import DELTA, SITES, patches, apply_choice_color_patch
from news_mips import Machine


class ChoiceColorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.patched, cls.changes = apply_choice_color_patch(cls.original)

    def machine(self, data, rows=6, columns=40):
        m = Machine(data)
        font = 0x800000
        m.write(font + 0x1074, columns)
        m.write(font + 0x1078, rows)
        for i in range(rows * columns):
            m.write(font + 0x834 + i, [15, 16, 17, 18, 3][i % 5], 1)
        return m, font

    def test_legacy_entry_matches_original(self):
        for row in (-1, 0, 1, 5, 6, 8):
            for columns in (0, 1, 40):
                for source, target in ((15, 17), (17, 15), (16, 18), (18, 16)):
                    a, font = self.machine(self.original, columns=columns)
                    b, _ = self.machine(self.patched, columns=columns)
                    for m in (a, b):
                        m.r[4:8] = [font, row, source, target]
                        m.run(0x191c80 - DELTA)
                    self.assertEqual(a.mem, b.mem)

    def test_original_reproduces_white_continuation(self):
        m, font = self.machine(self.original, rows=4)
        for i in range(160):
            m.write(font + 0x834 + i, 15, 1)
        m.r[4:8] = [font, 1, 15, 17]
        m.run(0x191c80 - DELTA)
        self.assertEqual(m.read(font + 0x834 + 40, 1), 17)
        self.assertEqual(m.read(font + 0x834 + 80, 1), 15)

    def test_all_call_sites_cover_option_and_preserve_neighbors(self):
        for site, _, ptrreg in SITES:
            for count in (1, 2, 3):
                m, font = self.machine(self.patched)
                option = 0x810000
                m.write(option + 8, 1)
                m.write(option + 24, count)
                m.r[ptrreg] = option
                m.r[18 if site < 0x1d4000 else 19] = font
                before = bytes(m.read(font + 0x834 + i, 1) for i in range(240))
                # Includes the actual call and delay-slot palette argument.
                m.run(site - DELTA, site + 20 - DELTA)
                source, target = ((17, 15) if site == 0x1d39f0 else
                                  (18, 16) if site == 0x1d3a0c else
                                  (15, 17) if site in (0x1d3a44, 0x1d415c) else (16, 18))
                expected = bytes(target if 40 <= i < (count + 1) * 40 and c == source else c
                                 for i, c in enumerate(before))
                actual = bytes(m.read(font + 0x834 + i, 1) for i in range(240))
                self.assertEqual(actual, expected)

    def test_selection_round_trip_and_clipping(self):
        m, font = self.machine(self.patched)
        option = 0x810000
        before = dict(m.mem)
        # Row 5 with count 3 must not spill beyond the six-row buffer.
        m.write(option + 8, 5)
        m.write(option + 24, 3)
        for source, target in ((15, 17), (17, 15)):
            m.r[4:8] = [font, option, source, target]
            m.run(0x191c8c - DELTA)
        # Existing 17 cells become 15 too; check every row explicitly.
        for i in range(240):
            c = before[font + 0x834 + i]
            self.assertEqual(m.read(font + 0x834 + i, 1), 15 if i >= 200 and c == 17 else c)
        self.assertEqual(m.read(font + 0x834 + 240, 1), 0)

    def test_real_measurement_and_vertical_placement(self):
        texts = [b"That's quite interesting.",
                 b'Why is a girl like her working\npart-time?',
                 b"Hmm... I'm not interested."]
        m = Machine(self.original)
        # Set the original dispatch to the actual CP932 byte classifier.
        m.write(m.r[28] - 0x4884, 0x820000)
        m.write(0x820008, 0x193160)
        first_rows, next_row = [], 0
        for text in texts:
            m.put_string(0x830000, text)
            m.r[4:8] = [0x840000, -1, 0x830000, 0]
            m.run(0x193520 - DELTA)
            count = m.read(0x840004, 4)
            first_rows.append(next_row)
            # Actual add-option arithmetic: nextY += measuredRows + spacing.
            m.r[16], m.r[18] = 0x850000, 0x860000
            m.write(0x8502a0, 0x870000)
            m.write(0x870020, 1)
            m.write(0x850264, next_row)
            m.write(0x860018, count)
            m.r[5], m.r[6] = 0x870000, count
            m.run(0x1d325c - DELTA, 0x1d326c - DELTA)
            next_row = m.r[4]
            self.assertEqual(count, text.count(b'\n') + 1)
        self.assertEqual(first_rows, [0, 2, 5])

    def test_cursor_moves_both_directions_without_color_leak(self):
        m, font = self.machine(self.patched, rows=4)
        for i in range(160):
            m.write(font + 0x834 + i, 15, 1)
        options = [0x810000 + i * 0x24 for i in range(3)]
        for ptr, row, count in zip(options, (0, 1, 3), (1, 2, 1)):
            m.write(ptr + 8, row)
            m.write(ptr + 24, count)
        selected = None
        for cursor in (0, 1, 2, 1, 0, 2, 0):
            if selected is not None:
                m.r[4:8] = [font, options[selected], 17, 15]
                m.run(0x191c8c - DELTA)
            m.r[4:8] = [font, options[cursor], 15, 17]
            m.run(0x191c8c - DELTA)
            selected = cursor
            first, count = ((0, 1), (1, 2), (3, 1))[cursor]
            for row in range(4):
                self.assertEqual({m.read(font + 0x834 + row * 40 + c, 1) for c in range(40)},
                                 {17 if first <= row < first + count else 15})

    def test_guards_and_exact_extent(self):
        allowed = set()
        for offset, old, new, _ in patches():
            self.assertEqual(len(old), len(new))
            allowed.update(range(offset, offset + len(old)))
            corrupt = bytearray(self.original)
            corrupt[offset] ^= 1
            with self.assertRaises(ValueError):
                apply_choice_color_patch(corrupt)
        self.assertEqual(len(self.original), len(self.patched))
        self.assertTrue(all(a == b or i in allowed for i, (a, b) in
                            enumerate(zip(self.original, self.patched))))


if __name__ == '__main__':
    unittest.main()
