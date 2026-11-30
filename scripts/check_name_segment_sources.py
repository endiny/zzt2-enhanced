"""Check complete scoped character-table records against original JP/US ELF.

This checks source bindings and pointer conflicts, never meaning or layout.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from extract_names import ROOT, read_table
from check_segment_sources import source, target as check_target

FIELDS = ('display', 'surname', 'given')
FILES = {'jp': 'SLPS_256.06', 'undub': 'SLUS_215.01'}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def check(segment, manifest=None, card=None):
    manifest = manifest if manifest is not None else read(ROOT / 'translation/segments' / segment / 'manifest.json')
    card = card if card is not None else read(ROOT / manifest['source'])
    require(manifest['segment'] == segment == card['segment'], 'Segment identity differs')
    ids = manifest['character_ids']
    require(ids and len(ids) == len(set(ids)), 'Duplicate/empty character scope')
    scope = {f'CHAR_{ident:03}.{field}' for ident in ids for field in FIELDS}
    required = manifest['required_keys']
    require(len(required) == len(set(required)) and set(required) == scope, 'Incomplete full-record scope')
    entries = card['entries']
    require(len(entries) == len(scope) and {r['key'] for r in entries} == scope, 'Missing/duplicate name fields')
    originals, tables = {}, {}
    for version, filename in FILES.items():
        originals[version] = source(version, 'disc/' + filename)
        require(hashlib.sha256(originals[version]).hexdigest() == manifest['original_sha256'][version], 'Original SHA differs: ' + version)
        tables[version] = read_table(version)
    pointer_targets = {}
    offset_targets = {}
    for row in entries:
        ident, field = row['character_id'], row['field']
        require(ident in ids and field in FIELDS and row['key'] == f'CHAR_{ident:03}.{field}', 'Name key identity differs')
        index = FIELDS.index(field)
        for version, source_key in [('jp', 'jp'), ('undub', 'source_en')]:
            require(ident in tables[version], 'Missing original character ID')
            original = tables[version][ident]
            raw = originals[version]
            pointer_offset = original['table_offset'] + 8 + index * 4
            expected = dict(table_offset=original['table_offset'], flags=original['flags'],
                            pointer_offset=pointer_offset,
                            pointer_va=struct.unpack_from('<I', raw, pointer_offset)[0],
                            offset=original['string_offsets'][index], text=original[field],
                            raw_hex=original[field].encode('cp932').hex(),
                            table_record_hex=raw[original['table_offset']:original['table_offset']+20].hex())
            require(row[source_key] == expected, f'Original binding differs: {row["key"]}/{version}')
            offset = expected['offset']
            encoded = bytes.fromhex(expected['raw_hex']) + b'\0'
            require(raw[offset:offset+len(encoded)] == encoded, 'Original bytes/NUL differ')
        target = row['target_en']
        require(isinstance(target, str) and target.strip() and '\0' not in target, 'Invalid target')
        check_target(row['jp']['text'], target, row['key'])
        try:
            target.encode('cp932')
        except UnicodeEncodeError as error:
            raise ValueError('Unencodable target: ' + row['key']) from error
        require(not any(0x3000 <= ord(c) <= 0x9fff or 0xff01 <= ord(c) <= 0xffef for c in target), 'Unreviewed JP/fullwidth target')
        require(row.get('us_decision') in ('retained', 'JP_role_detail_restored', 'JP_correction'), 'Missing US decision')
        if row['us_decision'] == 'retained':
            require(target == row['source_en']['text'], 'False retained-US declaration')
        else:
            require(bool(row.get('reason')), 'Missing change reason')
        ptr = row['jp']['pointer_offset']
        require(ptr not in pointer_targets, 'Duplicate pointer field')
        pointer_targets[ptr] = target
        # Shared original strings may be split by a bank, but require explicit handling.
        offset_targets.setdefault(row['jp']['offset'], set()).add(target)
    alias_splits = [offset for offset, targets in offset_targets.items() if len(targets) > 1]
    return dict(segment=segment, character_records=len(ids), fields=len(entries),
                original_hashes_bytes_pointers_and_US_checked=True,
                duplicate_pointer_fields=0, local_shared_offset_target_splits=alias_splits,
                meaning_review='manual_separate', layout_status='pending_actual_Give_and_other_consumers',
                runtime_verified=False, build_checked=False, iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    args = parser.parse_args()
    print(json.dumps(check(args.segment), ensure_ascii=False, indent=2))
