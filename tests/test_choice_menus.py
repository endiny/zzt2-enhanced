"""Compare static argument recovery with independently documented menu calls."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from catalog_choice_menus import audit_file


class ChoiceMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.banquet = audit_file('M1_01_00.BIN')

    def test_fujimiya_three_options(self):
        menu = next(m for m in self.banquet['resolved'] if m['call_offset'] == 0x1cabc)
        self.assertEqual([r['record_offset'] for r in menu['options']], [0xa23a0, 0xa2400, 0xa2440])
        self.assertEqual([r['mes_id'] for r in menu['options']],
                         ['MES_01_01_00_898_EVE', 'MES_01_01_00_901_EVE', 'MES_01_01_00_903_EVE'])

    def test_five_existing_two_option_calls_and_delay_slot(self):
        expected = {0xd628: [0xa40a0, 0xa40c0], 0xd724: [0xa4140, 0xa4160],
                    0xd8f4: [0xa41c0, 0xa41e0], 0xcaa4: [0xa4480, 0xa44a0],
                    0x13730: [0xa4620, 0xa4640]}
        by_call = {m['call_offset']: m for m in self.banquet['resolved']}
        for call, records in expected.items():
            self.assertEqual([r['record_offset'] for r in by_call[call]['options']], records)
            self.assertEqual(by_call[call]['argument_values'][2], 0)

    def test_four_option_calls_not_truncated_to_three(self):
        menus = audit_file('M1_01_01.BIN')['resolved'] + audit_file('M1_01_05.BIN')['resolved']
        self.assertTrue(any(m['option_count'] == 4 for m in menus))
        for menu in menus:
            self.assertEqual(menu['argument_values'][menu['option_count']], 0)


if __name__ == '__main__':
    unittest.main()
