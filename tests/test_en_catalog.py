"""Full EN migration, source relocation and PO-authoritative build checks."""
import copy
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import en_catalog as catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.catalogs = self.base / 'catalogs'
        original_index = catalog.read(catalog.INDEX)
        original_recipe = catalog.read(catalog.RECIPE)
        active = next(e for e in original_recipe['entries'] if 'reporter_uniform' in e['unit'])
        self.key = active['unit']
        self.index = copy.deepcopy(original_index)
        self.index['units'] = {self.key: self.index['units'][self.key]}
        self.index['unresolved_binding_units'] = []
        unit = self.index['units'][self.key]
        self.index['sources'] = {unit['source']: self.index['sources'][unit['source']]}
        self.profiles = catalog.read(catalog.PROFILES)
        recipe = dict(original_recipe, entries=[active], executable_entries=[])
        source_po = catalog.polib.pofile(str(catalog.CATALOGS / unit['catalog']), encoding='utf-8')
        self.po = catalog.polib.POFile()
        self.po.metadata = source_po.metadata.copy()
        self.po.append(next(copy.deepcopy(r) for r in source_po if r.msgctxt == self.key))
        self.path = self.catalogs / unit['catalog']
        self.path.parent.mkdir(parents=True)
        self.po.metadata['X-Game-Metadata-SHA256'] = catalog.stamp(self.index, self.profiles, unit['catalog'])
        self.po.save(str(self.path))
        for name, value in [('index.json', self.index), ('profiles.json', self.profiles), ('recipe.json', recipe)]:
            catalog.dump(self.base / name, value)
        catalog.freeze_layouts(recipe, self.index, self.profiles, self.base / 'frozen.json')
        for name, value in [('INDEX', self.base / 'index.json'), ('PROFILES', self.base / 'profiles.json'),
                            ('RECIPE', self.base / 'recipe.json'), ('FROZEN', self.base / 'frozen.json'), ('OUTPUT', self.base / 'output')]:
            context = patch.object(catalog, name, value)
            context.start(); self.addCleanup(context.stop)
        # Catalog behavior is tested independently of local game inputs;
        # ResolverTests below exercise real parsing on a synthetic MWo3 file.
        resolver = patch.object(catalog.Resolver, 'resolve', return_value=(0x120, [0x84]))
        resolver.start(); self.addCleanup(resolver.stop)

    def save(self):
        self.po.save(str(self.path))

    def test_lossless_materialization_of_card(self):
        cards = catalog.materialize(self.catalogs)
        for name, data in cards.items():
            self.assertEqual(data, catalog.read(catalog.ROOT / name))

    def test_po_edit_is_materialized_without_changing_evidence(self):
        source = self.index['units'][self.key]['source']
        before = (catalog.ROOT / source).read_bytes()
        self.po[0].msgstr = 'A new translation.'; self.save()
        cards = catalog.materialize(self.catalogs)
        value = cards[source]
        for part in self.index['units'][self.key]['path']:
            value = value[part]
        self.assertEqual(value, 'A new translation.')
        self.assertEqual(before, (catalog.ROOT / source).read_bytes())

    def test_active_build_uses_po_and_rewraps(self):
        self.po[0].msgstr = 'This is a temporary sentence long enough to require a line break.'; self.save()
        spec, report = catalog.compile_current(self.catalogs)
        self.assertIn('\n', spec['entries'][0]['target_en'])
        self.assertEqual(report['changed_active_units'], [self.key])
        self.assertGreater(spec['entries'][0]['offset'], 0)

    def test_unknown_profile_blocks_active_edit(self):
        for profile in self.profiles.values():
            profile['rows'] = None
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
        self.po[0].msgstr = 'Changed.'; self.save()
        with self.assertRaisesRegex(ValueError, 'unknown window profile'):
            catalog.compile_current(self.catalogs)

    def test_new_profile_mode_cannot_bypass_layout_with_frozen_fingerprint(self):
        recipe = catalog.read(catalog.RECIPE)
        entry = recipe['entries'][0]
        entry['layout_mode'] = 'profile'
        self.po[0].msgstr = 'One two three four five six.'; self.save()
        entry['initial_normalized_sha256'] = catalog.sha(catalog.normalized(self.po[0].msgstr).encode('utf-8'))
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(columns=10, rows=5)
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.dump(catalog.RECIPE, recipe)
        catalog.sync_metadata(self.catalogs)
        spec, report = catalog.compile_current(self.catalogs)
        self.assertIn('\n', spec['entries'][0]['target_en'])
        self.assertEqual(spec['entries'][0]['max_line_length'], 10)
        self.assertEqual(report['explicitly_profiled_units'], [self.key])

    def test_new_profile_mode_rejects_unknown_even_for_unchanged_text(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'profile'
        catalog.dump(catalog.RECIPE, recipe)
        for profile in self.profiles.values():
            profile['rows'] = None
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'unknown window profile'):
            catalog.compile_current(self.catalogs)

    def test_explicit_candidate_recipe_is_used_without_replacing_current(self):
        original = catalog.RECIPE.read_bytes()
        recipe = catalog.read(catalog.RECIPE)
        recipe['name'] = 'candidate_recipe'
        candidate = self.base / 'candidate.json'
        catalog.dump(candidate, recipe)
        spec, _ = catalog.compile_current(self.catalogs, candidate)
        self.assertEqual(spec['name'], 'candidate_recipe')
        self.assertEqual(catalog.RECIPE.read_bytes(), original)

    def test_new_frozen_unit_cannot_inject_its_own_fingerprint(self):
        recipe = catalog.read(catalog.RECIPE)
        old_key = recipe['entries'][0]['unit']
        new_key = old_key + '_NEW_CONTEXT'
        self.index['units'][new_key] = self.index['units'].pop(old_key)
        self.po[0].msgctxt = new_key
        self.save()
        recipe['entries'][0]['unit'] = new_key
        catalog.dump(catalog.INDEX, self.index)
        catalog.dump(catalog.RECIPE, recipe)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'Unregistered or modified frozen'):
            catalog.compile_current(self.catalogs)

    def test_modified_frozen_whitespace_is_rejected(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['initial_whitespace'] = [' ']
        catalog.dump(catalog.RECIPE, recipe)
        with self.assertRaisesRegex(ValueError, 'Unregistered or modified frozen'):
            catalog.compile_current(self.catalogs)

    def test_changed_profile_forces_layout_for_unchanged_text(self):
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(rows=None)
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'unknown window profile'):
            catalog.compile_current(self.catalogs)

    def test_changed_profile_updates_output_bounds(self):
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(columns=20, rows=20)
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        spec, report = catalog.compile_current(self.catalogs)
        entry = spec['entries'][0]
        self.assertEqual(entry['max_line_length'], 20)
        self.assertEqual(entry['max_lines'], 20)
        self.assertIn(self.key, report['changed_active_units'])

    def test_recipe_cannot_reuse_unit_at_another_same_JP_selector(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'profile'
        recipe['entries'][0]['selector'] = dict(kind='jp_pointer_occurrences', occurrences=[999])
        catalog.dump(catalog.RECIPE, recipe)
        with self.assertRaisesRegex(ValueError, 'locator differs'):
            catalog.compile_current(self.catalogs)

    def test_unknown_layout_mode_is_rejected(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'skip_checks'
        catalog.dump(catalog.RECIPE, recipe)
        with self.assertRaisesRegex(ValueError, 'Unknown recipe layout mode'):
            catalog.compile_current(self.catalogs)

    def test_exact_layout_evidence_rejects_a_changed_target(self):
        profile = self.profiles[self.index['units'][self.key]['profile']]
        spec, _ = catalog.compile_current(self.catalogs)
        profile['approved_targets_sha256'] = {
            self.key: catalog.sha(spec['entries'][0]['target_en'].encode('utf-8'))}
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        catalog.compile_current(self.catalogs)
        self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
        self.po[0].msgstr = 'Changed.'
        self.save()
        with self.assertRaisesRegex(ValueError, 'does not approve this exact target'):
            catalog.compile_current(self.catalogs)

    def test_exact_layout_evidence_requires_group_and_recipe_settings(self):
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile['approved_targets_sha256'] = {'another-option': 'unused'}
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'complete unit group'):
            catalog.compile_current(self.catalogs)
        del profile['approved_targets_sha256']
        profile['required_recipe_settings'] = {'imenu_spacing_patch': 'unmatched-mode'}
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'requires recipe setting'):
            catalog.compile_current(self.catalogs)

    def test_native_choice_checks_last_quad_against_odd_byte_measurement(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'profile'
        catalog.dump(catalog.RECIPE, recipe)
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(columns=50, rows=1, imenu=False,
            native_choice_plain24=dict(grid_byte_columns=50, grid_rows=30))
        for size, fits in [(33, True), (32, False), (51, False)]:
            text = 'a' * size
            profile['approved_targets_sha256'] = {self.key: catalog.sha(text.encode())}
            catalog.dump(catalog.PROFILES, self.profiles)
            catalog.sync_metadata(self.catalogs)
            self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
            self.po[0].msgstr = text
            self.save()
            with self.subTest(size=size), patch.object(catalog, 'advances', return_value=iter([12]*size)):
                if fits:
                    catalog.compile_current(self.catalogs)
                else:
                    with self.assertRaises(ValueError):
                        catalog.compile_current(self.catalogs)

    def test_item_pixel_profile_checks_full_quad(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'profile'
        catalog.dump(catalog.RECIPE, recipe)
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(columns=18, rows=1, imenu=False,
            plain_ascii_pixels=dict(width_pixels=133, quad_width=15, step_x=15))
        for size, fits in [(11, True), (13, False)]:
            text = 'W' * size
            profile['approved_targets_sha256'] = {self.key: catalog.sha(text.encode())}
            catalog.dump(catalog.PROFILES, self.profiles)
            catalog.sync_metadata(self.catalogs)
            self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
            self.po[0].msgstr = text
            self.save()
            with self.subTest(size=size), patch.object(catalog, 'advances', return_value=iter([16]*size)):
                if fits:
                    catalog.compile_current(self.catalogs)
                else:
                    with self.assertRaisesRegex(ValueError, 'glyph quad exceeds panel'):
                        catalog.compile_current(self.catalogs)

    def test_automatic_grid_rejects_extra_page_native_symbol_and_wide_quad(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['entries'][0]['layout_mode'] = 'profile'
        catalog.dump(catalog.RECIPE, recipe)
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(columns=42, rows=2, imenu=False, required_units=[self.key],
            native_ascii_grid=dict(visible_bytes=42, rows=2, step_x=25,
                                   quad_width=24, viewport_width=525))
        for text, viewport, fits in [('A'*42+' '+'B'*42,525,True),
                                      ('A'*42+' '+'B'*42+' tail',525,False),
                                      ('A ○',525,False), ('A'*42,515,False)]:
            profile['native_ascii_grid']['viewport_width'] = viewport
            catalog.dump(catalog.PROFILES, self.profiles)
            catalog.sync_metadata(self.catalogs)
            self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
            self.po[0].msgstr = text
            self.save()
            with self.subTest(text=text, viewport=viewport):
                if fits:
                    catalog.compile_current(self.catalogs)
                else:
                    with self.assertRaises(ValueError):
                        catalog.compile_current(self.catalogs)

    def test_automatic_grid_requires_the_complete_cue_set(self):
        profile = self.profiles[self.index['units'][self.key]['profile']]
        profile.update(required_units=[self.key, 'missing-cue'], native_ascii_grid={})
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'exact cue set'):
            catalog.compile_current(self.catalogs)

    def test_group_hash_covers_member_assigned_another_profile(self):
        recipe = catalog.read(catalog.RECIPE)
        spec, _ = catalog.compile_current(self.catalogs)
        target_hash = catalog.sha(spec['entries'][0]['target_en'].encode('utf-8'))
        second_key = self.key + '_OTHER'
        self.index['units'][second_key] = copy.deepcopy(self.index['units'][self.key])
        profile_id = self.index['units'][self.key]['profile']
        self.profiles['other_profile'] = copy.deepcopy(self.profiles[profile_id])
        self.index['units'][second_key]['profile'] = 'other_profile'
        self.profiles[profile_id]['approved_targets_sha256'] = {
            self.key: target_hash, second_key: target_hash}
        second = copy.deepcopy(self.po[0])
        second.msgctxt = second_key
        second.msgstr = 'Changed.'
        self.po.append(second)
        self.save()
        recipe['entries'][0]['layout_mode'] = 'profile'
        recipe['entries'].append(dict(recipe['entries'][0], unit=second_key))
        catalog.dump(catalog.INDEX, self.index)
        catalog.dump(catalog.PROFILES, self.profiles)
        catalog.dump(catalog.RECIPE, recipe)
        catalog.sync_metadata(self.catalogs)
        with self.assertRaisesRegex(ValueError, 'Layout group evidence does not approve'):
            catalog.compile_current(self.catalogs)

    def test_experimental_layout_requires_opt_in_and_preserves_strict_units(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe.pop('allow_unverified_layout', None)
        recipe['entries'][0].update(layout_mode='playtest_unverified', playtest_layout=dict(method='single_line'))
        catalog.dump(catalog.RECIPE, recipe)
        with self.assertRaisesRegex(ValueError, 'explicit recipe opt-in'):
            catalog.compile_current(self.catalogs)
        recipe['allow_unverified_layout'] = True
        catalog.dump(catalog.RECIPE, recipe)
        with self.assertRaisesRegex(ValueError, 'cannot replace an existing strict'):
            catalog.compile_current(self.catalogs)

    def test_experimental_layout_is_explicitly_unverified(self):
        recipe = catalog.read(catalog.RECIPE)
        recipe['allow_unverified_layout'] = True
        recipe['entries'][0].update(layout_mode='playtest_unverified',
            playtest_layout=dict(method='pixel_words', width_pixels=80, quad_width=24, step_x=24))
        catalog.dump(catalog.RECIPE, recipe)
        catalog.dump(catalog.FROZEN, dict(units={}))
        self.index['units'][self.key]['profile'] = None
        catalog.dump(catalog.INDEX, self.index)
        catalog.sync_metadata(self.catalogs)
        self.po = catalog.polib.pofile(str(self.path), encoding='utf-8')
        self.po[0].msgstr = 'One two three four.'
        self.save()
        with patch('playtest_layout.advances', side_effect=lambda text: [12]*len(text)):
            spec, report = catalog.compile_current(self.catalogs)
        entry = spec['entries'][0]
        self.assertTrue(entry['layout_unverified'])
        self.assertFalse(entry['layout_assessment']['runtime_verified'])
        self.assertIn('\n', entry['target_en'])
        self.assertEqual(catalog.normalized(entry['target_en']), self.po[0].msgstr)
        self.assertEqual(report['unverified_playtest_units'], [self.key])

    def test_playtest_snapshot_rejects_changed_text_and_parser_approval(self):
        from playtest_layout import snapshot, restore, format_text
        settings = snapshot('One two three.', 'One\ntwo three.  ')
        self.assertEqual(restore('One two three.', settings), 'One\ntwo three.  ')
        with self.assertRaisesRegex(ValueError, 'stale'):
            restore('Changed.', settings)
        settings['parser_approved_target_sha256'] = 'invalid'
        with self.assertRaisesRegex(ValueError, 'parser approval'):
            format_text('One two three.', settings)

    def test_fuzzy_blocks_active_build(self):
        self.po[0].flags.append('fuzzy'); self.save()
        with self.assertRaisesRegex(ValueError, 'needs review'):
            catalog.compile_current(self.catalogs)

    def test_duplicate_and_missing_ids_fail(self):
        self.po.append(copy.deepcopy(self.po[0])); self.save()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            catalog.load(self.catalogs)
        self.po.clear(); self.save()
        with self.assertRaisesRegex(ValueError, 'Missing translation'):
            catalog.load(self.catalogs)

    def test_changed_original_fails_even_during_sync(self):
        self.po[0].msgid = 'Not the original'; self.save()
        with self.assertRaisesRegex(ValueError, 'JP original changed'):
            catalog.sync_metadata(self.catalogs)

    def test_profile_sync_preserves_target_and_review_comment(self):
        self.po[0].tcomment = 'Translator note'; self.po[0].flags.append('fuzzy'); self.save()
        for profile in self.profiles.values():
            if profile['rows']:
                profile['rows'] += 1
        catalog.dump(catalog.PROFILES, self.profiles)
        with self.assertRaisesRegex(ValueError, 'Stale metadata'):
            catalog.load(self.catalogs)
        catalog.sync_metadata(self.catalogs)
        row = catalog.load(self.catalogs)[2][self.key]
        self.assertEqual(row.tcomment, 'Translator note')
        self.assertEqual(row.msgstr, self.po[0].msgstr)
        self.assertIn('fuzzy', row.flags)

    def test_injected_command_and_control_byte_fail(self):
        for text in ['Bad [PIL,1]', 'Bad\x00text']:
            self.po[0].msgstr = text; self.save()
            with self.subTest(text=text), self.assertRaises(ValueError):
                catalog.validate(self.catalogs)

    def test_historical_context_targets_are_not_new_translation_units(self):
        card = dict(source_file='TEST.BIN', entries=[dict(key='one', jp='原文', target_en='Source',
            context_candidates=[dict(key='copy', jp='例', target_en='Historical copy')])])
        rows = list(catalog.record_fields(card))
        self.assertEqual([row['id'] for row in rows], ['one'])

    def test_migration_cannot_overwrite_catalogs(self):
        with self.assertRaisesRegex(ValueError, 'refusing to overwrite'):
            catalog.migrate(Path('nonexistent'))


class ResolverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'extracted/jp/disc/TEST.BIN'; self.path.parent.mkdir(parents=True)
        self.raw = bytearray(0x240)
        self.raw[:4] = b'MWo3'
        struct.pack_into('<II', self.raw, 8, 0x100000, 0x40)
        struct.pack_into('<III', self.raw, 0x80, 0x0100ffff, 0x100120, 0x100140)
        self.jp = '原文'
        self.raw[0x120:0x125] = self.jp.encode('cp932') + b'\0'
        self.raw[0x140:0x140+len(b'MES_TEST\0')] = b'MES_TEST\0'
        self.path.write_bytes(self.raw)
        context = patch.object(catalog, 'ROOT', self.root); context.start(); self.addCleanup(context.stop)

    def resolver(self):
        return catalog.Resolver({'TEST.BIN': dict(path='disc/TEST.BIN', sha256=catalog.sha(self.path.read_bytes()))})

    def test_mes_id_recomputes_offsets_after_relocation(self):
        resolver = self.resolver()
        selector = resolver.selector('TEST.BIN', self.jp, [0x84], 'MES_TEST')
        self.assertEqual(selector['kind'], 'mes_id')
        self.assertEqual(resolver.resolve('TEST.BIN', self.jp, selector), (0x120, [0x84]))
        self.raw[0x180:0x185] = self.jp.encode('cp932')+b'\0'
        struct.pack_into('<I', self.raw, 0x84, 0x100180)
        self.path.write_bytes(self.raw)
        self.assertEqual(self.resolver().resolve('TEST.BIN', self.jp, selector), (0x180, [0x84]))

    def test_occurrence_selector_recomputes_pointer_value(self):
        resolver = self.resolver()
        selector = resolver.selector('TEST.BIN', self.jp, [0x84], 'unmarked')
        self.assertNotIn('offset', selector)
        self.assertNotIn('pointer_offsets', selector)
        self.assertEqual(resolver.resolve('TEST.BIN', self.jp, selector), (0x120, [0x84]))

    def test_changed_original_sha_fails_before_resolving(self):
        resolver = self.resolver()
        self.path.write_bytes(self.path.read_bytes() + b'changed')
        with self.assertRaisesRegex(ValueError, 'Original file SHA differs'):
            resolver.resolve('TEST.BIN', self.jp, dict(kind='mes_id', id='MES_TEST'))

    def test_wrong_or_ambiguous_id_fails(self):
        with self.assertRaisesRegex(ValueError, 'Ambiguous/missing'):
            self.resolver().resolve('TEST.BIN', self.jp, dict(kind='mes_id', id='MES_MISSING'))


if __name__ == '__main__':
    unittest.main()
