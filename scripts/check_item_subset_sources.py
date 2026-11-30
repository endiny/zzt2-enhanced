"""Read-only exact original item-definition checks for global remaining subsets."""
import argparse
import json
import struct

from catalog_items import export_catalog
from check_segment_sources import ROOT, read, require, source, target


def check(segment, manifest=None, card=None):
    manifest = manifest if manifest is not None else read(f'translation/segments/{segment}/manifest.json')
    card = card if card is not None else read(manifest['source'])
    require(manifest['segment'] == segment == card['segment'], 'Segment identity differs')
    ids = manifest['item_ids']
    require(ids and len(ids) == len(set(ids)), 'Duplicate/empty item scope')
    scope = {f'ITEM_{ident:04}.{field}' for ident in ids for field in ('name', 'description')}
    require(len(manifest['required_keys']) == len(scope) and set(manifest['required_keys']) == scope, 'Incomplete full-item scope')
    rows = card['items']
    require(len(rows) == len(ids) and {r['item_id'] for r in rows} == set(ids), 'Missing/duplicate item definitions')
    data = {'jp_record': source('jp', 'disc/SLPS_256.06'), 'source_en_record': source('undub', 'disc/SLUS_215.01')}
    catalog = {r['item_id']: r for r in export_catalog()['items']}
    pointers, blockers, empties = set(), [], []
    for row in rows:
        ident = row['item_id']
        original = catalog[ident]
        require(row['key'] == original['key'], 'Item ID/key differs')
        for source_key, catalog_key, hex_key in [('jp_record', 'jp', 'jp_record_hex'), ('source_en_record', 'source_en', 'us_record_hex')]:
            record = row[source_key]
            require(record == original[catalog_key], 'Original item catalog binding differs: ' + row['key'])
            raw = data[source_key]
            offset = record['record_offset']
            require(row[hex_key] == raw[offset:offset+76].hex(), 'Original item metadata differs: ' + row['key'])
            for field in ('name', 'description', 'model'):
                binding = record[field]
                raw_string = bytes.fromhex(binding['raw_hex']) + b'\0'
                require(binding['text'].encode('cp932').hex() == binding['raw_hex'] and raw[binding['offset']:binding['offset']+len(raw_string)] == raw_string, 'Original item bytes/NUL differ')
                require(struct.unpack_from('<I', raw, binding['pointer_offset'])[0] - 0xfef80 == binding['offset'], 'Original item VA differs')
        for field in ('name', 'description'):
            pointer = row['jp_record'][field]['pointer_offset']
            require(pointer not in pointers, 'Duplicate item pointer field')
            pointers.add(pointer)
            jp, en = row['jp_record'][field]['text'], row['target_en'][field]
            if field == 'description' and row.get('source_empty_description_intentionally_preserved'):
                require(jp == en == '', 'False empty original description declaration')
                empties.append(row['key'] + '.description')
            else:
                target(jp, en, row['key'] + '.' + field, blockers)
            require(bool(row['reason'].get(field)), 'Missing item change/retention reason')
        require(row.get('model_status') == 'global_definition_scene_binding_pending', 'Unsupported global item-binding declaration')
    return dict(segment=segment, item_definitions=len(rows), fields=len(pointers),
                original_JP_US_catalog_records_bytes_pointers_checked=True,
                intentionally_empty_source_descriptions=empties, encoding_blockers=blockers,
                meaning_review='manual_separate', actual_scene_acquisition_and_use='pending',
                actual_widths_dynamic_buffers='pending', build_checked=False, runtime_verified=False, iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    print(json.dumps(check(parser.parse_args().segment), ensure_ascii=False, indent=2))
