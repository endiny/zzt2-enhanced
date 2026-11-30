import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_item_subset_sources import check, read


class ItemSubsetSourceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = read('translation/segments/G04-A/manifest.json')
        self.card = read(self.manifest['source'])

    def test_exact_original_subset(self):
        report = check('G04-A', self.manifest, self.card)
        self.assertEqual((report['item_definitions'], report['fields']), (40, 80))
        self.assertIn('ITEM_0020.description', report['intentionally_empty_source_descriptions'])

    def test_missing_field_cannot_shrink_scope(self):
        self.manifest['required_keys'].pop()
        with self.assertRaisesRegex(ValueError, 'full-item scope'):
            check('G04-A', self.manifest, self.card)

    def test_wrong_original_model_is_rejected(self):
        self.card['items'][0]['jp_record']['model']['text'] = 'invented.imd'
        with self.assertRaisesRegex(ValueError, 'catalog binding differs'):
            check('G04-A', self.manifest, self.card)

    def test_wrong_metadata_is_rejected(self):
        self.card['items'][0]['us_record_hex'] = '00' * 76
        with self.assertRaisesRegex(ValueError, 'metadata differs'):
            check('G04-A', self.manifest, self.card)

    def test_empty_exception_cannot_hide_nonempty_original(self):
        self.card['items'][0]['source_empty_description_intentionally_preserved'] = True
        self.card['items'][0]['target_en']['description'] = ''
        with self.assertRaisesRegex(ValueError, 'False empty'):
            check('G04-A', self.manifest, self.card)

    def test_dynamic_command_cannot_be_removed(self):
        row = next(r for r in self.card['items'] if r['item_id'] == 251)
        row['target_en']['description'] = 'A full box.'
        with self.assertRaisesRegex(ValueError, 'Command order differs'):
            check('G04-A', self.manifest, self.card)


if __name__ == '__main__':
    unittest.main()
