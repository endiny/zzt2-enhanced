"""Physical alias writes and ELF PT_LOAD safety for partial preview builds."""
import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_intro_probe import aggregate_aliases, elf_address, modify_in_place
from compile_chapter1_preview import wrap


class PreviewTests(unittest.TestCase):
    def edit(self, raw, entries):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'source.bin'
            path.write_bytes(raw)
            return modify_in_place(path, entries, hashlib.sha256(raw).hexdigest())

    def overlay(self):
        raw = bytearray(0x180)
        raw[:4] = b'MWo3'
        struct.pack_into('<I', raw, 8, 0x100000)
        raw[0x100:0x105] = 'あい'.encode('cp932') + b'\0'
        struct.pack_into('<II', raw, 0x80, 0x100100, 0x100100)
        entry = dict(id='MES_A', kind='message', offset=0x100, expected_jp='あい', target_en='Hi',
                     pointer_offsets=[0x80], strict_original_capacity=True)
        return bytes(raw), entry

    def test_identical_aliases_write_once_and_keep_both_references(self):
        raw, a = self.overlay()
        b = dict(a, id='MES_B', pointer_offsets=[0x84])
        _, patched, edits = self.edit(raw, [a, b])
        self.assertEqual(len(edits), 1)
        self.assertEqual(edits[0]['alias_ids'], ['MES_A', 'MES_B'])
        self.assertEqual(patched[0x80:0x88], raw[0x80:0x88])
        self.assertEqual(patched[0x100:0x105], b'Hi\0\0\0')
        self.assertEqual(patched[0x105:], raw[0x105:])

    def test_contextual_alias_conflict_is_rejected(self):
        _, a = self.overlay()
        with self.assertRaisesRegex(ValueError, 'Conflicting shared-text'):
            aggregate_aliases([a, dict(a, id='MES_B', target_en='Bye')])

    def test_strict_capacity_does_not_take_zero_padding(self):
        raw, entry = self.overlay()
        with self.assertRaisesRegex(ValueError, 'slot has 5'):
            self.edit(raw, [dict(entry, target_en='Too long')])

    def elf(self):
        raw = bytearray(0x350100)
        raw[:7] = b'\x7fELF\x01\x01\x01'
        struct.pack_into('<I', raw, 28, 0x34)
        struct.pack_into('<HH', raw, 42, 32, 1)
        # Nonzero file offset ensures VA is not confused with a file offset.
        struct.pack_into('<8I', raw, 0x34, 1, 0x100, 0x100000, 0x100000,
                         len(raw) - 0x100, len(raw) + 0x100, 7, 0x100)
        offset, ref = 0x350000, 0x2c0000
        address = 0x100000 + offset - 0x100
        raw[offset:offset+5] = 'あい'.encode('cp932') + b'\0'
        struct.pack_into('<I', raw, ref, address)
        entry = dict(id='ITEM.name', kind='item_name', offset=offset, pointer_offsets=[ref],
                     expected_jp='あい', target_en='Hi', strict_original_capacity=True, elf_va=address)
        return bytes(raw), entry

    def test_elf_inplace_preserves_header_refs_and_padding(self):
        raw, entry = self.elf()
        _, patched, edits = self.edit(raw, [entry])
        off = entry['offset']
        self.assertEqual(patched[:off], raw[:off])
        self.assertEqual(patched[off:off+5], b'Hi\0\0\0')
        self.assertEqual(patched[off+5:], raw[off+5:])
        self.assertEqual(edits[0]['capacity'], 5)

    def test_elf_rejects_header_bss_and_wrong_va(self):
        raw, entry = self.elf()
        for offset in (0, len(raw)):
            with self.assertRaisesRegex(ValueError, 'PT_LOAD'):
                elf_address(raw, offset)
        with self.assertRaisesRegex(ValueError, 'VA/reference'):
            self.edit(raw, [dict(entry, elf_va=entry['offset'])])

    def test_elf_interior_raw_and_distant_hi_lo_references_are_rejected(self):
        raw, entry = self.elf()
        interior = entry['elf_va'] + 2
        modified = bytearray(raw)
        struct.pack_into('<I', modified, 0x2c0040, interior)
        with self.assertRaisesRegex(ValueError, 'interior string'):
            self.edit(bytes(modified), [entry])
        modified = bytearray(raw)
        low = interior & 65535
        high = (interior - (low if low < 32768 else low - 65536)) >> 16
        struct.pack_into('<I', modified, 0x100, 0x3c040000 | high)
        # Much farther than the old 128-byte local LUI window.
        struct.pack_into('<I', modified, 0x1000, 0x24840000 | low)
        with self.assertRaisesRegex(ValueError, 'interior string'):
            self.edit(bytes(modified), [entry])

    def test_elf_gp_relative_interior_reference_is_rejected(self):
        raw, entry = self.elf()
        modified = bytearray(raw)
        struct.pack_into('<I', modified, 32, 0x200)
        struct.pack_into('<HH', modified, 46, 40, 1)
        struct.pack_into('<10I', modified, 0x200, 0, 0x70000006, 0, 0, 0x300, 24, 0, 0, 4, 0)
        gp = entry['elf_va'] + 16
        struct.pack_into('<I', modified, 0x314, gp)
        low = (entry['elf_va'] + 2 - gp) & 65535
        struct.pack_into('<I', modified, 0x1000, 0x8f820000 | low)
        with self.assertRaisesRegex(ValueError, 'interior string'):
            self.edit(bytes(modified), [entry])

    def test_profiles_never_split_words_or_commands(self):
        self.assertEqual(wrap('[C,11]Meal[C,15] obtained.', 30, 1), '[C,11]Meal[C,15] obtained.')
        with self.assertRaisesRegex(ValueError, 'window_profile'):
            wrap('a' * 40, 39, 2)
        with self.assertRaisesRegex(ValueError, 'window_profile'):
            wrap('one two three', 7, 1)


if __name__ == '__main__':
    unittest.main()
