import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_name_segment_sources import ROOT, check, read


class NameSegmentSourceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = read(ROOT / 'translation/segments/G05-A/manifest.json')
        self.card = read(ROOT / self.manifest['source'])

    def test_original_full_scope(self):
        report = check('G05-A', self.manifest, self.card)
        self.assertEqual((report['character_records'], report['fields']), (13, 39))
        self.assertFalse(report['runtime_verified'])

    def test_wrong_original_pointer_is_rejected(self):
        self.card['entries'][0]['jp']['pointer_offset'] += 4
        with self.assertRaisesRegex(ValueError, 'Original binding differs'):
            check('G05-A', self.manifest, self.card)

    def test_missing_field_cannot_shrink_full_record_scope(self):
        key = self.card['entries'].pop()['key']
        self.manifest['required_keys'].remove(key)
        with self.assertRaisesRegex(ValueError, 'Incomplete full-record scope'):
            check('G05-A', self.manifest, self.card)

    def test_wrong_US_pair_is_rejected(self):
        self.card['entries'][0]['source_en'] = copy.deepcopy(self.card['entries'][3]['source_en'])
        with self.assertRaisesRegex(ValueError, 'Original binding differs'):
            check('G05-A', self.manifest, self.card)

    def test_changed_raw_hex_is_rejected(self):
        self.card['entries'][0]['jp']['raw_hex'] = '41'
        with self.assertRaisesRegex(ValueError, 'Original binding differs'):
            check('G05-A', self.manifest, self.card)


if __name__ == '__main__':
    unittest.main()
