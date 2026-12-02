"""Reuse guarded native MES slots; keep uncertain or oversized targets resident."""
from collections import defaultdict
import struct

from en_text_codec import encode_text

MODE = 'native_mes_slots_v1'


def plan(original, entries):
    if original[:4] != b'MWo3':
        raise ValueError('Native MES storage requires MWo3')
    base, code_size = struct.unpack_from('<II', original, 8)
    code_end = 0x40 + code_size
    if not 0x40 <= code_end <= len(original):
        raise ValueError('Invalid MWo3 code boundary')
    refs = defaultdict(set)
    for off in range(0, len(original) - 3, 4):
        refs[struct.unpack_from('<I', original, off)[0]].add(off)
    # Deliberately conservative: even a coincidental low immediate in code
    # holds the slot. This includes byte/halfword accesses to its interior.
    lows = set()
    for off in range(0x40, code_end, 4):
        word = struct.unpack_from('<I', original, off)[0]
        opcode = word >> 26
        if opcode in (9, 13, 25, 26, 27, 30, 31) or opcode >= 32:
            lows.add(word & 65535)
    grouped = defaultdict(list)
    for entry in entries:
        grouped[entry['offset']].append(entry)
    slots = []
    for off, group in sorted(grouped.items()):
        if not all(e['kind'] == 'message' and e['id'].startswith('MES_') for e in group):
            continue
        jp = group[0]['expected_jp'].encode('cp932') + b'\0'
        if any(e['expected_jp'] != group[0]['expected_jp'] for e in group):
            raise ValueError('Conflicting JP source for MES slot')
        if off < code_end or original[off:off + len(jp)] != jp:
            raise ValueError('Native MES source guard failed')
        targets = {encode_text(e['target_en']) + b'\0' for e in group}
        if len(targets) != 1:
            continue
        target = targets.pop()
        if len(target) > len(jp):
            continue
        owned = {ref for e in group for ref in e['pointer_offsets']}
        if not owned or any(ref < code_end or ref % 4 for ref in owned):
            continue
        if refs[base + off] != owned:
            continue
        if any(refs.get(base + off + i) for i in range(1, len(jp))):
            continue
        if any((base + off + i) & 65535 in lows for i in range(len(jp))):
            continue
        # Another known string can overlap this slot, even without an aligned
        # pointer visible in the file. Never overwrite such a source interval.
        if any(other != off and other < off + len(jp) and
               other + len(rows[0]['expected_jp'].encode('cp932')) + 1 > off
               for other, rows in grouped.items()):
            continue
        slots.append(dict(offset=off, capacity=len(jp), address=base + off,
                          ids=[e['id'] for e in group], refs=sorted(owned),
                          old_hex=jp.hex(), new_hex=target.hex()))
    return slots


def apply(modified, original, slots):
    result = bytearray(modified)
    if len(result) != len(original):
        raise ValueError('Native MES storage cannot resize an overlay')
    for row in slots:
        off, size = row['offset'], row['capacity']
        old, new = bytes.fromhex(row['old_hex']), bytes.fromhex(row['new_hex'])
        if len(old) != size or len(new) > size or result[off:off + size] != old:
            raise ValueError('Native MES write guard/conflict')
        result[off:off + len(new)] = new
    return bytes(result)
