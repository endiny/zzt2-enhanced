"""Native-slot reuse fails closed for aliases, code operands and changed bytes."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from native_mes_storage import plan, apply
from build_chapter1 import pointer_patch


class NativeMesStorageTests(unittest.TestCase):
    def fixture(self):
        data = bytearray(0x200)
        data[:4] = b'MWo3'
        struct.pack_into('<II', data, 8, 0x100000, 0x40)
        jp = 'あいうえお'
        data[0x100:0x10b] = jp.encode('cp932') + b'\0'
        struct.pack_into('<I', data, 0x80, 0x100100)
        entry = dict(file='M1_TEST.BIN', id='MES_TEST', kind='message', offset=0x100,
                     expected_jp=jp, target_en='Hi.', pointer_offsets=[0x80])
        return data, entry

    def test_reuses_exact_slot_without_resizing_or_touching_tail_code_or_header(self):
        original, entry = self.fixture()
        slots = plan(original, [entry])
        self.assertEqual(len(slots), 1)
        patched, refs = pointer_patch(original, [entry], {}, local_addresses={'MES_TEST': 0x100100})
        result = apply(patched, original, slots)
        self.assertEqual(refs, [0x80])
        self.assertEqual(len(result), len(original))
        self.assertEqual(result[0x100:0x104], b'Hi.\0')
        self.assertEqual(result[:0x100], original[:0x100])
        self.assertEqual(result[0x104:], original[0x104:])

    def test_unknown_or_interior_pointer_prevents_reuse(self):
        for address in (0x100100, 0x100102):
            original, entry = self.fixture()
            struct.pack_into('<I', original, 0x84, address)
            self.assertEqual(plan(original, [entry]), [])

    def test_all_aliases_must_be_selected_and_have_identical_targets(self):
        original, entry = self.fixture()
        struct.pack_into('<I', original, 0x84, 0x100100)
        alias = dict(entry, id='MES_ALIAS', pointer_offsets=[0x84])
        self.assertEqual(len(plan(original, [entry, alias])), 1)
        self.assertEqual(plan(original, [entry, dict(alias, target_en='No.')] ), [])

    def test_possible_code_operand_and_oversized_target_are_held(self):
        for word in (0x24840102, 0x78040102, 0x7c040102, 0xc4040102):
            original, entry = self.fixture()
            struct.pack_into('<I', original, 0x40, word)
            self.assertEqual(plan(original, [entry]), [])
        original, entry = self.fixture()
        self.assertEqual(plan(original, [dict(entry, target_en='Too long for this slot.')] ), [])
        self.assertEqual(plan(original, [dict(entry, kind='unmarked')] ), [])

    def test_guard_rejects_changed_source_and_conflicting_writes(self):
        original, entry = self.fixture()
        slots = plan(original, [entry])
        bad = bytearray(original)
        bad[0x100] ^= 1
        with self.assertRaisesRegex(ValueError, 'source guard'):
            plan(bad, [entry])
        with self.assertRaisesRegex(ValueError, 'guard/conflict'):
            apply(bad, original, slots)


if __name__ == '__main__':
    unittest.main()
