import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_global_segment_sources import check, read


class GlobalSegmentSourceTests(unittest.TestCase):
    def setUp(self):
        self.manifest = read('translation/segments/G03-W/manifest.json')
        self.card = read(self.manifest['source'])

    def test_complete_scope_and_external_authorities(self):
        report = check('G03-W', self.manifest, self.card)
        self.assertEqual((report['local_entries'], report['external_authorities']), (42, 9))
        self.assertFalse(report['runtime_verified'])

    def test_missing_key_cannot_shrink_range(self):
        key = self.card['entries'].pop()['key']
        self.manifest['required_keys'].remove(key)
        with self.assertRaisesRegex(ValueError, 'ranges and keys differ'):
            check('G03-W', self.manifest, self.card)

    def test_source_pointer_is_exact(self):
        self.card['entries'][0]['pointer_offsets'][0] += 4
        with self.assertRaisesRegex(ValueError, 'Original ELF binding differs'):
            check('G03-W', self.manifest, self.card)

    def test_US_pointer_is_exact(self):
        self.card['entries'][0]['source_en_pointer_offsets'][0] += 4
        with self.assertRaises((ValueError, UnicodeError)):
            check('G03-W', self.manifest, self.card)

    def test_dynamic_substitution_cannot_be_removed(self):
        row = next(r for r in self.card['entries'] if '[WPI]' in r['jp'])
        row['target_en'] = row['target_en'].replace('[WPI]', 'fuel')
        with self.assertRaisesRegex(ValueError, 'Command order differs'):
            check('G03-W', self.manifest, self.card)

    def test_original_metadata_is_exact(self):
        self.card['entries'][0]['original_record_hex'] = '00' * 32
        with self.assertRaisesRegex(ValueError, 'Original metadata differs'):
            check('G03-W', self.manifest, self.card)

    def test_preserved_originals_are_not_counted_as_translations(self):
        report = check('G03-G')
        self.assertEqual(report['local_entries'], 71)
        self.assertEqual(len(report['original_records_preserved_without_new_target']), 2)

    def test_preserved_original_bytes_cannot_be_changed(self):
        manifest = read('translation/segments/G03-G/manifest.json')
        manifest['preserved_original_records'][0]['jp_raw_hex'] = '41'
        with self.assertRaisesRegex(ValueError, 'Preserved original record differs'):
            check('G03-G', manifest, read(manifest['source']))

    def test_whitespace_exception_cannot_hide_nonblank_source(self):
        self.card['entries'][0]['target_en'] = ' '
        self.card['entries'][0]['source_blank_intentionally_preserved'] = True
        with self.assertRaisesRegex(ValueError, 'Empty translation'):
            check('G03-W', self.manifest, self.card)


if __name__ == '__main__':
    unittest.main()
