"""Check rejection of translation corruption against actual immutable source records."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import chapter1_text as chapter


class ChapterSourceTests(unittest.TestCase):
    def run_entry(self, target, source_override=None, duplicate=None, ascii_evidence=None):
        reader = chapter.read_json
        row = next(r for r in reader('analysis/text/jp_messages.json')
                   if r['file'] == 'M1_01_00.BIN' and r['id'] == 'MES_01_01_00_123_EVE')
        entry = dict(file=row['file'], id=row['id'], expected_jp=source_override or row['text'], target_en=target)
        if ascii_evidence:
            entry['source_ascii_evidence'] = ascii_evidence

        def read(path):
            if path == 'translation/chapter1/manifest.json':
                return dict(scene_sources=['test_scene'] if duplicate else [],
                            source_scopes=[dict(files=[row['file']])], limitations=[])
            if path == 'translation/dialogue/intro_probe.json':
                return dict(entries=[entry])
            if path == 'test_scene':
                return dict(source_file=row['file'], entries=[dict(id=row['id'], jp=row['text'],
                            target_en=duplicate, meaning_status='meaning_checked')])
            return reader(path)

        with patch.object(chapter, 'read_json', side_effect=read):
            return chapter.collect(write=False)

    def test_original_placeholder_survives_long_unwrapped_translation(self):
        result = self.run_entry('[PIL,1], guide the guests in the atrium back to the hall. ' + 'Full meaning. ' * 20)
        self.assertEqual(result['prepared_mes'], 1)

    def test_missing_or_us_placeholder_rejected(self):
        for target in ['Guide the guests.', '[PIF,1], guide the guests.']:
            with self.subTest(target=target), self.assertRaisesRegex(ValueError, 'commands/placeholders changed'):
                self.run_entry(target)

    def test_modified_japanese_source_rejected(self):
        with self.assertRaisesRegex(ValueError, 'JP source text differs'):
            self.run_entry('[PIL,1], guide the guests.', source_override='Changed source')

    def test_conflicting_scene_and_probe_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Conflicting translation'):
            self.run_entry('[PIL,1], guide the guests.', duplicate='[PIL,1], abandon the guests.')

    def test_wrong_ascii_brand_evidence_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Original ASCII evidence differs'):
            self.run_entry('[PIL,1], guide the guests.', ascii_evidence=[
                dict(file='M1_01_00.BIN', offset=0xe8bc0, expected_ascii='Invented brand reading', pointer_offsets=[0x92400])])


if __name__ == '__main__':
    unittest.main()
