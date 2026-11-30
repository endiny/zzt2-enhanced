"""Data-integrity checks for relocating strings without touching code or BSS."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from repack_strings import repack_pool


class RepackTests(unittest.TestCase):
    def fixture(self):
        data = bytearray(0x200)
        data[:4] = b'MWo3'
        struct.pack_into('<III', data, 8, 0x100000, 0x40, 0x180)
        data[0x100:0x103] = 'あ'.encode('cp932') + b'\0'
        data[0x120:0x126] = b'MES_A\0'
        struct.pack_into('<II', data, 0x80, 0x100100, 0x100120)
        entry = dict(id='MES_A', offset=0x100, expected_jp='あ',
                     pointer_offsets=[0x80], target_en='A longer English line\nthat exceeds the old slot.')
        pool = dict(start=0x100, end=0x180, alignment=8)
        return bytes(data), pool, entry

    def test_long_text_preserves_other_string_and_header(self):
        original, pool, entry = self.fixture()
        patched, _, report = repack_pool(original, pool, [entry])
        self.assertEqual(patched[:0x80], original[:0x80])
        self.assertEqual(len(patched), len(original))
        new_text = struct.unpack_from('<I', patched, 0x80)[0] - 0x100000
        new_id = struct.unpack_from('<I', patched, 0x84)[0] - 0x100000
        self.assertEqual(patched[new_text:patched.index(0, new_text)].decode('ascii'), entry['target_en'])
        self.assertEqual(patched[new_id:new_id+6], b'MES_A\0')
        self.assertEqual(original[0x100:0x103], 'あ'.encode('cp932') + b'\0')
        self.assertEqual(report['references'], 2)

    def test_reference_to_interior_is_rejected(self):
        original, pool, entry = self.fixture()
        modified = bytearray(original)
        struct.pack_into('<I', modified, 0x88, 0x100101)
        with self.assertRaisesRegex(ValueError, 'padding or interior'):
            repack_pool(bytes(modified), pool, [entry])

    def test_unaligned_reference_is_rejected(self):
        original, pool, entry = self.fixture()
        modified = bytearray(original)
        struct.pack_into('<I', modified, 0x89, 0x100100)
        with self.assertRaisesRegex(ValueError, 'unaligned'):
            repack_pool(bytes(modified), pool, [entry])

    def test_overflow_is_rejected(self):
        original, pool, entry = self.fixture()
        entry['target_en'] = '\n'.join(['x' * 30] * 4)
        with self.assertRaisesRegex(ValueError, 'overflow'):
            repack_pool(original, pool, [entry])

    def test_code_reference_is_rejected(self):
        original, pool, entry = self.fixture()
        modified = bytearray(original)
        struct.pack_into('<II', modified, 0x40, 0x3c040010, 0x24840100)
        with self.assertRaisesRegex(ValueError, 'Code directly addresses'):
            repack_pool(bytes(modified), pool, [entry])

    def elf_fixture(self):
        data = bytearray(0x400)
        data[:7] = b'\x7fELF\x01\x01\x01'
        struct.pack_into('<I', data, 28, 0x34)
        struct.pack_into('<8I', data, 0x34, 1, 0x80, 0x100000, 0x100000, 0x380, 0x380, 7, 128)
        data[0x200:0x203] = 'あ'.encode('cp932') + b'\0'
        data[0x220:0x226] = b'other\0'
        struct.pack_into('<II', data, 0x100, 0x100180, 0x1001a0)
        pool = dict(container='elf', start=0x200, end=0x280, alignment=4,
                    reference_min_offset=0x100, reference_offsets=[0x100, 0x104])
        entry = dict(id='ELF_TEST', offset=0x200, expected_jp='あ', pointer_offsets=[0x100],
                     target_en='A longer English string.')
        return bytes(data), pool, entry

    def test_elf_mapping_preserves_headers_and_neighbor(self):
        original, pool, entry = self.elf_fixture()
        patched, _, report = repack_pool(original, pool, [entry])
        self.assertEqual(original[:0x100], patched[:0x100])
        self.assertEqual(len(patched), len(original))
        offset = struct.unpack_from('<I', patched, 0x104)[0] - 0xfff80
        self.assertEqual(patched[offset:offset+6], b'other\0')
        self.assertEqual(report['references'], 2)

    def test_elf_direct_code_address_is_rejected(self):
        original, pool, entry = self.elf_fixture()
        modified = bytearray(original)
        struct.pack_into('<II', modified, 0x80, 0x3c040010, 0x24840180)
        with self.assertRaisesRegex(ValueError, 'ELF code-address'):
            repack_pool(bytes(modified), pool, [entry])

    def test_card_placeholder_change_is_rejected(self):
        original, pool, entry = self.fixture()
        modified = bytearray(original)
        modified[0x100:0x108] = b'<mn> KB\0'
        entry['expected_jp'], entry['target_en'] = '<mn> KB', '<mc> KB'
        with self.assertRaisesRegex(ValueError, 'commands/placeholders'):
            repack_pool(bytes(modified), pool, [entry])

    def test_hidden_third_news_line_is_rejected(self):
        original, pool, entry = self.fixture()
        entry['target_en'] = 'First line.\nSecond line.\nHidden third line.'
        entry['max_lines'] = 2
        with self.assertRaisesRegex(ValueError, 'visible line count'):
            repack_pool(original, pool, [entry])

    def test_color_controls_do_not_consume_visible_columns(self):
        original, pool, entry = self.fixture()
        modified = bytearray(original)
        jp = '[C,5]あ[C,15]'
        raw = jp.encode('cp932') + b'\0'
        modified[0x100:0x100+len(raw)] = raw
        entry.update(expected_jp=jp, target_en='[C,5]Hello[C,15]', max_line_length=5)
        patched, _, report = repack_pool(bytes(modified), pool, [entry])
        address = struct.unpack_from('<I', patched, 0x80)[0] - 0x100000
        self.assertEqual(patched[address:patched.index(0, address)], b'[C,5]Hello[C,15]')


if __name__ == '__main__':
    unittest.main()
