"""Actual JP instructions for native FONT_IMENU spacing and fragment positions."""
import random
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from imenu_spacing_patch import DELTA, apply_imenu_spacing_patch, metric_table, make_code
from audit_imenu_spacing import glyphs
from news_mips import Machine
from imenu_text_layout import advances, wrap_imenu


class ImenuSpacingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT / 'extracted/jp/disc/SLPS_256.06').read_bytes()
        cls.patched, cls.changes = apply_imenu_spacing_patch(cls.original)
        cls.entries = make_code()[1]['entries']

    def machine(self, data, mode=0, size=24, step=24, name=b'FONT\\FONT_IMENU.DAT', fullwidth=0, halfwidth=1):
        m, w = Machine(data), 0x800000
        m.write(m.r[28] - 0x3a78, w)
        m.write(0x70cde0, mode)
        m.put_string(0x70cdf4, name)
        for offset, value in {0x10: 630, 0x14: 200, 0x18: size, 0x1c: 24,
                              0x20: step, 0x24: 24, 0x30: 1, 0x48: fullwidth,
                              0x4c: halfwidth}.items():
            m.write(w + offset, value)
        return m, w

    def test_original_advance_equivalence(self):
        rng = random.Random(77)
        codes = list(range(128)) + [-1, 0x80, 0x81, 0x9f, 0xa0, 0xa1, 0xdf, 0xe0,
                  0xff, 0x8140, 0x82a4, 0xa3a0, 0xa3a1, 0xa3fe, 0xa3ff]
        for _ in range(2000):
            mode, code = rng.randrange(4), rng.choice(codes)
            a, w = self.machine(self.original, mode=mode)
            b, _ = self.machine(self.patched, mode=mode)
            for offset, value in {0x20: rng.choice((-3, 0, 20, 21, 24)),
                    0x28: rng.choice((-5, 0, 612, 619, 630)), 0x2c: 24,
                    0x38: rng.randrange(2), 0x48: rng.randrange(2), 0x4c: rng.randrange(2)}.items():
                a.write(w + offset, value); b.write(w + offset, value)
            for m in (a, b):
                m.write(m.r[28] - 0x616c, (32, 0x8140)[_ % 2])
                m.r[4] = code
                m.run(0x32f3e0 - DELTA)
            self.assertEqual(a.mem, b.mem, (mode, hex(code)))

    def queue_hook(self, positions):
        def draw(m):
            w = m.read(m.r[28] - 0x3a78, 4)
            code = m.r[4]
            if code == 10:
                # Execute real LF handling, saving the hook's return address.
                saved = m.r[31]
                m.run(0x33192c - DELTA, (0x331bec - DELTA, 0x331be8 - DELTA))
                m.r[31] = saved
            else:
                positions.append((code, m.read(w + 0x28, 4), m.read(w + 0x2c, 4)))
        return draw

    def print_text(self, text, data=None, **config):
        m, w = self.machine(data or self.patched, **config)
        positions = []
        m.hooks[0x331910] = self.queue_hook(positions)
        m.put_string(0x810000, text)
        m.r[4] = 0x810000
        m.run(0x32f100 - DELTA)
        return positions, m, w

    def queue_machine(self, data=None):
        m, w = self.machine(data or self.patched)
        table = (ROOT / 'extracted/jp/archives/ROOT/FONT/FONT_IMENU.TBL').read_bytes()
        for i, c in enumerate(table):
            m.write(0x820000 + i, c, 1)
        m.write(0x70cb90, 0x820000)
        m.write(m.r[28] - 0x3a68, 0)
        m.write(m.r[28] - 0x3a70, 500)
        m.write(m.r[28] - 0x3a64, 0x830000)
        m.write(m.r[28] - 0x6168, 0x8140)
        m.write(m.r[28] - 0x6170, 0xffff)
        return m, w

    def records(self, m):
        records = []
        count = m.read(m.r[28] - 0x3a68, 4)
        for i in range(count):
            ptr = 0x830000 + i * 48
            records.append(tuple(m.read(ptr + o, 2) for o in (0x1c, 0x1e, 0x20, 0x22, 0x24)))
        return records

    def real_queue(self, text, data=None):
        m, w = self.queue_machine(data)
        m.put_string(0x810000, text)
        m.r[4] = 0x810000
        m.run(0x32f100 - DELTA)
        return self.records(m)

    def test_actual_grid_color_runs_and_repeated_render(self):
        m, w = self.queue_machine()
        font, stride = 0x850000, 20
        for offset, value in {0x1074: stride, 0x1098: 0, 0x109c: 19,
                               0x10a0: 0, 0x10a4: 1}.items():
            m.write(font + offset, value)
        for row, text in enumerate((b'remove', b'equipment.')):
            for col in range(stride):
                m.write(font + row * stride + col, text[col] if col < len(text) else 0, 1)
                m.write(font + 0x834 + row * stride + col, 15 if col < (3 if row == 0 else 6) else 17, 1)
        expected = self.real_queue(b'remove\nequipment.')
        for _ in range(2):
            m.write(m.r[28] - 0x3a68, 0)
            m.r[21], m.r[22] = font, 128  # renderer's s5 object, s6 alpha
            m.run(0x1919f0 - DELTA, 0x191ac8 - DELTA)
            self.assertEqual(self.records(m), expected)

    def test_actual_lookup_lf_clipping_and_queue_without_hooks(self):
        text = b'Equip or remove clothing and\nother equipment.'
        records = self.real_queue(text)
        positions, _, _ = self.print_text(text)
        table = (ROOT / 'extracted/jp/archives/ROOT/FONT/FONT_IMENU.TBL').read_bytes()
        expected = [(int.from_bytes(table[c * 2:c * 2 + 2], 'little'), x, y, 24, 24)
                    for c, x, y in positions]
        self.assertEqual(records, expected)
        old = self.real_queue(text, self.original)
        self.assertEqual(len(old), len(records))
        self.assertNotEqual(old, records)

    def test_current_help_both_rows_have_no_ink_overlap(self):
        ink, _ = glyphs('FONT_IMENU')
        text = b'Equip or remove clothing and\nother equipment.'
        positions, m, w = self.print_text(text)
        self.assertEqual(bytes(c for c, _, _ in positions), text.replace(b'\n', b''))
        pixels = set()
        for code, x, y in positions:
            points = {(x + gx, y + gy) for gx, gy in ink[chr(code)]}
            self.assertFalse(pixels & points, chr(code))
            pixels.update(points)
        self.assertEqual(sorted({y for _, _, y in positions}), [0, 24])
        self.assertLess(max(x for x, _ in pixels), 630)

    def test_reported_inventory_names_have_no_ink_overlap(self):
        ink, _ = glyphs('FONT_IMENU')
        for text in (b'Waiter Uniform', b"Waiter's Pants", b'Black Shoes', b'Change upper-body clothing.'):
            positions, _, _ = self.print_text(text)
            records = self.real_queue(text)
            self.assertEqual([(x,y) for _,x,y,_,_ in records], [(x,y) for _,x,y in positions])
            pixels = set()
            for code,x,y in positions:
                points = {(x+gx,y+gy) for gx,gy in ink[chr(code)]}
                self.assertFalse(pixels & points, (text,chr(code)))
                pixels.update(points)
            self.assertLess(sum(advances(text.decode('ascii'))), 384)

    def test_scope_and_decoding_match_original(self):
        for config in (dict(name=b'FONT\\FONTALL.DAT'), dict(mode=1), dict(mode=2),
                       dict(size=20, step=20), dict(size=20), dict(step=20),
                       dict(fullwidth=1), dict(halfwidth=0)):
            for text in (b'Wide WWW mmm', 'ASCII 日本語 ｶﾅ'.encode('cp932')):
                old, _, _ = self.print_text(text, self.original, **config)
                new, _, _ = self.print_text(text, **config)
                self.assertEqual(new, old, config)

    def test_fragment_continuity_and_new_row_reset(self):
        m, w = self.machine(self.patched)
        positions = []
        m.hooks[0x331910] = self.queue_hook(positions)
        for column, row, text in ((0, 0, b'rem'), (3, 0, b'ove'),
                                   (0, 1, b'equipm'), (6, 1, b'ent.')):
            m.r[4:6] = [column, row]
            m.run(self.entries['fragment'] - DELTA)
            m.put_string(0x810000, text)
            m.r[4] = 0x810000
            m.run(0x32f100 - DELTA)
        expected, _, _ = self.print_text(b'remove\nequipment.')
        self.assertEqual(positions, expected)

    def test_metrics_and_guards(self):
        table = metric_table()
        chars, _ = glyphs('FONT_IMENU')
        for code in range(32, 127):
            i = code - 32
            advance = 12 + (table[i // 2] >> (4 * (i % 2)) & 15)
            self.assertGreater(advance, max((x for x, _ in chars[chr(code)]), default=-1))
        for change in self.changes:
            corrupt = bytearray(self.original)
            corrupt[change['offset']] ^= 1
            with self.assertRaises(ValueError):
                apply_imenu_spacing_patch(corrupt)
        self.assertEqual(len(self.original), len(self.patched))

    def test_layout_preserves_words_and_rejects_overflow(self):
        text = 'Equip or remove clothing and other equipment.'
        wrapped = wrap_imenu(text)
        self.assertEqual(wrapped.split(), text.split())
        self.assertTrue(all(sum(advances(line)) <= 384 for line in wrapped.split('\n')))
        with self.assertRaises(ValueError):
            wrap_imenu('W' * 32)

    def test_no_external_direct_entries_into_replaced_bodies(self):
        extents = ((0x32f100, 0x32f270), (0x32f3e0, 0x32f588))
        entries = {0x32f100, 0x32f230, 0x32f3e0}
        for off in range(0x1080, 0x2d0000, 4):
            ins = struct.unpack_from('<I', self.original, off)[0]
            op, va = ins >> 26, off + DELTA
            if op in (2, 3):
                target = (ins & 0x3ffffff) << 2
            elif op in (1, 4, 5, 6, 7, 20, 21, 22, 23):
                imm = (ins & 65535) - (65536 if ins & 32768 else 0)
                target = va + 4 + imm * 4
            else:
                continue
            if any(start <= target < end for start, end in extents):
                if not any(start <= va < end for start, end in extents):
                    self.assertIn(target, entries, (hex(va), hex(target)))


if __name__ == '__main__':
    unittest.main()
