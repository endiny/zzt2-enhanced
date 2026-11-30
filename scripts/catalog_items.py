"""Read JP/US global item tables; no game data is modified."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNT, STRIDE, VA_DELTA = 392, 0x4C, 0xFEF80
SOURCES = {'jp': ('SLPS_256.06', 0x2CF6A8),
           'undub': ('SLUS_215.01', 0x2CFE28)}


def cstring(data, va):
    offset = va - VA_DELTA
    if not 0 <= offset < len(data):
        raise ValueError('Item string pointer outside executable')
    raw = data[offset:data.index(0, offset)]
    text = raw.decode('cp932')
    if text.encode('cp932') != raw:
        raise ValueError('Non-roundtrippable item string')
    return dict(offset=offset, text=text, raw_hex=raw.hex())


def read_items(version):
    filename, start = SOURCES[version]
    path = ROOT / 'extracted' / version / 'disc' / filename
    data = path.read_bytes()
    manifest = json.loads((ROOT / 'manifests' / f'{version}.json').read_text(encoding='utf-8'))
    member = next(row for row in manifest['disc'] if row['path'] == filename)
    if hashlib.sha256(data).hexdigest() != member['sha256']:
        raise ValueError(f'Unexpected source executable: {version}')
    result = []
    for index in range(COUNT):
        offset = start + STRIDE * index
        words = struct.unpack_from('<19I', data, offset)
        row = dict(index=index, item_id=words[2], category=words[3],
                   source_file=filename, record_offset=offset,
                   name=cstring(data, words[4]),
                   description=cstring(data, words[5]),
                   model=cstring(data, words[11]))
        row['name']['pointer_offset'] = offset + 0x10
        row['description']['pointer_offset'] = offset + 0x14
        row['model']['pointer_offset'] = offset + 0x2C
        result.append(row)
    if len({row['item_id'] for row in result}) != COUNT:
        raise ValueError('Duplicate item IDs')
    return result


def export_catalog():
    jp, us = read_items('jp'), read_items('undub')
    entries = []
    for left, right in zip(jp, us):
        if (left['item_id'], left['category'], left['model']['text'].casefold()) != (
                right['item_id'], right['category'], right['model']['text'].casefold()):
            raise ValueError(f'Item identity mismatch: index {left["index"]}')
        entries.append(dict(key=f'ITEM_{left["item_id"]:04d}',
                            item_id=left['item_id'], jp=left, source_en=right,
                            pairing_basis='same_unique_item_id_category_and_model_at_same_table_index'))
    return dict(schema_version=1, items=entries, count=COUNT,
                scope='Global item definitions; table membership does not prove chapter availability.',
                runtime_verified=False)


def check_manual(catalog, path):
    manual = json.loads(path.read_text(encoding='utf-8'))
    global_by_key = {row['key']: row for row in catalog['items']}
    seen = set()
    for row in manual['items']:
        if row['key'] in seen:
            raise ValueError('Duplicate manual item key')
        seen.add(row['key'])
        source = global_by_key[row['key']]
        if (row['item_id'], row['global_table_index'], row['category'], row['model'], row['record_offset']) != (
                source['jp']['item_id'], source['jp']['index'], source['jp']['category'],
                source['jp']['model']['text'], source['jp']['record_offset']):
            raise ValueError(f'Manual item identity mismatch: {row["key"]}')
        for field in ('name', 'description'):
            if row['jp'][field] != source['jp'][field]['text']:
                raise ValueError(f'Manual JP mismatch: {row["key"]} {field}')
            if row['source_en'][field] != source['source_en'][field]['text']:
                raise ValueError(f'Manual US mismatch: {row["key"]} {field}')
            target = row['target_en'][field]
            target.encode('ascii')
            if not target.strip() or any(ord(c) < 32 and c != '\n' for c in target):
                raise ValueError(f'Invalid target: {row["key"]} {field}')
            if re.findall(r'\[[^\]]+\]', row['jp'][field]) != re.findall(r'\[[^\]]+\]', target):
                raise ValueError(f'Changed item commands: {row["key"]} {field}')
            for name, source_name in [('offset', 'offset'), ('pointer_offset', 'pointer_offset')]:
                if row['fields'][field][name] != source['jp'][field][source_name]:
                    raise ValueError(f'Manual item location mismatch: {row["key"]} {field}')
                if row['fields'][field]['source_en_' + name] != source['source_en'][field][source_name]:
                    raise ValueError(f'Manual US item location mismatch: {row["key"]} {field}')
        for evidence in row.get('evidence', []):
            source_file = ROOT / evidence['source_path']
            raw = source_file.read_bytes()
            offset = evidence['offset']
            expected = evidence['jp'].encode('cp932') + b'\0'
            if raw[offset:offset + len(expected)] != expected:
                raise ValueError(f'Item evidence mismatch: {row["key"]}')
        for evidence in row.get('resource_evidence', []):
            raw = (ROOT / evidence['source_path']).read_bytes()
            expected = evidence['model_text'].encode('ascii') + b'\0'
            offset = evidence['offset']
            model = source['jp']['model']['text'].casefold()
            shared_ids = sorted(e['item_id'] for e in catalog['items'] if e['jp']['model']['text'].casefold() == model)
            if (raw[offset:offset + len(expected)] != expected
                    or evidence['model_text'].casefold() != model
                    or sorted(evidence['global_item_ids_sharing_model']) != shared_ids
                    or evidence['proof_kind'] != 'resource_reference_not_spawn'
                    or evidence['runtime_verified']):
                raise ValueError(f'Resource evidence mismatch: {row["key"]}')
    for row in manual.get('documents', []) + manual.get('inventory_ui', []):
        sources = [(row['source_path'], row['offset'], row['jp'], row['pointer_offsets'])]
        if row['source_en'] is None:
            if not (row.get('pairing_status') == 'no_semantic_US_match'
                    and row['source_en_path'] is None and row['source_en_offset'] is None
                    and row['source_en_pointer_offsets'] == []):
                raise ValueError(f'Unexplained missing US source: {row["key"]}')
        else:
            sources.append((row['source_en_path'], row['source_en_offset'], row['source_en'], row['source_en_pointer_offsets']))
        for source_path, offset, text, refs in sources:
            raw = (ROOT / source_path).read_bytes()
            expected = text.encode('cp932') + b'\0'
            if raw[offset:offset + len(expected)] != expected:
                raise ValueError(f'Manual source mismatch: {row["key"]}')
            base = struct.unpack_from('<I', raw, 8)[0] if raw[:4] == b'MWo3' else VA_DELTA
            if any(struct.unpack_from('<I', raw, ref)[0] != base + offset for ref in refs):
                raise ValueError(f'Manual source pointer mismatch: {row["key"]}')
        target = row['target_en']
        target.encode('ascii')
        if not target.strip() or any(ord(c) < 32 and c != '\n' for c in target):
            raise ValueError(f'Invalid target: {row["key"]}')
        if re.findall(r'\[[^\]]+\]', row['jp']) != re.findall(r'\[[^\]]+\]', target):
            raise ValueError(f'Changed document/UI commands: {row["key"]}')
    return len(manual['items']), len(manual.get('documents', [])), len(manual.get('inventory_ui', []))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-manual', action='store_true')
    args = parser.parse_args()
    catalog = export_catalog()
    output = ROOT / 'analysis' / 'items'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'global_catalog.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'Exported {COUNT} paired global items; IDs, categories and models agree.')
    if args.check_manual:
        counts = check_manual(catalog, ROOT / 'translation/chapter1/items_catalog.json')
        print(f'Checked manual sources: {counts[0]} items, {counts[1]} documents, {counts[2]} UI strings.')


if __name__ == '__main__':
    main()
