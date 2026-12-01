import copy
import struct
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import en_catalog as catalog
from prepare_title_card import prepare_title_card


class TitleCardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files, cls.report = prepare_title_card()

    def test_two_native_copies_and_no_changes_outside_payload(self):
        payloads = []
        for item in self.report['archives']:
            old = (catalog.ROOT/'extracted/jp/archives/ROOT'/item['file']).read_bytes()
            new = self.files[item['file']]
            start, end = item['offset']+item['start'], item['offset']+item['end']
            self.assertEqual(len(old), len(new))
            self.assertEqual(old[:start], new[:start])
            self.assertEqual(old[end:], new[end:])
            payloads.append(new[start:end])
        self.assertEqual(len(payloads), 6)
        self.assertEqual(payloads[0], payloads[1])

    def test_header_crop_transparency_and_occupation_band(self):
        for item in self.report['archives']:
            data = self.files[item['file']]
            at = item['offset']
            self.assertEqual(struct.unpack_from('<HH', data, at+36), (370, 224))
            stride = 370//2 if data[at+35]==4 else 370
            pixels = data[at+64:at+64+stride*224]
            palette = data[at+64+len(pixels):at+64+len(pixels)+64]
            self.assertEqual(palette[3], 0)
            self.assertEqual(set(pixels[104*stride:194*stride]), {0})
            self.assertTrue(any(pixels[194*stride:212*stride]))
        for item in self.report['placements']:
            if item['unit'].endswith(('TITLE', 'SUBTITLE')):
                self.assertLessEqual(item['y']+item['height']+1, 104)

    def test_PO_wording_is_the_only_translation_source(self):
        _, _, rows = catalog.load()
        for item in self.report['placements']:
            self.assertEqual(item['text'], rows[item['unit']].msgstr)

    def test_oversized_PO_edit_fails_instead_of_clipping(self):
        index, profiles, rows = catalog.load()
        rows = copy.deepcopy(rows)
        rows['graphics/title_card::TITLE'].msgstr = 'W'*200
        with patch('prepare_title_card.catalog.load', return_value=(index, profiles, rows)):
            with self.assertRaisesRegex(ValueError, 'exceeds native atlas'):
                prepare_title_card()


if __name__ == '__main__':
    unittest.main()
