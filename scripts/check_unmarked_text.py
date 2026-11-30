"""Check JP/US source bindings for unmarked dialogue; never copy US metadata."""
import argparse
import copy
import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

from catalog_choice_menus import FILES, audit_file
from find_text import cstring

ROOT = Path(__file__).resolve().parents[1]
SUPPORTED_FILES = (*FILES, 'AREA01.BIN')
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')
PRINTF = re.compile(r'%(?:%|(?:\d+\$)?[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|ll|[hljztL])?[diuoxXfFeEgGaAcspn])')


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def word(data, offset):
    require(0 <= offset <= len(data) - 4, 'Pointer field outside file')
    return struct.unpack_from('<I', data, offset)[0]


def source_data():
    result = {}
    for edition in ('jp', 'undub'):
        hashes = {e['path']: e['sha256'] for e in read(f'manifests/{edition}.json')['archives']['ROOT']}
        for file in SUPPORTED_FILES:
            relative = f'OVERLAY/DISC/{file}'
            data = (ROOT / f'extracted/{edition}/archives/ROOT' / relative).read_bytes()
            require(hashlib.sha256(data).hexdigest() == hashes[relative], f'Original hash differs: {edition}/{file}')
            result[edition, file] = data
    return result


def entries(spec):
    yield from spec.get('entries', [])
    for group in spec.get('groups', []):
        yield from group['entries']


def approved(entry):
    return entry.get('meaning_status', '').startswith(('meaning_checked', 'consistency_checked'))


def structural_records(data, file):
    base, code_size = struct.unpack_from('<II', data, 8)
    result = []
    for record in range(0x40 + code_size, len(data) - 31, 4):
        if word(data, record) & 0xff000000 != 0x01000000 or word(data, record + 8):
            continue
        offset = word(data, record + 4) - base
        try:
            text, raw = cstring(data, offset)
        except (ValueError, UnicodeError):
            continue
        if not text or any(ord(c) < 32 and c != '\n' for c in text):
            continue
        result.append(dict(key=f'{file}:record@0x{record:08X}', file=file, source_file=file,
                           record_offset=record, offset=offset, pointer_offsets=[record + 4],
                           jp=text, jp_raw_hex=raw.hex(), record_flags=word(data, record)))
    return result


def expected_queue(data):
    queue = read('analysis/chapter1/unmarked_worklist.json')
    manifest = read('translation/chapter1/manifest.json')
    if 'area01_unmarked_scope_source' in manifest:
        scope = read(manifest['area01_unmarked_scope_source'])
        classified = {r['key']: r for r in scope['entries']}
        records = structural_records(data['jp', 'AREA01.BIN'], 'AREA01.BIN')
        actual = {r['key']: r for r in records}
        require(set(classified) <= set(actual), 'AREA01 classification includes non-structural records')
        for key, entry in classified.items():
            require(entry['jp'] == actual[key]['jp'] and entry['offset'] == actual[key]['offset'], 'AREA01 scope source differs')
        for row in records:
            category = classified.get(row['key'], {}).get('classification', 'unclassified_punctuation_or_other')
            if category != 'tutorial_context_candidate':
                queue.append(dict(row, scope_classification=category))
    return queue


