import json
import random
import sys
import unittest
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from news_layout_patch import apply_news_layout_patch
from news_text_layout import NEWS, layout_news, page_buffers
from news_mips import DELTA, Machine, render_page

ROOT = Path(__file__).resolve().parents[1]


class DynamicNewsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.patched, cls.changes = apply_news_layout_patch(cls.original)
        spec = json.loads((ROOT / 'translation/dialogue/intro_probe.json').read_text(encoding='utf-8'))
        cls.current = spec['executable_entries'][1]['target_en']

    def measure(self, data, text, pixels=False):
        m = Machine(data)
        m.put_string(0x810000, text)
        m.r[4] = 0x810000
        saved = [0x120000 + i for i in range(8)]
        m.r[16:24] = saved
        m.run(0x87c6c if pixels else 0x87c60)
        self.assertEqual(m.r[16:24], saved)
        self.assertEqual(m.r[29], 0x900000)
        return m.r[2]

    def origin(self, data, width):
        m = Machine(data)
        m.r[16], m.r[5] = 0x41ba20, width  # category 1 table
        m.run(0x141314, 0x141348)
        return 5 + m.r[19]

    def copy_page(self, data, text, index, rows=3):
        m = Machine(data)
        m.put_string(0x810000, text.encode('ascii'))
        m.r[4:9] = [0x820000, NEWS.buffer_bytes, 0x810000, rows * index + 1, rows]
        m.run(0x87b10)
        return m.string(0x820000)

    def test_original_width_and_lf_failure_reproduced(self):
        raw = self.current.encode('ascii')
        self.assertEqual(list(map(len, raw.split(b'\n'))), [36, 45, 37])
        self.assertEqual(self.measure(self.original, raw), 74)
        origin = self.origin(self.original, 74)
        self.assertEqual(origin, -68)
        positions, _ = render_page(self.original, raw, origin)
        # The first letter of the second line is queued on the previous row.
        second_start = positions[36]
        self.assertEqual(second_start, (ord('i'), 504, 0))
        self.assertLess(min(x for _, x, _ in positions), 0)

    def test_terminal_lf_reproduces_two_line_measurement_failure(self):
        raw = b'A' * 60 + b'\n' + b'B' * 59 + b'\n'
        self.assertEqual(self.measure(self.original, raw), 61)
        self.assertEqual(self.measure(self.patched, raw), 60)

    def test_exact_width_ascii_cp932_blank_and_terminal_lines(self):
        cases = [(b'', 0), (b'A\n\nBB\n', 20), (b'A\nB\nC', 10),
                 ('羽代川\nAｱB'.encode('cp932'), 63),
                 (self.current.encode('ascii'), 450)]
        for raw, expected in cases:
            self.assertEqual(self.measure(self.patched, raw, pixels=True), expected)
            self.assertEqual(self.measure(self.patched, raw), max(map(len, raw.split(b'\n'))))
        rng = random.Random(42)
        for _ in range(100):
            raw = b'\n'.join(b'W' * rng.randrange(80) for _ in range(rng.randrange(1, 16)))
            self.assertEqual(self.measure(self.patched, raw, pixels=True), max(map(len, raw.split(b'\n'))) * 10)

    def test_both_news_centering_paths_and_cp932_advance(self):
        for width in (10, 21, 63, 450, 600):
            m = Machine(self.patched)
            m.r[16], m.r[7] = 0x41ba20, width
            m.run(0x141234, 0x141268)
            self.assertEqual(5 + m.r[17], self.origin(self.patched, width))
        # Compare mixed CP932 measurement with actual original advance instructions.
        m, window = Machine(self.original), 0x800000
        m.write(0x4929f0 - 0x3a78, window)
        m.write(0x70cde0, 0)
        for off, value in {0x10: 630, 0x20: 21, 0x24: 21, 0x4c: 1}.items():
            m.write(window + off, value)
        text = '羽Aｱ川B'
        for char in text:
            m.r[4] = int.from_bytes(char.encode('cp932'), 'big')
            m.run(0x230460)
        self.assertEqual(m.read(window + 0x28, 4), self.measure(self.patched, text.encode('cp932'), pixels=True))

    def test_actual_copier_full_and_incomplete_pages_and_coordinates(self):
        for count in range(1, 11):
            for trailing in ('', '\n'):
                text = '\n'.join(f'Line {i} ends.' for i in range(count)) + trailing
                for index, expected in enumerate(page_buffers(text)):
                    raw = self.copy_page(self.patched, text, index)
                    self.assertEqual(raw, expected.encode('ascii'))
                    width = self.measure(self.patched, raw, pixels=True)
                    origin = self.origin(self.patched, width)
                    for mode in (0, 1):
                        positions, _ = render_page(self.patched, raw, origin, mode=mode)
                        self.assertEqual(bytes(c for c, _, _ in positions), raw.replace(b'\n', b''))
                        visible_lines = raw.decode().splitlines()
                        self.assertEqual([sum(y == row * 21 for _, _, y in positions)
                                          for row in range(len(visible_lines))], list(map(len, visible_lines)))
                        self.assertTrue(all(0 <= y < 63 for _, _, y in positions))

    def test_current_text_and_max_width_visible_without_auto_wrap(self):
        for text in (self.current, 'W' * 60 + '\n' + 'A' * 60 + '\nB', 'A\n\nB', '\n\nA', 'A\n'):
            laid, _ = layout_news(text)
            for page in page_buffers(laid):
                raw = page.encode('ascii')
                width = self.measure(self.patched, raw, pixels=True)
                origin = self.origin(self.patched, width)
                self.assertEqual(origin, 5 + (630 - width) // 2)
                positions, _ = render_page(self.patched, raw, origin)
                self.assertEqual(bytes(c for c, _, _ in positions), raw.replace(b'\n', b''))
                # Conservative entire glyph quad, including quarter-width anchor.
                self.assertTrue(all(0 <= x - 5 and x + 16 <= 640 for _, x, _ in positions))
                self.assertTrue(all(0 <= y < 63 for _, _, y in positions))

    def test_word_wrap_explicit_lf_and_placement_failures(self):
        text = ' '.join(['voluntary', 'evacuations'] * 40) + '\nKeep this explicit break.'
        laid, report = layout_news(text)
        self.assertEqual(text.split(), laid.split())
        self.assertIn('\nKeep this explicit break.', laid)
        self.assertTrue(all(NEWS.measure_ascii(line) <= 600 for line in laid.split('\n')))
        self.assertGreater(len(report['pages']), 1)
        with self.assertRaisesRegex(ValueError, 'placement decision'):
            layout_news('W' * 61)
        with self.assertRaisesRegex(ValueError, 'truncated'):
            layout_news('A\nB\nC', replace(NEWS, buffer_bytes=5))
        with self.assertRaisesRegex(ValueError, 'ASCII'):
            layout_news('é')

    def test_patch_footprint_and_every_byte_guard(self):
        self.assertEqual(len(self.original), len(self.patched))
        allowed = set()
        for change in self.changes:
            allowed.update(range(change['offset'], change['offset'] + change['capacity']))
            damaged = bytearray(self.original)
            damaged[change['offset']] ^= 1
            with self.assertRaises(ValueError):
                apply_news_layout_patch(damaged)
        self.assertTrue(all(a == b or i in allowed for i, (a, b) in enumerate(zip(self.original, self.patched))))


if __name__ == '__main__':
    unittest.main()
