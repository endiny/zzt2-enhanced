import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_remaining_tug_sources import checked_authority_paths, live_baseline_entry, read, verify_partition


class RemainingScopeTests(unittest.TestCase):
    def setUp(self):
        self.scope = dict(entries=[dict(file='file', pointer_offset=i) for i in (4, 8, 12)])
        self.new = [dict(file='file', pointer_offsets=[4])]
        self.preserved = [dict(file='file', pointer_offsets=[8])]
        self.old = [dict(file='file', pointer_offsets=[12])]

    def test_explicit_three_way_partition(self):
        assigned, new = verify_partition(self.scope, self.new, self.preserved, self.old)
        self.assertEqual((len(assigned), len(new)), (3, 1))

    def test_missing_record_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'missing or extended'):
            verify_partition(self.scope, self.new, [], self.old)

    def test_preserved_record_cannot_also_be_translated(self):
        with self.assertRaisesRegex(ValueError, 'partitions overlap'):
            verify_partition(self.scope, self.new, self.new, self.old)

    def test_historical_item_text_does_not_override_current_authority(self):
        entry = copy.deepcopy(next(r for r in read('analysis/segmentation/candidate_plan.json')['entries'] if r['category']=='item_field'))
        entry['target_en'] = 'STALE TEXT MUST NOT WIN'
        self.assertNotEqual(live_baseline_entry(entry), entry['target_en'])

    def test_untyped_common_baseline_resolves_live_authority(self):
        entry = copy.deepcopy(read('translation/plan/en_common_text_review_checkpoint.json')['entries'][0])
        entry['target_en'] = 'STALE TEXT MUST NOT WIN'
        self.assertNotEqual(live_baseline_entry(entry), entry['target_en'])

    def test_checked_external_authorities_are_included_in_snapshot(self):
        paths = checked_authority_paths(read('translation/segments/T01/manifest.json'))
        paths |= checked_authority_paths(read('translation/segments/U01/manifest.json'))
        self.assertTrue({'translation/scenes/area01_banquet.json',
                         'translation/chapter1/area01_unmarked.json',
                         'translation/chapter1/area01_unmarked_shared.json',
                         'translation/chapter1/resource_item_candidates.json',
                         'translation/scenes/memory_card_messages.json'} <= paths)


if __name__ == '__main__':
    unittest.main()
