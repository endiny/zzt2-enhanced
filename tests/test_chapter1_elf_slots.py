"""Bounded ELF extensions must not consume a neighbour or relocate starts."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from compile_chapter1_elf_slots import bounded_end
from repack_strings import repack_pool


class ElfSlotTests(unittest.TestCase):
    def test_zero_padding_stops_at_next_boundary(self):
        data = b'\0' * 0x100 + b'abc\0' + b'\0' * 0x100
        self.assertEqual(bounded_end(data, 0x100, 'abc'), 0x110)

    def test_next_nonzero_byte_is_never_consumed(self):
        data = b'\0' * 0x100 + b'abc\0\0\0next\0'
        self.assertEqual(bounded_end(data, 0x100, 'abc'), 0x106)
        with self.assertRaisesRegex(ValueError, 'source text'):
            bounded_end(data, 0x100, 'abd')

    def test_longer_target_keeps_original_va_and_all_neighbor_bytes(self):
        raw = bytearray(0x400)
        raw[:7] = b'\x7fELF\x01\x01\x01'
        struct.pack_into('<I', raw, 28, 0x34)
        struct.pack_into('<8I', raw, 0x34, 1, 0x80, 0x100000, 0x100000, 0x380, 0x380, 7, 128)
        raw[0x200:0x203] = 'あ'.encode('cp932') + b'\0'
        raw[0x210:0x219] = b'neighbor\0'
        struct.pack_into('<I', raw, 0x100, 0x100180)
        end = bounded_end(raw, 0x200, 'あ')
        pool = dict(container='elf', start=0x200, end=end, alignment=8,
                    reference_min_offset=0x100, reference_offsets=[0x100])
        entry = dict(id='item', offset=0x200, expected_jp='あ', target_en='Longer name', pointer_offsets=[0x100])
        patched, _, report = repack_pool(bytes(raw), pool, [entry])
        self.assertEqual(report['mapping'], [dict(old_offset=0x200, new_offset=0x200)])
        self.assertEqual(patched[:0x200], raw[:0x200])
        self.assertEqual(patched[end:], raw[end:])
        self.assertEqual(patched[0x200:0x20c], b'Longer name\0')


if __name__ == '__main__':
    unittest.main()
