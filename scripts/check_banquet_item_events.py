"""Verify source records, shared strings, commands and five item-choice calls."""
import hashlib
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def string(data, offset):
    return data[offset:data.index(0, offset)].decode('cp932')


def verify(path):
    spec = json.loads(path.read_text(encoding='utf-8'))
    jp = (ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC/M1_01_00.BIN').read_bytes()
    us = (ROOT / 'extracted/undub/archives/ROOT/OVERLAY/DISC/M1_01_00.BIN').read_bytes()
    assert hashlib.sha256(jp).hexdigest() == spec['source_sha256']
    assert hashlib.sha256(us).hexdigest() == spec['source_en_sha256']
    jb, ub = word(jp, 8), word(us, 8)
    assert (jb, ub) == (spec['loadbase_jp'], spec['loadbase_source_en'])
    seen, shared_targets = set(), {}
    for row in spec['entries']:
        assert row['key'] not in seen
        seen.add(row['key'])
        offset, record = row['offset'], row['record_offset']
        assert row['pointer_offsets'] == [record + 4]
        assert word(jp, record + 4) == jb + offset
        assert string(jp, offset) == row['jp']
        assert word(us, record + 4) == ub + row['source_en_offset']
        assert string(us, row['source_en_offset']) == row['source_en']
        assert jp[record:record + 4] == us[record:record + 4]
        assert jp[record + 8:record + 32] == us[record + 8:record + 32]
        # The selected records have no MES-ID pointer; shared strings may still
        # be used by MES elsewhere, and those aliases are recorded separately.
        assert word(jp, record + 8) == 0
        assert row['target_en'] and row['target_en'].isascii()
        assert re.findall(r'\[[^\]]+\]', row['jp']) == re.findall(r'\[[^\]]+\]', row['target_en'])
        if offset in shared_targets:
            assert shared_targets[offset] == row['target_en']
        shared_targets[offset] = row['target_en']
        actual_refs = [i for i in range(0x40, len(jp) - 3, 4) if word(jp, i) == jb + offset]
        assert actual_refs == row['all_shared_pointer_offsets']
    by_record = {row['record_offset']: row for row in spec['entries']}
    for menu in spec['menus']:
        lo, hi = menu['source_code_range']
        assert jp[lo:hi].hex() == menu['source_code_hex']
        registers = {}
        for offset in range(lo, menu['call_offset'], 4):
            instruction = word(jp, offset)
            op, rs, rt = instruction >> 26, (instruction >> 21) & 31, (instruction >> 16) & 31
            imm = instruction & 65535
            if op == 15:
                registers[rt] = imm << 16
            elif op == 9 and rs in registers:
                registers[rt] = registers[rs] + (imm - 65536 if imm & 32768 else imm)
        assert [registers[6], registers[7]] == [jb + r for r in menu['option_record_offsets']]
        instruction = word(jp, menu['call_offset'])
        assert instruction >> 26 == 3
        assert (instruction & 0x3FFFFFF) << 2 == menu['call_target_va']
        # The third choice pointer is passed as zero in the delay slot.
        assert word(jp, menu['call_offset'] + 4) == 0x0000402D
        assert all(by_record[r]['kind'] == 'choice_option' for r in menu['option_record_offsets'])
    return len(spec['entries']), len(shared_targets), len(spec['menus'])


if __name__ == '__main__':
    records, strings, menus = verify(ROOT / 'translation/chapter1/banquet_item_events.json')
    print(f'PASS: {records} source records, {strings} unique JP strings, {menus} two-option calls; commands and aliases preserved.')
