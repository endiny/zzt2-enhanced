"""Storage planning must preserve unknown bytes, direct addresses and meaning."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from compile_chapter1_packed import sourced_pools, pinned_strings, fit_additions, eligible_entries


class PackedTests(unittest.TestCase):
    def fixture(self):
        data = bytearray(0x180)
        data[:4] = b'MWo3'
        struct.pack_into('<II', data, 8, 0x100000, 0x40)
        data[0x100:0x103] = b'aa\0'
        data[0x110:0x113] = b'bb\0'
        return data, {0x100: b'aa', 0x110: b'bb'}

    def test_unknown_nonzero_run_splits_pool_even_if_printable(self):
        data, known = self.fixture()
        data[0x108:0x10b] = b'xyz'
        self.assertEqual(sourced_pools(data, known), [])
        pools = sourced_pools(data, known, minimum_strings=1)
        self.assertEqual([(p['start'], p['end']) for p in pools], [(0x100, 0x108), (0x110, 0x180)])

    def test_direct_address_into_padding_pins_preceding_string(self):
        data, known = self.fixture()
        struct.pack_into('<II', data, 0x40, 0x3c040010, 0x24840108)
        self.assertIn(0x100, pinned_strings(data, known))
        # Ordinary aligned table references to string starts stay movable.
        data[0x40:0x48] = b'\0' * 8
        struct.pack_into('<I', data, 0x80, 0x100100)
        self.assertNotIn(0x100, pinned_strings(data, known))

    def test_unaligned_and_interior_raw_references_pin_strings(self):
        data, known = self.fixture()
        struct.pack_into('<I', data, 0x81, 0x100100)
        struct.pack_into('<I', data, 0x88, 0x100111)
        self.assertEqual(pinned_strings(data, known), {0x100, 0x110})

    def test_overflow_defers_whole_target_and_preserves_existing_target(self):
        data, _ = self.fixture()
        pool = dict(start=0x100, end=0x120, alignment=8)
        selected = [dict(offset=0x100, target_en='Already accepted')]
        addition = dict(offset=0x110, target_en='Complete translation that will not fit')
        kept, deferred = fit_additions(data, pool, selected, [addition])
        self.assertEqual(kept, [])
        self.assertEqual(deferred, [addition])
        self.assertEqual(selected[0]['target_en'], 'Already accepted')

    def test_context_variants_and_missing_aliases_are_not_merged(self):
        row = dict(file='x', offset=0x100, id='A', jp='あ', target_en='Hello',
                   meaning_status='meaning_checked', category='message', source='manual', pointer_offsets=[0x80])
        with self.assertRaisesRegex(ValueError, 'contextual'):
            eligible_entries([row, dict(row, id='B', target_en='Goodbye')], [], set())
        with self.assertRaisesRegex(ValueError, 'missing_MES'):
            eligible_entries([row], [dict(id='B')], set())


if __name__ == '__main__':
    unittest.main()
