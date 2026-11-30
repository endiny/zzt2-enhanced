"""Verify real ELF/caller-stack options, plus broken proof rejection."""
import copy
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_segment_choice_extensions import audit, resolve, verify_callee, DELTA
from catalog_choice_menus import audit_file
from check_segment_sources import source


class ChoiceExtensionTests(unittest.TestCase):
    def test_s03_seventh_option_and_stack_terminator(self):
        result = audit('S03')
        self.assertEqual(result['unresolved'], [])
        menu = result['extended_resolved'][0]
        self.assertEqual(menu['option_count'], 7)
        self.assertEqual(menu['stack_slots_including_terminator'], 2)
        self.assertEqual(menu['options'][-1]['key'], 'M1_05_00.BIN:record@0x0002D350')
        self.assertEqual(menu['options'][-1]['jp'], 'ここぞとばかりに抱きしめる')

    def test_s02_external_options_from_elf(self):
        result = audit('S02')
        self.assertEqual(len(result['extended_resolved']), 2)
        self.assertEqual(result['unresolved'], [])
        self.assertEqual([r['jp'] for r in result['extended_resolved'][0]['options']], ['追加する', 'やめておく'])
        self.assertTrue(all(r['file'] == 'SLPS_256.06' for r in result['extended_resolved'][0]['options']))

    def test_callee_frame_change_invalidates_stack_proof(self):
        elf = bytearray(source('jp', 'disc/SLPS_256.06'))
        struct.pack_into('<I', elf, 0x1D2F00 - DELTA, 0x27BDFF80)
        with self.assertRaisesRegex(ValueError, 'callee changed'):
            verify_callee(elf)

    def test_unknown_stack_slot_rejected(self):
        evidence = copy.deepcopy(audit_file('M1_05_00.BIN')['unresolved'][0])
        # Replace SD v1,0(sp), eliminating proof of the seventh option.
        raw = bytearray.fromhex(evidence['code_hex'])
        struct.pack_into('<I', raw, 8, 0)
        evidence['code_hex'] = raw.hex()
        overlay = source('jp', 'archives/ROOT/OVERLAY/DISC/M1_05_00.BIN')
        with self.assertRaisesRegex(ValueError, 'Unresolved caller stack'):
            resolve(evidence, overlay, source('jp', 'disc/SLPS_256.06'))

    def test_partial_store_does_not_leave_stale_stack_proof(self):
        evidence = copy.deepcopy(audit_file('M1_05_00.BIN')['unresolved'][0])
        raw = bytearray.fromhex(evidence['code_hex'])
        # SWL v1,0(sp) cannot establish an eight-byte argument slot.
        struct.pack_into('<I', raw, 8, 0xABA30000)
        evidence['code_hex'] = raw.hex()
        overlay = source('jp', 'archives/ROOT/OVERLAY/DISC/M1_05_00.BIN')
        with self.assertRaisesRegex(ValueError, 'caller store'):
            resolve(evidence, overlay, source('jp', 'disc/SLPS_256.06'))


if __name__ == '__main__':
    unittest.main()
