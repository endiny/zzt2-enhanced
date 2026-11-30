"""Original item links and explicit exclusion of unmapped computer readers."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import audit_segment_item_links as links


class SegmentItemLinksTests(unittest.TestCase):
    def test_original_s01_static_links(self):
        report = links.audit('S01')
        self.assertEqual(len(report['links']), 2)
        self.assertFalse(report['non_inventory_documents'])
        self.assertTrue(all(not row['full_read_dispatch_executed'] for row in report['links']))

    def test_explicit_computer_reader_is_not_inventory_proof(self):
        original_read = links.read
        card = dict(documents=[dict(key='PC_TEST:mail', document_kind='computer_mail_candidate')])
        manifest = dict(item_source='fixture/computer.json')
        def read(path):
            if path == 'translation/segments/fixture/manifest.json':
                return manifest
            return card if path == 'fixture/computer.json' else original_read(path)
        with patch.object(links, 'read', side_effect=read):
            report = links.audit('fixture')
            self.assertEqual(report['links'], [])
            self.assertEqual(report['non_inventory_documents'][0]['binding_status'],
                             'computer_reader_and_script_dispatch_unconfirmed')
            invalid = copy.deepcopy(card)
            invalid['documents'][0].pop('document_kind')
            card = invalid
            with self.assertRaises(KeyError):
                links.audit('fixture')