def verify(specs, data, queue=None, complete=True):
    queue = expected_queue(data) if queue is None else queue
    expected = {r['key']: r for r in queue}
    seen, validated, by_file = set(), [], Counter()
    selected_offsets = defaultdict(set)
    for path, spec in specs:
        for row in entries(spec):
            file = row.get('source_file', row.get('file', spec.get('source_file')))
            key = row['key']
            require(file in SUPPORTED_FILES and key not in seen, f'Unknown file or duplicate key: {key}')
            require(key in expected, f'Record outside current unmarked scope: {key}')
            seen.add(key)
            original = expected[key]
            record, offset = row['record_offset'], row['offset']
            require(key == f'{file}:record@0x{record:08X}', f'Incorrect stable key: {key}')
            require((file, record, offset, row['jp']) ==
                    (original['file'], original['record_offset'], original['offset'], original['jp']), f'JP source binding differs: {key}')
            jp, us = data['jp', file], data['undub', file]
            base, us_base = word(jp, 8), word(us, 8)
            require(not spec.get('source_file') or spec['source_file'] == file, f'Unexpected file within source card: {key}')
            for field, content in [('source_sha256', jp), ('source_en_sha256', us)]:
                if field in spec:
                    require(spec[field] == hashlib.sha256(content).hexdigest(), f'Source-card hash differs: {key}')
            require(record >= 0x40 + word(jp, 12) and record + 32 <= len(jp), f'Record outside data: {key}')
            require(word(jp, record) & 0xff000000 == 0x01000000 and word(jp, record + 8) == 0, f'Wrong unmarked flags/ID: {key}')
            require(row['pointer_offsets'] == [record + 4] and word(jp, record + 4) == base + offset, f'JP pointer differs: {key}')
            if 'record_metadata_hex' in row:
                require(row['record_metadata_hex'] == (jp[record:record + 4] + jp[record + 8:record + 32]).hex(), f'JP metadata differs: {key}')
            if 'jp_record_hex' in row:
                require(row['jp_record_hex'] == jp[record:record + 32].hex(), f'JP full record differs: {key}')
            text, raw = cstring(jp, offset)
            require(text == row['jp'], f'JP bytes differ: {key}')
            if 'jp_raw_hex' in row:
                require(raw.hex() == row['jp_raw_hex'], f'JP raw hex differs: {key}')
            target = row['target_en']
            require(target and target.isascii() and target == target.strip(), f'Empty, non-ASCII or padded target: {key}')
            require(not any(ord(c) < 32 and c != '\n' for c in target), f'Unsupported control byte: {key}')
            require(COMMANDS.findall(text) == COMMANDS.findall(target), f'JP commands changed: {key}')
            require(PRINTF.findall(text) == PRINTF.findall(target), f'Printf specifiers changed: {key}')
            require(not row.get('runtime_verified', False) and row.get('build_status', 'not_integrated') == 'not_integrated', f'Unproved runtime/build claim: {key}')
            source_en = row.get('source_en')
            if source_en is None:
                require(bool(row.get('source_en_pair_status') or row.get('questions')), f'Unexplained missing US pair: {key}')
            else:
                uoffset = row['source_en_offset']
                urefs = row['source_en_pointer_offsets']
                urecord = row.get('source_en_record_offset', urefs[0] - 4 if urefs else -1)
                require(urefs == [urecord + 4] and 0x40 <= urecord <= len(us) - 32, f'US record/ref differs: {key}')
                require(word(us, urecord + 4) == us_base + uoffset, f'US pointer differs: {key}')
                if 'source_en_record_hex' in row:
                    require(row['source_en_record_hex'] == us[urecord:urecord + 32].hex(), f'US full record differs: {key}')
                utext, uraw = cstring(us, uoffset)
                require(utext == source_en, f'US text differs: {key}')
                if 'source_en_raw_hex' in row:
                    require(uraw.hex() == row['source_en_raw_hex'], f'US raw hex differs: {key}')
                require(bool(row.get('pairing_basis') or row.get('source_en_pair_status')), f'US semantic-pair rationale missing: {key}')
            selected_offsets[file].add(offset)
            by_file[file] += 1
            validated.append(dict(row, source=path, file=file))
    require(not complete or seen == set(expected), f'Unmarked coverage incomplete: {len(set(expected) - seen)} missing records')
    # Record all aliases, including MES pointers and references outside this
    # selection. Different English renderings are reported, not silently merged.
    references = {}
    for file, offsets in selected_offsets.items():
        jp = data['jp', file]
        base = word(jp, 8)
        targets = {base + offset: offset for offset in offsets}
        refs = defaultdict(list)
        for index, (value,) in enumerate(struct.iter_unpack('<I', jp[:len(jp) // 4 * 4])):
            if index * 4 >= 0x40 and value in targets:
                refs[targets[value]].append(index * 4)
        references[file] = refs
    variants = defaultdict(list)
    for row in validated:
        actual = references[row['file']][row['offset']]
        if 'all_shared_pointer_offsets' in row:
            require(row['all_shared_pointer_offsets'] == actual, f'Incomplete raw aliases: {row["key"]}')
        row['all_shared_pointer_offsets'] = actual
        variants[row['file'], row['offset']].append(row)
    conflicting = [dict(file=file, offset=offset, keys=[r['key'] for r in group],
                        targets=[r['target_en'] for r in group])
                   for (file, offset), group in variants.items() if len({r['target_en'] for r in group}) > 1]
    return dict(records=len(validated), prepared_records=sum(approved(r) for r in validated),
                draft_records=sum(not approved(r) for r in validated), by_file=dict(by_file),
                source_en_unpaired=sum(r.get('source_en') is None for r in validated),
                shared_source_variants=conflicting, rows=validated)


def menu_coverage(rows):
    mes = read('analysis/text/jp_messages.json')
    known = {(r['file'], r['text_pointer_offset'] - 4): 'MES' for r in mes}
    for row in read('translation/chapter1/banquet_item_events.json')['entries']:
        known[row['source_file'], row['record_offset']] = 'existing_item_event'
    for row in rows:
        known[row['file'], row['record_offset']] = 'new_unmarked'
    files = [audit_file(file) for file in FILES]
    missing = []
    for group in files:
        for menu in group['resolved']:
            for option in menu['options']:
                key = group['file'], option['record_offset']
                option['translation_category'] = known.get(key, 'missing')
                if key not in known:
                    missing.append(dict(file=key[0], record_offset=key[1], call_offset=menu['call_offset']))
    result = dict(direct_calls=sum(f['direct_calls'] for f in files),
                resolved_calls=sum(len(f['resolved']) for f in files),
                unresolved_calls=sum(len(f['unresolved']) for f in files), missing_options=missing,
                files=files, runtime_verified=False)
    area_rows = [r for r in rows if r['file'] == 'AREA01.BIN']
    if area_rows:
        area = audit_file('AREA01.BIN')
        local = {m['call_offset']: m for m in area['resolved']}
        selected = set()
        for row in area_rows:
            for call in row.get('choice_call_offsets', []):
                require(call in local and row['record_offset'] in [o['record_offset'] for o in local[call]['options']],
                        f'AREA01 choice membership differs: {row["key"]}')
                selected.add(call)
        area_missing = []
        for call in selected:
            for option in local[call]['options']:
                if ('AREA01.BIN', option['record_offset']) not in known:
                    area_missing.append(dict(call_offset=call, record_offset=option['record_offset']))
        result['area01'] = dict(all_direct_calls=area['direct_calls'],
                                scoped_local_calls=len(selected), missing_scoped_options=area_missing,
                                deferred_local_calls=[call for call in local if call not in selected],
                                external_or_unresolved_calls=[m['call_offset'] for m in area['unresolved']],
                                menus=[local[c] for c in sorted(selected)], runtime_verified=False)
        result['missing_options'].extend(dict(e, file='AREA01.BIN') for e in area_missing)
    return result


def load_specs():
    manifest = read('translation/chapter1/manifest.json')
    return [(path, read(path)) for path in manifest.get('unmarked_sources', [])]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-partial', action='store_true')
    parser.add_argument('--export-area', action='store_true')
    args = parser.parse_args()
    data = source_data()
    if args.export_area:
        for edition in ('jp', 'undub'):
            rows = structural_records(data[edition, 'AREA01.BIN'], 'AREA01.BIN')
            suffix = 'jp' if edition == 'jp' else 'us'
            (ROOT / f'analysis/chapter1/area01_unmarked_{suffix}_records.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            print(f'AREA01 {edition}: {len(rows)} structural unmarked records')
        return
    result = verify(load_specs(), data, complete=not args.allow_partial)
    menus = menu_coverage(result['rows'])
    if not args.allow_partial:
        require(not menus['missing_options'], 'A known choice menu has untranslated record membership')
    output = ROOT / 'analysis/chapter1'
    (output / 'unmarked_validation.json').write_text(json.dumps({k: v for k, v in result.items() if k != 'rows'}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (output / 'choice_menu_coverage.json').write_text(json.dumps(menus, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('records', 'prepared_records', 'draft_records', 'source_en_unpaired')}))
    print(json.dumps({k: menus[k] for k in ('direct_calls', 'resolved_calls', 'unresolved_calls', 'missing_options')}))


if __name__ == '__main__':
    main()
