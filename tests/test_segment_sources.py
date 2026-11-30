"""Mutation checks against original binaries; synthetic targets are not translations."""
import copy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_segment_sources as validator
from catalog_choice_menus import audit_file
from catalog_items import export_catalog
from find_text import messages


class SegmentSourcesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards = {}
        manifest = validator.read('translation/segments/S01/manifest.json')
        for name in ['manifest', 'scene', 'unmarked', 'items']:
            path = f'translation/segments/S01/{name}.json'
            cls.cards[path] = validator.read(path)
        # Actual two-file S02 source records, including a no-MES overlay.
        files = ['M1_03_00.BIN', 'M1_04_00.BIN']
        root = 'translation/segments/S02/'
        cls.multi = {root + 'manifest.json': dict(segment='S02',
            scene_sources=[root + 'scene.json'], unmarked_sources=[root + f + '.json' for f in files],
            item_source=root + 'items.json', required_item_keys=['ITEM_0035'], required_document_keys=[])}
        entries = []
        for file in files:
            jp = validator.source('jp', f'archives/ROOT/OVERLAY/DISC/{file}')
            records = messages(validator.ROOT / f'extracted/jp/archives/ROOT/OVERLAY/DISC/{file}')[0]
            for r in records:
                r = dict(r, file=file)
                entries.append(dict(file=file, id=r['id'], jp=r['text'], jp_record=r,
                    source_en=None, source_en_record=None, source_en_pair_status='unpaired_test_fixture',
                    target_en=cls.synthetic(r['text'])))
            rows = validator.structural_records(jp, file)
            for r in rows:
                r.update(target_en=cls.synthetic(r['jp']), source_en=None,
                         source_en_pair_status='unpaired_test_fixture')
            choices = [dict(file=file, call_offset=c['call_offset'],
                option_keys=[f'{file}:record@0x{o["record_offset"]:08X}' for o in c['options']])
                for c in audit_file(file)['resolved']]
            cls.multi[root + file + '.json'] = dict(segment='S02', source_file=file,
                                                   entries=rows, choice_groups=choices)
        cls.multi[root + 'scene.json'] = dict(segment='S02', entries=entries)
        original = next(r for r in export_catalog()['items'] if r['key'] == 'ITEM_0035')
        item = dict(key=original['key'], item_id=original['item_id'],
            global_table_index=original['jp']['index'], category=original['jp']['category'],
            model=original['jp']['model']['text'], record_offset=original['jp']['record_offset'],
            jp={}, source_en={}, fields={}, target_en={})
        for field in ('name', 'description'):
            item['jp'][field] = original['jp'][field]['text']
            item['source_en'][field] = original['source_en'][field]['text']
            item['fields'][field] = {k: original['jp'][field][k] for k in ('offset', 'pointer_offset')}
            item['target_en'][field] = cls.synthetic(item['jp'][field])
        cls.multi[root + 'items.json'] = dict(segment='S02', items=[item], documents=[])

    @staticmethod
    def synthetic(text):
        return 'Fixture ' + ' '.join(validator.COMMANDS.findall(text)) + ''.join(glyph * text.count(glyph) for glyph in sorted(validator.SOURCE_GLYPHS))

    def verify(self, cards, segment='S01'):
        real_read = validator.read
        with patch.object(validator, 'read', side_effect=lambda p: cards[p] if p in cards else real_read(p)):
            return validator.check(segment)

    def test_existing_s01(self):
        self.assertEqual(self.verify(self.cards)['mes'], 103)

    def prepared_external_fixture(self):
        cards = copy.deepcopy(self.multi)
        root = 'translation/segments/S02/'
        manifest = cards[root + 'manifest.json']
        mes = cards[root + 'scene.json']['entries'].pop(0)
        cards['translation/fixture/existing-mes.json'] = dict(source_file=mes['file'], groups=[dict(entries=[mes])])
        manifest['external_prepared_mes_dependencies'] = [dict(file=mes['file'], id=mes['id'],
            source='translation/fixture/existing-mes.json', text_pointer_offset=mes['jp_record']['text_pointer_offset'])]
        card = cards[root + 'M1_03_00.BIN.json']
        row = card['entries'].pop(0)
        cards['translation/fixture/existing-ui.json'] = dict(source_file=row['file'], entries=[dict(
            jp=row['jp'], jp_offset=row['offset'], pointer_offset=row['pointer_offsets'][0], target_en=row['target_en'])])
        manifest['external_prepared_unmarked_dependencies'] = [dict(file=row['file'], key=row['key'],
            source='translation/fixture/existing-ui.json', pointer_offsets=row['pointer_offsets'])]
        return cards

    def test_prepared_external_scope_exact_union(self):
        report = self.verify(self.prepared_external_fixture(), 'S02')
        self.assertEqual((report['external_prepared_mes'], report['external_prepared_unmarked']), (1, 1))

    def test_prepared_mes_wrong_pointer_rejected(self):
        cards = self.prepared_external_fixture()
        cards['translation/segments/S02/manifest.json']['external_prepared_mes_dependencies'][0]['text_pointer_offset'] += 4
        with self.assertRaisesRegex(ValueError, 'prepared authority'):
            self.verify(cards, 'S02')

    def test_prepared_unmarked_wrong_pointer_rejected(self):
        cards = self.prepared_external_fixture()
        cards['translation/segments/S02/manifest.json']['external_prepared_unmarked_dependencies'][0]['pointer_offsets'] = [0]
        with self.assertRaisesRegex(ValueError, 'ref pointer differs'):
            self.verify(cards, 'S02')

    def test_prepared_external_cannot_hide_missing_scope(self):
        cards = self.prepared_external_fixture()
        cards['translation/segments/S02/manifest.json']['external_prepared_unmarked_dependencies'] = []
        with self.assertRaisesRegex(ValueError, 'coverage is incomplete'):
            self.verify(cards, 'S02')

    def test_prepared_authority_JP_mutation_rejected(self):
        cards = self.prepared_external_fixture()
        cards['translation/fixture/existing-ui.json']['entries'][0]['jp'] = 'Wrong source'
        with self.assertRaisesRegex(ValueError, 'binding differs'):
            self.verify(cards, 'S02')

    def test_prepared_authority_command_mutation_rejected(self):
        cards = self.prepared_external_fixture()
        cards['translation/fixture/existing-ui.json']['entries'][0]['target_en'] += '[PL]'
        with self.assertRaisesRegex(ValueError, 'Command order differs'):
            self.verify(cards, 'S02')

    def document_link_cards(self):
        cards = copy.deepcopy(self.multi)
        corrected = validator.read('translation/segments/S08/items.json')
        item = copy.deepcopy(next(r for r in corrected['items'] if r['key'] == 'ITEM_0168'))
        doc = copy.deepcopy(next(r for r in corrected['documents'] if r['key'] == 'ITEM_0168:read'))
        cards['translation/segments/S02/items.json']['items'].append(item)
        cards['translation/segments/S02/items.json']['documents'].append(doc)
        manifest = cards['translation/segments/S02/manifest.json']
        manifest['required_item_keys'].append(item['key'])
        manifest['required_document_keys'].append(doc['key'])
        return cards

    def test_static_document_link_supports_non_model_item(self):
        result = self.verify(self.document_link_cards(), 'S02')
        self.assertEqual((result['items'], result['documents']), (2, 1))

    def test_wrong_document_association_is_rejected(self):
        cards = self.document_link_cards()
        cards['translation/segments/S02/items.json']['documents'][0]['record_offset'] += 32
        with self.assertRaisesRegex(ValueError, 'Document item association differs'):
            self.verify(cards, 'S02')

    def test_literal_document_payload_must_remain_exact(self):
        cards = copy.deepcopy(self.multi)
        corrected = validator.read('translation/segments/S07/items.json')
        doc = copy.deepcopy(next(r for r in corrected['documents'] if r['key'] == 'ITEM_0145:read'))
        self.assertTrue(doc['source_ascii_payload_preserved'])
        cards['translation/segments/S02/items.json']['documents'].append(doc)
        cards['translation/segments/S02/manifest.json']['required_document_keys'].append(doc['key'])
        self.assertEqual(self.verify(cards, 'S02')['documents'], 1)
        doc['target_en'] = ('1' if doc['target_en'][0] == '0' else '0') + doc['target_en'][1:]
        with self.assertRaisesRegex(ValueError, 'Encoded document payload changed'):
            self.verify(cards, 'S02')

    def test_external_document_uses_original_elf_binding(self):
        cards = copy.deepcopy(self.multi)
        cards['translation/segments/S02/manifest.json']['external_document_dependencies'] = [
            dict(key='ITEM_0109:read', source='translation/segments/S01/items.json')]
        self.assertEqual(self.verify(cards, 'S02')['external_documents'], 1)
        cards['translation/segments/S01/items.json'] = copy.deepcopy(self.cards['translation/segments/S01/items.json'])
        row = next(r for r in cards['translation/segments/S01/items.json']['documents'] if r['key'] == 'ITEM_0109:read')
        row['jp_raw_hex'] = '00'
        with self.assertRaisesRegex(ValueError, 'Document binding differs'):
            self.verify(cards, 'S02')

    def test_external_document_rejects_local_duplicate_and_missing_key(self):
        cards = copy.deepcopy(self.cards)
        manifest = cards['translation/segments/S01/manifest.json']
        manifest['external_document_dependencies'] = [dict(key='ITEM_0109:read', source='translation/segments/S01/items.json')]
        with self.assertRaisesRegex(ValueError, 'duplicated as local and external'):
            self.verify(cards)
        manifest['external_document_dependencies'][0]['key'] = 'ITEM_9999:read'
        with self.assertRaisesRegex(ValueError, 'Document dependency coverage differs'):
            self.verify(cards)

    def test_multiple_files_and_model_only_in_second_file(self):
        result = self.verify(self.multi, 'S02')
        self.assertEqual((result['mes'], result['unmarked']), (126, 108))
        self.assertEqual(len(result['unresolved_choice_calls']), 2)

    def test_omitted_no_mes_second_file(self):
        cards = copy.deepcopy(self.multi)
        cards['translation/segments/S02/manifest.json']['unmarked_sources'].pop()
        with self.assertRaisesRegex(ValueError, 'Unmarked coverage'):
            self.verify(cards, 'S02')

    def test_card_union_covers_segment(self):
        cards = copy.deepcopy(self.cards)
        root = 'translation/segments/S01/'
        rows = cards[root + 'scene.json']['groups'][0]['entries']
        cards[root + 'part.json'] = dict(segment='S01', source_file='M1_02_00.BIN', entries=rows[:2])
        del rows[:2]
        cards[root + 'manifest.json']['scene_sources'].append(root + 'part.json')
        self.assertEqual(self.verify(cards)['mes'], 103)

    def test_duplicate_mes(self):
        cards = copy.deepcopy(self.cards)
        rows = cards['translation/segments/S01/scene.json']['groups'][0]['entries']
        rows.append(copy.deepcopy(rows[0]))
        with self.assertRaisesRegex(ValueError, 'Duplicate MES'):
            self.verify(cards)

    def test_wrong_jp_and_pointer(self):
        for field, value in [('jp', 'invented JP'), ('jp_record', {})]:
            cards = copy.deepcopy(self.cards)
            cards['translation/segments/S01/scene.json']['groups'][0]['entries'][0][field] = value
            with self.assertRaisesRegex(ValueError, 'differs'):
                self.verify(cards)

    def test_missing_assigned_item_field(self):
        cards = copy.deepcopy(self.cards)
        del cards['translation/segments/S01/items.json']['items'][0]['target_en']['description']
        with self.assertRaises((ValueError, KeyError)):
            self.verify(cards)

    def test_missing_assigned_item(self):
        cards = copy.deepcopy(self.cards)
        cards['translation/segments/S01/items.json']['items'].pop()
        with self.assertRaisesRegex(ValueError, 'Assigned scope differs'):
            self.verify(cards)

    def test_changed_command(self):
        with self.assertRaisesRegex(ValueError, 'Command order'):
            validator.target('[PIL,1] help', 'Help', 'mutation')

    def test_circle_is_explicit_blocker_not_word_substitution(self):
        blockers = []
        validator.target('[C,4]○', '[C,4]○', 'glyph', blockers)
        self.assertEqual(blockers[0]['kind'], 'encoding_layout')
        with self.assertRaisesRegex(ValueError, 'circle glyph changed'):
            validator.target('[C,4]○', '[C,4]Circle', 'mutation')

    def test_source_direction_arrows_remain_explicit_blockers(self):
        blockers = []
        validator.target('←出口 / 入口→', '←Exit / Entrance→', 'arrows', blockers)
        self.assertEqual(blockers[0]['glyphs'], ['←', '→'])
        with self.assertRaisesRegex(ValueError, 'source symbol differs'):
            validator.target('←出口', 'Exit', 'mutation')

    def test_blank_only_when_original_is_blank_and_explicit(self):
        validator.target('　', ' ', 'original blank', allow_source_blank=True)
        validator.target('\n', '\n', 'original blank LF', allow_source_blank=True)
        for jp, allow in [('　', False), ('Text', True)]:
            with self.assertRaisesRegex(ValueError, 'Empty translation'):
                validator.target(jp, ' ', 'mutation', allow_source_blank=allow)

    def test_code_bound_reward_wrong_call_target_rejected(self):
        cards = copy.deepcopy(self.cards)
        path = 'translation/segments/S06/items.json'
        cards[path] = validator.read(path)
        item = next(row for row in cards[path]['items'] if row['key'] == 'ITEM_0538')
        item['script_binding']['call_target_va'] += 4
        with self.assertRaisesRegex(ValueError, 'Item request call differs'):
            self.verify(cards, 'S06')


if __name__ == '__main__':
    unittest.main()
