"""Read-only checks for all 181 JP/US inventory UI records and their drafts."""
import argparse
import copy
import hashlib
import json
import re
import struct
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START, END, STRIDE, DELTA, US_SHIFT = 0x2DA9A0, 0x2DC040, 0x20, 0xFEF80, 0x780
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')
PRINTF = re.compile(r'%(?:%|(?:\d+\$)?[-+ #0]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:hh|ll|[hljztL])?[diuoxXfFeEgGaAcspn])')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def text_at(data, offset):
    require(0 <= offset < len(data), 'String offset outside executable')
    end = data.find(b'\0', offset)
    require(end >= offset, 'Missing string terminator')
    raw = data[offset:end]
    text = raw.decode('cp932')
    require(text.encode('cp932') == raw, 'CP932 round-trip failed')
    return text, raw


def source_data():
    result = []
    for version, filename in [('jp', 'SLPS_256.06'), ('undub', 'SLUS_215.01')]:
        path = ROOT / 'extracted' / version / 'disc' / filename
        data = path.read_bytes()
        manifest = json.loads((ROOT / 'manifests' / f'{version}.json').read_text(encoding='utf-8'))
        source = next(row for row in manifest['disc'] if row['path'] == filename)
        require(hashlib.sha256(data).hexdigest() == source['sha256'], f'Source hash mismatch: {version}')
        result.append(data)
    return tuple(result)


def verify(spec, jp, us):
    require(hashlib.sha256(jp).hexdigest() == spec['source_sha256'], 'JP specification hash mismatch')
    require(hashlib.sha256(us).hexdigest() == spec['source_en_sha256'], 'US specification hash mismatch')
    require(spec['elf_va_delta'] == DELTA, 'Wrong executable address conversion')
    table = spec['table']
    require((table['start'], table['end_exclusive'], table['stride'], table['text_pointer_field']) ==
            (START, END, STRIDE, 4), 'Wrong inventory table boundary')
    entries = spec['entries']
    require(len(entries) == 181, 'Expected exactly 181 inventory records')
    require([row['record_offset'] for row in entries] == list(range(START, END, STRIDE)),
            'Missing, repeated, reordered or out-of-table record')
    require(len({row['key'] for row in entries}) == len(entries), 'Duplicate stable key')
    shared_targets, records_by_offset, addresses = {}, defaultdict(list), {}
    for index, row in enumerate(entries):
        record = row['record_offset']
        require(row['table_index'] == index, 'Table index mismatch')
        require(row['key'] == f'SLPS_256.06:record@0x{record:08X}', 'Stable key mismatch')
        require(row['source_path'] == 'extracted/jp/disc/SLPS_256.06', 'Wrong JP source')
        require(row['source_en_path'] == 'extracted/undub/disc/SLUS_215.01', 'Wrong US source')
        require(row['source_en_record_offset'] == record + US_SHIFT, 'US record mismatch')
        require(row['pointer_offsets'] == [record + 4], 'JP pointer field mismatch')
        require(row['source_en_pointer_offsets'] == [record + US_SHIFT + 4], 'US pointer field mismatch')
        require(word(jp, record + 4) == DELTA + row['offset'], 'JP pointer target mismatch')
        require(word(us, record + US_SHIFT + 4) == DELTA + row['source_en_offset'], 'US pointer target mismatch')
        text, raw = text_at(jp, row['offset'])
        source_en, raw_en = text_at(us, row['source_en_offset'])
        require(text == row['jp'] and raw.hex() == row['jp_raw_hex'], 'JP text/raw mismatch')
        require(source_en == row['source_en'] and raw_en.hex() == row['source_en_raw_hex'], 'US text/raw mismatch')
        require(bool(source_en) == (row['source_en_status'] == 'paired_text'), 'Empty US record status mismatch')
        metadata = jp[record:record + 4] + jp[record + 8:record + STRIDE]
        us_record = record + US_SHIFT
        metadata_us = us[us_record:us_record + 4] + us[us_record + 8:us_record + STRIDE]
        require(metadata == metadata_us and metadata.hex() == row['record_metadata_hex'], 'Seven metadata words differ')
        target = row['target_en']
        require(target and target.strip() == target and target.isascii(), 'Empty, padded or non-ASCII target')
        require(not any(ord(c) < 32 and c != '\n' for c in target), 'Unsupported target control byte')
        require(COMMANDS.findall(text) == COMMANDS.findall(target), 'Commands/placeholders changed')
        require(PRINTF.findall(text) == PRINTF.findall(target) and text.count('%') == target.count('%'),
                'Printf specifiers or literal percent changed')
        require(row['meaning_status'] in ('draft', 'draft_ambiguous', 'meaning_checked', 'consistency_checked'),
                'Unexpected review status')
        require(row['build_status'] == 'not_integrated' and not row['runtime_verified'], 'Draft claims integration/runtime check')
        if row['offset'] in shared_targets:
            require(shared_targets[row['offset']] == target, 'Conflicting targets for shared JP string')
        shared_targets[row['offset']] = target
        records_by_offset[row['offset']].append(record)
        addresses[DELTA + row['offset']] = row['offset']
    all_refs = defaultdict(list)
    for index, (value,) in enumerate(struct.iter_unpack('<I', jp[:len(jp) // 4 * 4])):
        if value in addresses:
            all_refs[addresses[value]].append(index * 4)
    for row in entries:
        require(row['all_shared_pointer_offsets'] == all_refs[row['offset']], 'Incomplete/incorrect raw pointer alias list')
        require(row['shared_table_record_offsets'] == records_by_offset[row['offset']], 'Incorrect shared record list')
    return dict(records=len(entries), unique_jp_strings=len(shared_targets),
                empty_us_records=sum(not row['source_en'] for row in entries),
                raw_pointer_fields=sum(len(v) for v in all_refs.values()))


def self_test(spec, jp, us):
    cases = [
        ('commands', lambda s: s['entries'][137].update(target_en='This item was damaged.')),
        ('alias conflict', lambda s: s['entries'][95].update(target_en='A different use restriction.')),
        ('wrong US text', lambda s: s['entries'][93].update(source_en='A fabricated source.')),
        ('news boundary', lambda s: s['table'].update(end_exclusive=END + STRIDE)),
        ('missing record', lambda s: s['entries'].pop()),
        ('missing alias', lambda s: s['entries'][52].update(all_shared_pointer_offsets=[])),
        ('extra printf', lambda s: s['entries'][0].update(target_en='Cannot use %s here.')),
    ]
    for name, mutate in cases:
        altered = copy.deepcopy(spec)
        mutate(altered)
        try:
            verify(altered, jp, us)
        except ValueError:
            continue
        raise AssertionError(f'Invalid draft was accepted: {name}')
    return len(cases)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    args = parser.parse_args()
    draft = json.loads((ROOT / 'translation/chapter1/inventory_messages.json').read_text(encoding='utf-8'))
    jp_data, us_data = source_data()
    result = verify(draft, jp_data, us_data)
    print('PASS:', json.dumps(result))
    if args.self_test:
        print(f'PASS: {self_test(draft, jp_data, us_data)} invalid-draft cases rejected without file changes.')
