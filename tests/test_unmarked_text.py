"""Guard source bindings, commands and the previously missed 0x0102 choices."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_unmarked_text import read, source_data, verify


class UnmarkedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = source_data()
        queue = read('analysis/chapter1/unmarked_worklist.json')
        cls.tutorial = next(r for r in queue if r['file'] == 'M1_01_00.BIN' and r['record_offset'] == 0x9e8e0)
        cls.choice = next(r for r in queue if r['file'] == 'M1_01_00.BIN' and r['record_offset'] == 0x9eaa0)

    def entry(self, original, target):
        row = copy.deepcopy(original)
        candidate = row.pop('source_en_candidate')
        row.update(target_en=target, meaning_status='draft', build_status='not_integrated',
                   source_en=candidate['text'], source_en_record_offset=candidate['pointer_offset'] - 4,
                   source_en_offset=candidate['offset'], source_en_pointer_offsets=[candidate['pointer_offset']],
                   source_en_raw_hex=candidate['raw_hex'], source_en_pair_status='test_source_binding')
        return row

    def check(self, rows, queue):
        return verify([('test', dict(entries=rows))], self.data, queue=queue)

    def test_choice_flag_0102_is_retained(self):
        row = self.entry(self.choice, 'Yes, certainly.')
        result = self.check([row], [self.choice])
        self.assertEqual(result['records'], 1)

    def test_missing_choice_not_hidden_by_old_mask(self):
        row = self.entry(self.tutorial, '[C,5]Press the Action button ([C,4]Circle[C,5]) to hold the cart.')
        with self.assertRaisesRegex(ValueError, 'coverage incomplete'):
            self.check([row], [self.tutorial, self.choice])

    def test_missing_japanese_colour_command_rejected(self):
        row = self.entry(self.tutorial, 'Press Circle to hold the cart.')
        with self.assertRaisesRegex(ValueError, 'JP commands changed'):
            self.check([row], [self.tutorial])

    def test_wrong_us_source_rejected(self):
        row = self.entry(self.choice, 'Yes, certainly.')
        row['source_en'] = 'Invented source text'
        with self.assertRaisesRegex(ValueError, 'US text differs'):
            self.check([row], [self.choice])

    def test_duplicate_record_rejected(self):
        row = self.entry(self.choice, 'Yes, certainly.')
        with self.assertRaisesRegex(ValueError, 'duplicate key'):
            self.check([row, row], [self.choice])

    def test_changed_jp_pointer_binding_rejected(self):
        row = self.entry(self.choice, 'Yes, certainly.')
        row['offset'] += 1
        with self.assertRaisesRegex(ValueError, 'JP source binding differs'):
            self.check([row], [self.choice])


if __name__ == '__main__':
    unittest.main()
