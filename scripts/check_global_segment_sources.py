"""Read-only check of a bounded ELF record subset and external authorities."""
import argparse
import json
import struct

from check_segment_sources import ROOT, read, require, source, target
from find_text import cstring


def original(raw, record):
    flags, pointer, ident = struct.unpack_from('<III', raw, record)
    require(flags & 0xff000000 == 0x01000000 and ident == 0, 'Invalid original record shape')
    offset = pointer - 0xfef80
    text, encoded = cstring(raw, offset)
    require(text and not any(ord(c) < 32 and c != '\n' for c in text), 'Invalid original string')
    return dict(key=f'SLPS_256.06:record@0x{record:08X}', record_offset=record,
                offset=offset, pointer_offsets=[record+4], jp=text,
                jp_raw_hex=encoded.hex(), record_flags=flags,
                original_record_hex=raw[record:record+32].hex())


def check(segment, manifest=None, card=None):
    manifest = manifest if manifest is not None else read(f'translation/segments/{segment}/manifest.json')
    card = card if card is not None else read(manifest['source'])
    require(manifest['segment'] == segment == card['segment'], 'Segment identity differs')
    jp, us = source('jp', 'disc/SLPS_256.06'), source('undub', 'disc/SLUS_215.01')
    scope = set(manifest['required_keys'])
    require(len(scope) == len(manifest['required_keys']), 'Duplicate assigned keys')
    ranged_scope = {original(jp, record)['key']
                    for start, end, stride in manifest['scope_record_ranges']
                    for record in range(start, end+1, stride)}
    require(scope == ranged_scope, 'Assigned ranges and keys differ')
    seen, pointers, blockers = set(), set(), []
    local = card['entries']
    dependencies = manifest.get('external_dependencies', [])
    for row in [*local, *dependencies]:
        key = row['key']
        require(key not in seen, 'Duplicate local/external key')
        seen.add(key)
        is_external = 'source' in row
        if is_external:
            authorities = [r for r in read(row['source'])['entries'] if r['key'] == key]
            require(len(authorities) == 1, 'Missing/duplicate external authority')
            row = authorities[0]
        live = original(jp, row['record_offset'])
        require(all(row[k] == v for k, v in live.items() if k != 'original_record_hex'), 'Original ELF binding differs: ' + key)
        if not is_external:
            require(row.get('original_record_hex') == live['original_record_hex'], 'Original metadata differs: ' + key)
        for pointer in row['pointer_offsets']:
            require(pointer not in pointers, 'Duplicate pointer field')
            pointers.add(pointer)
        if row.get('source_en') is not None:
            require(bool(row.get('pairing_basis')), 'Missing US pairing basis')
            refs = row['source_en_pointer_offsets']
            require(refs, 'Missing US pointer')
            for pointer in refs:
                offset = struct.unpack_from('<I', us, pointer)[0] - 0xfef80
                text, encoded = cstring(us, offset)
                require(offset == row['source_en_offset'] and text == row['source_en'] and encoded.hex() == row['source_en_raw_hex'], 'US ELF binding differs: ' + key)
            if not is_external:
                record = row['source_en_record_offset']
                require(refs == [record+4] and row['source_en_record_hex'] == us[record:record+32].hex(), 'US metadata differs: ' + key)
        else:
            require(bool(row.get('source_en_pair_status')), 'Unexplained absent US pair')
        target(row['jp'], row['target_en'], key, blockers,
               row.get('source_blank_intentionally_preserved') is True)
    preserved = []
    for row in manifest.get('preserved_original_records', []):
        live = original(jp, row['record_offset'])
        require(row['key'] not in seen and all(row.get(k) == v for k, v in live.items()), 'Preserved original record differs/duplicates')
        require(row.get('classification') == 'nontext_candidate_visibility_unresolved' and row.get('reason'), 'Unexplained preserved source record')
        seen.add(row['key'])
        preserved.append(row['key'])
    require(seen == scope, 'Assigned scope incomplete')
    return dict(segment=segment, local_entries=len(local), external_authorities=len(dependencies),
                pointer_fields=len(pointers), source_bindings_checked=True, encoding_blockers=blockers,
                original_records_preserved_without_new_target=preserved,
                meaning_review='manual_separate', actual_window_layout='pending',
                dynamic_expansion_buffers='pending', build_checked=False, runtime_verified=False, iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    print(json.dumps(check(parser.parse_args().segment), ensure_ascii=False, indent=2))
