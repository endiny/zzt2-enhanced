"""Read-only source checks for a prepared EN segment; never modify a build."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

from catalog_choice_menus import audit_file
from check_unmarked_text import structural_records
from find_text import cstring, messages
from catalog_items import export_catalog

ROOT = Path(__file__).resolve().parents[1]
SOURCE_GLYPHS = {'○', '←', '→', '↑', '↓', '△', '□', '×', '◎', '●', '▲', '■'}
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:p|mc|mn)>|%(?:%|(?:\d+\$)?[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|ll|[hljztL])?[diuoxXfFeEgGaAcspn])')


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source(edition, relative):
    manifest = read(f'manifests/{edition}.json')
    if relative.startswith('archives/ROOT/'):
        key = relative.removeprefix('archives/ROOT/')
        member = next(r for r in manifest['archives']['ROOT'] if r['path'] == key)
    else:
        member = next(r for r in manifest['disc'] if r['path'] == relative.removeprefix('disc/'))
    data = (ROOT / 'extracted' / edition / relative).read_bytes()
    require(hashlib.sha256(data).hexdigest() == member['sha256'], f'Source changed: {edition}/{relative}')
    return data


def target(jp, en, key, blockers=None, allow_source_blank=False):
    require(bool(en.strip()) or (allow_source_blank and bool(jp) and not jp.strip()
                                and bool(en) and not en.strip()), f'Empty translation: {key}')
    require(not any(ord(c) < 32 and c != '\n' for c in en), f'Unsupported control character: {key}')
    # Preserve the source button glyph. Accepting it in the source checker is
    # NOT enabling it in the current ASCII bank/font/layout pipeline.
    for glyph in SOURCE_GLYPHS:
        require(jp.count(glyph) == en.count(glyph), f'Source circle glyph changed or other source symbol differs: {key}: {glyph}')
    unsupported = sorted(set(c for c in en if not c.isascii()))
    require(set(unsupported) <= SOURCE_GLYPHS, f'Unsupported target glyphs: {key}: {unsupported}')
    if unsupported and blockers is not None:
        blockers.append(dict(key=str(key), kind='encoding_layout', glyphs=unsupported,
                             reason='Source glyph retained; bank encoding and window metrics not enabled.'))
    require('\0' not in en, f'NUL in translation: {key}')
    require(COMMANDS.findall(jp) == COMMANDS.findall(en), f'Command order differs: {key}')
    require(not re.search(r'Stephanie|McMurrough|Del Ray|Claire|Downtown Station', en), f'Localized name remains: {key}')


def card_file(row, group=None, card=None):
    for obj in (row, group or {}, card or {}):
        if obj.get('file') or obj.get('source_file'):
            return obj.get('file') or obj['source_file']
    raise ValueError('Missing source file for entry')


def mes_binding(raw, binding, original, key):
    require(binding == original, f'Catalog binding differs: {key}')
    base = struct.unpack_from('<I', raw, 8)[0]
    require(base == binding['load_base'], f'MES load base differs: {key}')
    offset = struct.unpack_from('<I', raw, binding['text_pointer_offset'])[0] - base
    actual, encoded = cstring(raw, offset)
    require(offset == binding['text_offset'] and encoded.hex() == binding['raw_hex'] and actual == binding['text'], f'MES pointer/string differs: {key}')
    ident_offset = struct.unpack_from('<I', raw, binding['id_pointer_offset'])[0] - base
    require(ident_offset == binding['id_offset'] and cstring(raw, ident_offset)[0] == key[1], f'MES full ID differs: {key}')
    require(struct.unpack_from('<I', raw, binding['text_pointer_offset'] - 4)[0] == binding['metadata_before_pointer'], f'MES flags differ: {key}')


def prepared_authority(ref):
    """Resolve one existing target by exact key and pointer, across historic schemas."""
    card = read(ref['source'])
    rows = [(row, card) for row in card.get('entries', [])]
    rows += [(row, dict(card, **{k: v for k, v in group.items() if k != 'entries'}))
             for group in card.get('groups', []) for row in group.get('entries', [])]
    candidates = []
    for row, context in rows:
        file = row.get('file') or row.get('source_file') or row.get('jp_record', {}).get('file') or context.get('source_file')
        if file != ref['file']:
            continue
        if 'id' in ref:
            match = row.get('id') == ref['id'] and row.get('jp_record', {}).get('text_pointer_offset') == ref['text_pointer_offset']
        else:
            pointers = row.get('pointer_offsets', [row['pointer_offset']] if 'pointer_offset' in row else [])
            match = pointers == ref['pointer_offsets']
            if ref.get('source_entry_key'):
                match = match and (row.get('key') or row.get('id')) == ref['source_entry_key']
            elif row.get('key'):
                match = match and row['key'] == ref['key']
        if match:
            candidates.append(row)
    require(len(candidates) == 1, f'Missing/ambiguous prepared authority: {ref}')
    return candidates[0]


def check(segment):
    folder = f'translation/segments/{segment}'
    definition = next(r for r in read('translation/plan/segments.json')['segments'] if r['id'] == segment)
    manifest = read(f'{folder}/manifest.json')
    require(manifest['segment'] == segment, 'Wrong segment manifest')
    scenes = [read(p) for p in manifest['scene_sources']]
    unmarked_cards = [read(p) for p in manifest['unmarked_sources']]
    items = read(manifest['item_source'])
    require(all(c.get('segment') == segment for c in [*scenes, *unmarked_cards, items]), 'Wrong segment card')
    def live_mes(edition):
        rows = [dict(r, file=file) for file in definition['files']
                for r in messages(ROOT / f'extracted/{edition}/archives/ROOT/OVERLAY/DISC/{file}')[0]]
        result = {(r['file'], r['id']): r for r in rows}
        require(len(result) == len(rows), f'Duplicate source MES ID: {edition}')
        return result
    jp_mes, us_mes = live_mes('jp'), live_mes('undub')
    data = {(edition, file): source(edition, f'archives/ROOT/OVERLAY/DISC/{file}')
            for edition in ('jp', 'undub') for file in definition['files']}
    for path, expected_hash in manifest.get('source_sha256', {}).items():
        require(hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == expected_hash,
                f'Segment manifest source hash differs: {path}')
    if manifest.get('source_hashes'):
        for row in read(manifest['source_hashes']):
            require(hashlib.sha256((ROOT / row['path']).read_bytes()).hexdigest() == row['sha256'],
                    f'Segment manifest source hash differs: {row["path"]}')
    entries = [(r, card_file(r, g, scene)) for scene in scenes
               for g in scene.get('groups', []) for r in g['entries']]
    entries += [(r, card_file(r, card=scene)) for scene in scenes for r in scene.get('entries', [])]
    blockers = []
    seen = set()
    for row, file in entries:
        key = (file, row['id'])
        require(key not in seen, f'Duplicate MES: {key}')
        seen.add(key)
        require(key in jp_mes, f'Unknown MES: {key}')
        original = jp_mes[key]
        require(row['jp'] == original['text'], f'JP MES differs: {key}')
        mes_binding(data['jp', file], row['jp_record'], original, key)
        if row.get('source_en') is None:
            require(row.get('source_en_record') is None, f'US null pair has binding: {key}')
            require(bool(row.get('source_en_pair_status') or row.get('questions')), f'Unexplained missing US pair: {key}')
        else:
            require(key in us_mes and row['source_en'] == us_mes[key]['text'], f'US text differs: {key}')
            mes_binding(data['undub', file], row['source_en_record'], us_mes[key], key)
        target(row['jp'], row['target_en'], key, blockers, row.get('source_blank_intentionally_preserved') is True)
    external_mes = set()
    for ref in manifest.get('external_prepared_mes_dependencies', []):
        key = (ref['file'], ref['id'])
        require(key in jp_mes and key not in seen and key not in external_mes, 'Duplicate/unknown external prepared MES')
        row = prepared_authority(ref)
        require(row['jp'] == jp_mes[key]['text'], f'Prepared MES JP differs: {key}')
        mes_binding(data['jp', key[0]], row['jp_record'], jp_mes[key], key)
        if row.get('source_en') is not None:
            require(key in us_mes and row['source_en'] == us_mes[key]['text'], f'Prepared MES US differs: {key}')
            mes_binding(data['undub', key[0]], row['source_en_record'], us_mes[key], key)
        target(row['jp'], row['target_en'], key, blockers)
        external_mes.add(key)
    require(seen | external_mes == set(jp_mes), 'MES coverage is incomplete')
    expected = {r['key']: r for file in definition['files'] for r in structural_records(data['jp', file], file)}
    seen_unmarked = set()
    for row in [r for card in unmarked_cards for r in card['entries']]:
        key = row['key']
        require(key not in seen_unmarked, f'Duplicate unmarked: {key}')
        seen_unmarked.add(key)
        require(key in expected, f'Unknown unmarked: {key}')
        require(all(row.get(k) == v for k, v in expected[key].items()), f'Unmarked binding differs: {key}')
        raw = data['jp', row['file']]
        if 'jp_record_hex' in row:
            require(row['jp_record_hex'] == raw[row['record_offset']:row['record_offset'] + 32].hex(), f'Unmarked metadata differs: {key}')
        if row.get('source_en') is not None:
            us = data['undub', row['file']]
            refs = row['source_en_pointer_offsets']
            require(bool(refs), f'Missing US pointers: {key}')
            for pointer in refs:
                require(struct.unpack_from('<I', us, pointer)[0] - struct.unpack_from('<I', us, 8)[0] == row['source_en_offset'], f'US pointer differs: {key}')
            text, encoded = cstring(us, row['source_en_offset'])
            require(text == row['source_en'] and encoded.hex() == row['source_en_raw_hex'], f'US unmarked differs: {key}')
            require(bool(row.get('pairing_basis') or row.get('source_en_pair_status')), f'Missing US pair rationale: {key}')
        else:
            require(bool(row.get('source_en_pair_status') or row.get('questions')), f'Unexplained missing US pair: {key}')
        target(row['jp'], row['target_en'], key, blockers, row.get('source_blank_intentionally_preserved') is True)
    external_unmarked = set()
    for ref in manifest.get('external_prepared_unmarked_dependencies', []):
        key = ref['key']
        require(key in expected and key not in seen_unmarked and key not in external_unmarked, 'Duplicate/unknown external prepared unmarked')
        original = expected[key]
        require(ref['file'] == original['file'] and ref['pointer_offsets'] == original['pointer_offsets'], f'Prepared unmarked ref pointer differs: {key}')
        row = prepared_authority(ref)
        jp = row.get('jp', row.get('expected_jp'))
        require(jp == original['jp'] and row.get('offset', row.get('jp_offset')) == original['offset'], f'Prepared unmarked binding differs: {key}')
        if 'jp_raw_hex' in row:
            require(row['jp_raw_hex'] == original['jp_raw_hex'], f'Prepared unmarked raw differs: {key}')
        raw = data['jp', ref['file']]
        if 'jp_record_hex' in row:
            require(row['jp_record_hex'] == raw[original['record_offset']:original['record_offset']+32].hex(), f'Prepared unmarked metadata differs: {key}')
        us_refs = row.get('source_en_pointer_offsets', [row['source_en_pointer_offset']] if 'source_en_pointer_offset' in row else [])
        for pointer in us_refs:
            us = data['undub', ref['file']]
            offset = struct.unpack_from('<I', us, pointer)[0] - struct.unpack_from('<I', us, 8)[0]
            text, encoded = cstring(us, offset)
            require(offset == row['source_en_offset'] and text == row['source_en'], f'Prepared unmarked US differs: {key}')
            if 'source_en_raw_hex' in row:
                require(encoded.hex() == row['source_en_raw_hex'], f'Prepared unmarked US raw differs: {key}')
        target(jp, row['target_en'], key, blockers, row.get('source_blank_intentionally_preserved') is True)
        external_unmarked.add(key)
    require(seen_unmarked | external_unmarked == set(expected), 'Unmarked coverage is incomplete')
    choice_audits = [audit_file(file) for file in definition['files']]
    choices = [c for audit in choice_audits for c in audit['resolved']]
    actual_choices = [(c['file'], c['call_offset'], tuple(f'{c["file"]}:record@0x{o["record_offset"]:08X}' for o in c['options'])) for c in choices]
    recorded_choices = [(card_file(c, card=card), c['call_offset'], tuple(c['option_keys']))
                        for card in unmarked_cards for c in card['choice_groups']]
    require(sorted(actual_choices) == sorted(recorded_choices), 'Choice composition differs')
    elf = source('jp', 'disc/SLPS_256.06')
    us_elf = source('undub', 'disc/SLUS_215.01')
    catalog = {r['key']: r for r in export_catalog()['items']}
    item_keys, document_keys, inventory_keys, external_document_keys = set(), set(), set(), set()
    for row in items['items']:
        require(row['key'] not in item_keys, f'Duplicate item: {row["key"]}')
        item_keys.add(row['key'])
        original = catalog[row['key']]
        require((row['item_id'], row['global_table_index'], row['category'], row['model'], row['record_offset']) ==
                (original['item_id'], original['jp']['index'], original['jp']['category'], original['jp']['model']['text'], original['jp']['record_offset']), f'Item identity differs: {row["key"]}')
        for field in ('name', 'description'):
            for edition, raw in [('jp', elf), ('source_en', us_elf)]:
                binding = original[edition][field]
                offset = struct.unpack_from('<I', raw, binding['pointer_offset'])[0] - 0xfef80
                actual, encoded = cstring(raw, offset)
                require(row[edition][field] == actual == binding['text'] and encoded.hex() == binding['raw_hex'], f'Item binding differs: {row["key"]}/{field}')
            require(row['fields'][field]['offset'] == original['jp'][field]['offset'] and row['fields'][field]['pointer_offset'] == original['jp'][field]['pointer_offset'], 'Item pointer differs')
            target(row['jp'][field], row['target_en'][field], row['key'] + '.' + field, blockers)
        model_found = any(original['jp']['model']['text'].lower().encode('ascii') in data['jp', file].lower() for file in definition['files'])
        if row.get('model_status') == 'document_definition_link_candidate':
            documents = {doc['key']: doc for doc in items.get('documents', [])}
            linked_keys = row.get('source_document_keys', [])
            require(bool(linked_keys) and len(linked_keys) == len(set(linked_keys)) and
                    bool(row.get('item_binding_questions')), f'Missing document item evidence: {row["key"]}')
            association = struct.unpack_from('<I', elf, original['jp']['record_offset'] + 0x44)[0] - 0xfef80
            require(0 <= association <= len(elf) - 8, f'No document association: {row["key"]}')
            record_va = struct.unpack_from('<I', elf, association + 4)[0]
            for doc_key in linked_keys:
                require(doc_key in documents and documents[doc_key].get('item_id') == row['item_id'],
                        f'Document item evidence differs: {row["key"]}')
                require(record_va == documents[doc_key]['record_offset'] + 0xfef80,
                        f'Document item association differs: {row["key"]}')
        elif not model_found:
            evidence = row.get('source_mes_keys', [])
            require(row.get('model_status') in ('absent_textual_candidate', 'absent_code_bound_candidate') and bool(evidence)
                    and bool(row.get('item_binding_questions')), f'Missing item model candidate: {row["key"]}')
            require(all(any(key[1] == ident for key in jp_mes) for ident in evidence),
                    f'Unknown textual item MES evidence: {row["key"]}')
            if row['model_status'] == 'absent_code_bound_candidate':
                binding = row['script_binding']
                raw = data['jp', binding['file']]
                offset = binding['code_offset']
                require(raw[offset:offset + len(bytes.fromhex(binding['code_hex']))].hex() == binding['code_hex'], f'Item code evidence differs: {row["key"]}')
                call = binding['call_offset']
                require(struct.unpack_from('<I', raw, call)[0] == 0x0C000000 | (binding['call_target_va'] >> 2), f'Item request call differs: {row["key"]}')
                require(struct.unpack_from('<I', raw, call + 4)[0] == 0x24040000 | row['item_id'], f'Item request ID argument differs: {row["key"]}')
    global_card = read(manifest['global_dependency_source']) if manifest.get('global_dependency_source') else None
    global_keys = set()
    categories = [('documents', items.get('documents', []), document_keys),
                  ('inventory_ui', items.get('inventory_ui', []), inventory_keys)]
    if global_card:
        require(global_card.get('segment') == segment, 'Wrong global dependency segment')
        categories.append(('global_dependencies', global_card['entries'], global_keys))
    external_documents = []
    local_document_keys = {row['key'] for row in items.get('documents', [])}
    for ref in manifest.get('external_document_dependencies', []):
        matches = [row for row in read(ref['source'])['documents'] if row['key'] == ref['key']]
        require(len(matches) == 1, f'Document dependency coverage differs: {ref["key"]}')
        require(ref['key'] not in local_document_keys, f'Document duplicated as local and external: {ref["key"]}')
        external_documents.append(matches[0])
    if external_documents:
        categories.append(('external_documents', external_documents, external_document_keys))
    for category, rows, selected in categories:
        for row in rows:
            require(row['key'] not in selected, f'Duplicate {category}: {row["key"]}')
            selected.add(row['key'])
            require(bool(row['pointer_offsets']), f'Missing document pointer: {row["key"]}')
            require(row['pointer_offsets'] == [row['record_offset'] + 4], f'ELF record pointer differs: {row["key"]}')
            flags, _, ident = struct.unpack_from('<3I', elf, row['record_offset'])
            require(flags & 0xff000000 == 0x01000000 and ident == 0, f'ELF record flags/ID differs: {row["key"]}')
            if 'record_flags' in row:
                require(flags == row['record_flags'], f'ELF record metadata differs: {row["key"]}')
            for pointer in row['pointer_offsets']:
                offset = struct.unpack_from('<I', elf, pointer)[0] - 0xfef80
                actual, encoded = cstring(elf, offset)
                require(offset == row['offset'] and actual == row['jp'] and encoded.hex() == row['jp_raw_hex'], f'Document binding differs: {row["key"]}')
            if row.get('source_en') is not None:
                require(bool(row.get('source_en_pointer_offsets')), f'Missing ELF US pointer: {row["key"]}')
                for pointer in row['source_en_pointer_offsets']:
                    offset = struct.unpack_from('<I', us_elf, pointer)[0] - 0xfef80
                    text, encoded = cstring(us_elf, offset)
                    require(offset == row['source_en_offset'] and text == row['source_en'] and encoded.hex() == row['source_en_raw_hex'], f'ELF US binding differs: {row["key"]}')
            else:
                require(bool(row.get('source_en_pair_status') or row.get('questions')), f'Unexplained missing ELF US pair: {row["key"]}')
            target(row['jp'], row['target_en'], row['key'], blockers)
            if row.get('source_ascii_payload_preserved'):
                require(row['jp'].isascii() and row['target_en'] == row['jp'],
                        f'Encoded document payload changed: {row["key"]}')
    if inventory_keys or 'required_inventory_ui_keys' in manifest:
        require(set(manifest.get('required_inventory_ui_keys', [])) == inventory_keys,
                'Assigned scope differs: required_inventory_ui_keys')
    if global_card or 'required_global_keys' in manifest:
        require(set(manifest.get('required_global_keys', [])) == global_keys,
                'Assigned scope differs: required_global_keys')
    for field, seen_keys in [('required_item_keys', item_keys), ('required_document_keys', document_keys)]:
        require(field in manifest, f'Missing assigned scope: {field}')
        require(len(manifest[field]) == len(set(manifest[field])) and seen_keys == set(manifest[field]), f'Assigned scope differs: {field}')
    external_rows = {row['key']: row for row in items.get('external_item_dependencies', [])}
    external_keys, snapshot_conflicts = set(), []
    for ref in manifest.get('external_item_dependencies', []):
        ref = external_rows.get(ref, dict(key=ref)) if isinstance(ref, str) else ref
        key = ref['key']
        require(key not in external_keys and key not in item_keys, f'Duplicate item dependency: {key}')
        external_keys.add(key)
        require(bool(ref.get('source')), f'Missing item dependency source: {key}')
        candidates = [row for row in read(ref['source'])['items'] if row['key'] == key]
        require(len(candidates) == 1, f'Item dependency coverage differs: {key}')
        row, original = candidates[0], catalog[key]
        for field in ('name', 'description'):
            require(row['jp'][field] == original['jp'][field]['text'], f'Item dependency JP differs: {key}/{field}')
            require(row['fields'][field]['offset'] == original['jp'][field]['offset'] and
                    row['fields'][field]['pointer_offset'] == original['jp'][field]['pointer_offset'], f'Item dependency pointer differs: {key}/{field}')
            target(row['jp'][field], row['target_en'][field], key + '.' + field, blockers)
        if ref.get('target_en') is not None and ref['target_en'] != row['target_en']:
            snapshot_conflicts.append(dict(key=key, source=ref['source'], reason='Copied target snapshot differs from authoritative item source.'))
    require(set(external_rows) <= external_keys, 'Undeclared external item dependencies')
    if 'expected_queue_item_keys' in manifest:
        queue = manifest['expected_queue_item_keys']
        require(len(queue) == len(set(queue)) and set(queue) <= item_keys | external_keys,
                'Assigned item queue coverage is incomplete')
    return dict(segment=segment, mes=len(entries), unmarked=len(seen_unmarked), resolved_choice_calls=len(choices),
                unresolved_choice_calls=[c for audit in choice_audits for c in audit['unresolved']],
                items=len(items['items']), documents=len(items['documents']), inventory_ui=len(inventory_keys), global_dependencies=len(global_keys), source_hashes_and_bindings_checked=True,
                commands_checked=True, encoding_blockers=blockers, encoding_ready=not blockers,
                external_items=len(external_keys), external_documents=len(external_document_keys), dependency_snapshot_conflicts=snapshot_conflicts,
                external_prepared_mes=len(external_mes), external_prepared_unmarked=len(external_unmarked),
                meaning_review_is_manual=True, build_checked=False, runtime_verified=False, iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    args = parser.parse_args()
    report = check(args.segment)
    out = ROOT / 'analysis/segmentation' / f'{args.segment}_source_check.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False))
