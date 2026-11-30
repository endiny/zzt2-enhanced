"""Candidate aggregation must distinguish file identities and flag pointer conflicts."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import plan_segment_candidate as candidate


class CandidateTests(unittest.TestCase):
    def plan(self, second_file, second_target):
        records = [dict(segment='S01', source='AGENTS.md', category='unmarked',
            key='A:record@0x100', file='A.BIN', pointer_offsets=[0x104], target_en='First.'),
            dict(segment='S02', source='AGENTS.md', category='unmarked',
            key='B:record@0x100', file=second_file, pointer_offsets=[0x104], target_en=second_target)]
        with patch.object(candidate, 'check', return_value=dict(encoding_blockers=[])), \
             patch.object(candidate, 'rows', return_value=records):
            return candidate.plan(['test'])

    def test_same_offset_in_different_overlays_is_not_conflict(self):
        report = self.plan('B.BIN', 'Second.')
        self.assertEqual(report['pointer_conflicts'], [])
        self.assertEqual(report['unique_pointer_fields'], 2)

    def test_same_global_field_different_targets_is_conflict(self):
        report = self.plan('A.BIN', 'Second.')
        self.assertEqual(len(report['pointer_conflicts']), 1)
        self.assertEqual(report['pointer_conflicts'][0]['pointer_offset'], 0x104)
        self.assertEqual(report['unique_pointer_fields'], 1)


if __name__ == '__main__':
    unittest.main()
