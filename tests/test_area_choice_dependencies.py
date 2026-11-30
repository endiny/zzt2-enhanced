"""Recorded candidates must retain original code and precise pointer metadata."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_area_choice_dependencies as checker


class AreaChoiceDependenciesTests(unittest.TestCase):
    def mutated(self, mutation):
        path = 'translation/segments/A01/choice-dependency-evidence.json'
        real_read = checker.read
        changed = copy.deepcopy(real_read(path))
        mutation(changed)
        with patch.object(checker, 'read', side_effect=lambda p: changed if p == path else real_read(p)):
            return checker.audit()

    def test_current_evidence_and_reject_changed_call(self):
        result = checker.audit()
        self.assertEqual((result['call_count'], result['unique_candidate_keys'], result['ambiguous_calls']),
                         (12, 16, 1))
        self.assertFalse(result['loaded_overlay_execution_verified'])
        def mutation(data):
            data['calls'][0]['code_hex'] = '00' + data['calls'][0]['code_hex'][2:]
        with self.assertRaisesRegex(ValueError, 'Recorded call differs'):
            self.mutated(mutation)

    def test_reject_changed_candidate_pointer(self):
        def mutation(data):
            data['calls'][0]['candidates'][0]['options'][0]['pointer_offset'] += 4
        with self.assertRaisesRegex(ValueError, 'Candidate pointer metadata differs'):
            self.mutated(mutation)
