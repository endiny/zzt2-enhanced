"""PO migration must preserve game bindings and reject unsafe collaborator edits."""
import copy
import gettext
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import po_pilot as pilot


class POPilotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'package'
        shutil.copytree(pilot.PACKAGE, self.path)

    def edit(self, name='reporter_uniform.po', index=0, **changes):
        path = self.path / name
        po = pilot.polib.pofile(str(path), encoding='utf-8')
        for key, value in changes.items():
            setattr(po[index], key, value)
        po.save(str(path))
        return po[index].msgctxt

    def compile(self):
        return pilot.compile_catalogs(self.path, check_sources=False)

    def test_all_units_and_nonpilot_fields_preserved(self):
        spec, report = self.compile()
        self.assertEqual(spec, pilot.read(self.path / 'baseline_spec.json'))
        self.assertEqual(report['units'], 1442)
        self.assertEqual(report['changed'], [])

    def test_standard_gettext_consumes_catalogs(self):
        for path in self.path.glob('*.po'):
            po = pilot.polib.pofile(str(path), encoding='utf-8')
            translations = gettext.GNUTranslations(io.BytesIO(po.to_binary()))
            for row in po:
                self.assertEqual(translations.pgettext(row.msgctxt, row.msgid), row.msgstr)

    def test_real_edit_rewraps_and_keeps_pointers_and_review_separate(self):
        key = self.edit(msgstr='This is a temporary test sentence that should wrap across several lines.')
        spec, report = self.compile()
        changed = report['changed']
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]['id'], key)
        self.assertIn('\n', changed[0]['after'])
        self.assertFalse(changed[0]['runtime_verified'])
        baseline = pilot.read(self.path / 'baseline_spec.json')
        for left, right in zip(pilot.all_entries(baseline), pilot.all_entries(spec)):
            if pilot.ident(left) == key:
                right = dict(right, target_en=left['target_en'])
            self.assertEqual(left, right)

    def test_source_change_rejected(self):
        self.edit(msgid='Changed Japanese source')
        with self.assertRaisesRegex(ValueError, 'JP original changed'):
            self.compile()

    def test_missing_placeholder_rejected(self):
        path = self.path / 'banquet_choices_examine.po'
        po = pilot.polib.pofile(str(path), encoding='utf-8')
        index = next(i for i, e in enumerate(po) if '[C,' in e.msgid)
        self.edit(path.name, index, msgstr='The item is here.')
        with self.assertRaisesRegex(ValueError, 'Commands/placeholders changed'):
            self.compile()

    def test_changed_long_text_blocked(self):
        self.edit(msgstr='Word ' * 100)
        with self.assertRaisesRegex(ValueError, 'needs_more_visible_rows'):
            self.compile()

    def test_unknown_profile_preserved_but_edit_blocked(self):
        self.edit('opening.po', msgstr='A test.')
        with self.assertRaisesRegex(ValueError, 'Window profile not established'):
            self.compile()

    def test_invalid_translation_states_blocked(self):
        for changes, message in [({'msgstr': ''}, 'Empty translation'),
                ({'flags': ['fuzzy']}, 'needs review'),
                ({'msgstr': 'Кириллица'}, 'ascii'),
                ({'msgstr': 'Bad\x00text'}, 'control character')]:
            with self.subTest(changes=changes):
                path = self.path / 'reporter_uniform.po'
                path.write_bytes((pilot.PACKAGE / path.name).read_bytes())
                self.edit(**changes)
                with self.assertRaisesRegex(ValueError, message):
                    self.compile()

    def test_duplicate_missing_unknown_and_obsolete_ids_blocked(self):
        path = self.path / 'reporter_uniform.po'
        original = path.read_bytes()
        for case in ('duplicate', 'missing', 'unknown', 'obsolete'):
            with self.subTest(case=case):
                path.write_bytes(original)
                po = pilot.polib.pofile(str(path), encoding='utf-8')
                if case == 'duplicate':
                    po.append(copy.deepcopy(po[0]))
                elif case == 'missing':
                    po.pop()
                elif case == 'unknown':
                    po[0].msgctxt = 'invented/unit'
                else:
                    po[0].obsolete = True
                po.save(str(path))
                with self.assertRaises(ValueError):
                    self.compile()

    def test_changed_frozen_baseline_blocked(self):
        path = self.path / 'baseline_spec.json'
        path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaisesRegex(ValueError, 'Frozen baseline changed'):
            self.compile()

    def test_stale_canonical_source_blocked(self):
        bindings = pilot.read(self.path / 'bindings.json')
        bindings['source_hashes'] = {'source.json': pilot.sha(b'old source')}
        pilot.dump(self.path / 'bindings.json', bindings)
        (Path(self.temp.name) / 'source.json').write_bytes(b'new source')
        with patch.object(pilot, 'ROOT', Path(self.temp.name)):
            with self.assertRaisesRegex(ValueError, 'Canonical source changed'):
                pilot.compile_catalogs(self.path)

    def test_distinct_contexts_with_same_jp_are_not_collapsed(self):
        _, _, _, rows = pilot.load_package(self.path, check_sources=False)
        texts = [r.msgid for r in rows.values()]
        self.assertLess(len(set(texts)), len(rows))
        self.assertEqual(len(rows), 1442)

    def test_catalog_language_guard(self):
        path = self.path / 'reporter_uniform.po'
        po = pilot.polib.pofile(str(path), encoding='utf-8')
        po.metadata['Language'] = 'ru'
        po.save(str(path))
        with self.assertRaisesRegex(ValueError, 'expected Language: en'):
            self.compile()

    def test_extra_catalog_cannot_silently_drop_work(self):
        (self.path / 'unexpected.po').write_bytes((self.path / 'opening.po').read_bytes())
        with self.assertRaisesRegex(ValueError, 'Catalog file set changed'):
            self.compile()

    def test_invalid_profile_blocked(self):
        profiles = pilot.read(self.path / 'profiles.json')
        for profile in profiles.values():
            profile['rows'] = -1
        pilot.dump(self.path / 'profiles.json', profiles)
        pilot.sync_metadata(self.path, check_sources=False)
        with self.assertRaisesRegex(ValueError, 'Invalid layout profile'):
            self.compile()

    def test_profile_sync_preserves_translations_fuzzy_and_translator_notes(self):
        self.edit(msgstr='Pending translator edit.', flags=['fuzzy'], tcomment='Keep this reviewer note.')
        profiles = pilot.read(self.path / 'profiles.json')
        for profile in profiles.values():
            if profile['rows']:
                profile['rows'] += 1
        pilot.dump(self.path / 'profiles.json', profiles)
        with self.assertRaisesRegex(ValueError, 'Stale catalog metadata'):
            self.compile()
        pilot.sync_metadata(self.path, check_sources=False)
        row = next(iter(pilot.catalog_entries(self.path / 'reporter_uniform.po').values()))
        self.assertEqual(row.msgstr, 'Pending translator edit.')
        self.assertEqual(row.tcomment, 'Keep this reviewer note.')
        self.assertIn('fuzzy', row.flags)
        self.assertIn('max-lines:5', row.flags)
        with self.assertRaisesRegex(ValueError, 'needs review'):
            self.compile()

    def test_sync_cannot_bless_changed_japanese(self):
        self.edit(msgid='Changed original')
        with self.assertRaisesRegex(ValueError, 'explicit rebase required'):
            pilot.sync_metadata(self.path, check_sources=False)

    def test_dynamic_command_budget_is_reserved(self):
        # Use the same production budget function as the existing EN compiler.
        self.assertEqual(pilot.measured('[C,11]A[C,15]'), 1)
        self.assertEqual(pilot.measured('[PIL,1]'), 20)
        path = self.path / 'banquet_choices_examine.po'
        po = pilot.polib.pofile(str(path), encoding='utf-8')
        index = next(i for i, e in enumerate(po) if '[PIL,1]' in e.msgid)
        self.edit(path.name, index, msgstr='[PIF,1], test.')
        with self.assertRaisesRegex(ValueError, 'Commands/placeholders changed'):
            self.compile()

    def test_merge_nonoverlapping_edits_and_detect_conflict(self):
        base = self.path / 'reporter_uniform.po'
        ours, theirs = self.path / 'ours.po', self.path / 'theirs.po'
        for path in (ours, theirs):
            path.write_bytes(base.read_bytes())
        self.edit('ours.po', 0, msgstr='Our edit.')
        self.edit('theirs.po', 1, msgstr='Their edit.')
        merged = pilot.merge_catalogs(base, ours, theirs)
        self.assertEqual(merged[0].msgstr, 'Our edit.')
        self.assertEqual(merged[1].msgstr, 'Their edit.')
        self.edit('theirs.po', 0, msgstr='Conflicting edit.')
        with self.assertRaisesRegex(ValueError, 'Concurrent translation conflict'):
            pilot.merge_catalogs(base, ours, theirs)

    def test_merge_preserves_po_escaping_and_japanese(self):
        base = self.path / 'reporter_uniform.po'
        ours, theirs = self.path / 'ours.po', self.path / 'theirs.po'
        for path in (ours, theirs):
            path.write_bytes(base.read_bytes())
        text = 'He said "test".\nA literal \\ is preserved.'
        self.edit('theirs.po', 0, msgstr=text)
        merged = pilot.merge_catalogs(base, ours, theirs)
        self.assertEqual(merged[0].msgstr, text)
        self.assertEqual(merged[0].msgid, pilot.catalog_entries(base)[merged[0].msgctxt].msgid)

    def test_safe_paths_and_init_overwrite_guard(self):
        with self.assertRaisesRegex(ValueError, 'Unsafe relative path'):
            pilot.safe_child(self.path, '../escape.po')
        with self.assertRaisesRegex(ValueError, 'inside build/po_pilot'):
            pilot.allowed_output(pilot.ROOT / 'build/build_spec.json')
        with self.assertRaisesRegex(ValueError, 'refusing to overwrite'):
            pilot.initialize(self.path / 'baseline_spec.json', self.path)


if __name__ == '__main__':
    unittest.main()
