"""Relocate pointer-backed records in verified text regions, keeping anchors.

No executable instructions are rewritten. Code-address candidates, interior
aliases and unaligned references anchor the original string and its padding.
Only explicit, source-checked data record pointers may select new translations.
"""
import bisect
import re
import struct
from collections import defaultdict


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def address_layout(data):
    if data[:4] == b'MWo3':
        return word(data, 8), word(data, 12) + 0x40, [(0x40, word(data, 12) + 0x40)]
    if data[:7] != b'\x7fELF\x01\x01\x01':
        raise ValueError('Unsupported arena container')
    ph = word(data, 28)
    if word(data, ph) != 1:
        raise ValueError('Expected first PT_LOAD')
    base = word(data, ph + 8) - word(data, ph + 4)
    return base, 0x2c0000, [(0, len(data) // 4 * 4)]


def pack_records(original, definition, entries):
    base, data_min, code_ranges = address_layout(original)
    alignment = definition.get('alignment', 8)
    if alignment not in (4, 8, 16):
        raise ValueError('Unsupported arena alignment')
    regions = sorted((r['start'], r['end']) for r in definition['regions'])
    if any(not data_min <= a < b <= len(original) for a, b in regions) or any(a[1] > b[0] for a, b in zip(regions, regions[1:])):
        raise ValueError('Invalid or overlapping text regions')
    starts = [a for a, _ in regions]

    def region_of(offset):
        index = bisect.bisect_right(starts, offset) - 1
        return index if index >= 0 and offset < regions[index][1] else None

    evidence = {r['offset']: bytes.fromhex(r['raw_hex']) for r in definition['source_strings']}
    strings, slots = {}, {}
    for start, end in regions:
        if original[start - 1] != 0 or original[end - 1] != 0:
            raise ValueError('Arena cuts an original string')
        runs = list(re.finditer(rb'[^\0]+', original[start:end]))
        for index, match in enumerate(runs):
            offset, raw = start + match.start(), match.group()
            if evidence.get(offset) != raw:
                raise ValueError(f'Unknown arena bytes at {offset:#x}')
            strings[offset] = raw
            slots[offset] = start + runs[index + 1].start() if index + 1 < len(runs) else end
    if len(strings) != len(evidence):
        raise ValueError('Source string evidence differs from regions')
    ordered = sorted(strings)
    anchored, references, protected_targets = set(), defaultdict(list), defaultdict(set)

    def pin(target):
        i = bisect.bisect_right(ordered, target) - 1
        if i >= 0:
            start = ordered[i]
            if start <= target < slots[start]:
                anchored.add(start)
                protected_targets[start].add(target)

    highs, lows = defaultdict(set), defaultdict(set)
    for start, end in code_ranges:
        for offset in range(start, end - 3, 4):
            ins = word(original, offset)
            op, rs, rt, low = ins >> 26, ins >> 21 & 31, ins >> 16 & 31, ins & 65535
            if op == 15 and rt:
                highs[rt].add(low << 16)
            elif op in (9, 13, 25, 26, 27, 30, 31, *range(32, 64)):
                lows[rs].add((op == 13, low))
    # Check potential addresses against each arena byte instead of forming a
    # quadratic cross-product of all decoded high/low halves in an ELF.
    for start, end in regions:
        for target in range(start, end):
            address = base + target
            low = address & 65535
            signed = low if low < 32768 else low - 65536
            if any(((address - signed) & 0xffffffff) in values and (False, low) in lows[reg] or
                   (address & 0xffff0000) in values and (True, low) in lows[reg] for reg, values in highs.items()):
                pin(target)
    if original[:4] == b'\x7fELF':
        shoff = word(original, 32)
        step, count = struct.unpack_from('<HH', original, 46)
        if count and (step < 40 or shoff + step * count > len(original)):
            raise ValueError('Invalid ELF sections')
        for index in range(count):
            sh = shoff + index * step
            if word(original, sh + 4) != 0x70000006:
                continue
            gp = word(original, word(original, sh + 16) + 20)
            if gp:
                for start, end in regions:
                    for target in range(start, end):
                        delta = (base + target - gp) & 0xffffffff
                        if (delta <= 32767 or delta >= 0xffff8000) and (False, delta & 65535) in lows[28]:
                            pin(target)
    for ref in range(len(original) - 3):
        target = word(original, ref) - base
        if region_of(target) is None:
            continue
        if ref < data_min or ref % 4 or region_of(ref) is not None or target not in strings:
            pin(target)
        else:
            references[target].append(ref)
    edits_by_ref, translated = {}, defaultdict(dict)
    for entry in entries:
        offset = entry['offset']
        old = entry['expected_jp'].encode('cp932')
        new = entry['target_en'].encode('ascii')
        if strings.get(offset) != old:
            raise ValueError(f'Arena source text differs: {entry["id"]}')
        if b'\0' in new or any(c < 32 and c != 10 for c in new):
            raise ValueError('Unsupported target bytes')
        if re.findall(r'\[[^\]]+\]|<(?:mc|mn)>', entry['expected_jp']) != re.findall(r'\[[^\]]+\]|<(?:mc|mn)>', entry['target_en']):
            raise ValueError('Commands changed')
        if not entry['pointer_offsets']:
            raise ValueError('Missing explicit record reference')
        for ref in entry['pointer_offsets']:
            if ref not in references[offset] or word(original, ref) != base + offset:
                raise ValueError('Invalid explicit record reference')
            if ref in edits_by_ref and edits_by_ref[ref] != new:
                raise ValueError('Conflicting targets for one record pointer')
            edits_by_ref[ref] = new
            translated[offset][ref] = new
    # Each payload can serve several references. Preserve JP for every other
    # reference; code/interior anchors always retain their original bytes.
    payload_refs, fixed_payloads, inplace = defaultdict(list), {}, {}
    for offset, raw in strings.items():
        targets = set(translated[offset].values())
        if offset in anchored and len(targets) == 1 and set(translated[offset]) == set(references[offset]):
            new = next(iter(targets))
            capacity = slots[offset] - offset
            if len(new) + 1 <= capacity:
                proposed = new + b'\0' * (capacity - len(new))
                source = original[offset:slots[offset]]
                # Exact-start addresses deliberately see translated text.
                # Every interior/padding alias must retain its original C-string.
                if all(source[t-offset:].split(b'\0', 1)[0] == proposed[t-offset:].split(b'\0', 1)[0]
                       for t in protected_targets[offset] if t != offset):
                    inplace[offset] = new
        if offset in anchored:
            fixed_payloads.setdefault(inplace.get(offset, raw), offset)
        for ref in references[offset]:
            payload = translated[offset].get(ref, raw)
            if offset in anchored and payload == raw:
                continue
            payload_refs[payload].append(ref)
        if offset not in anchored and not references[offset]:
            payload_refs[raw]  # Retain even strings without an enumerated ref.
    free = []
    for start, end in regions:
        cursor = start
        for offset in ordered:
            if not start <= offset < end or offset not in anchored:
                continue
            if cursor < offset:
                free.append([cursor, offset])
            cursor = slots[offset]
        if cursor < end:
            free.append([cursor, end])
    initial_free = sum(b - a for a, b in free)
    placements, contents = dict(fixed_payloads), {}
    for payload in sorted(payload_refs, key=lambda p: (-len(p), p)):
        if payload in placements:
            continue
        fits = []
        for index, (start, end) in enumerate(free):
            target = (start + alignment - 1) // alignment * alignment
            if target + len(payload) + 1 <= end:
                fits.append((end - target - len(payload) - 1, index, target))
        if not fits:
            requested = sum(len(p) + 1 for p in payload_refs if p not in fixed_payloads)
            raise ValueError(f'Arena capacity/fragmentation: payload {len(payload)+1}, free {sum(b-a for a,b in free)}, initially {initial_free}, requested {requested}')
        _, index, target = min(fits)
        start, end = free.pop(index)
        if start < target:
            free.append([start, target])
        after = target + len(payload) + 1
        if after < end:
            free.append([after, end])
        placements[payload] = target
        contents[target] = payload
    modified, allowed = bytearray(original), bytearray(len(original))
    ranges = []
    for start, end in regions:
        modified[start:end] = b'\0' * (end - start)
        allowed[start:end] = b'\1' * (end - start)
        ranges.append(dict(offset=start, capacity=end-start, id='record_arena', kind='record_arena'))
    for offset in anchored:
        modified[offset:slots[offset]] = original[offset:slots[offset]]
        if offset in inplace:
            payload = inplace[offset]
            modified[offset:slots[offset]] = payload + b'\0' * (slots[offset] - offset - len(payload))
    for offset, payload in contents.items():
        modified[offset:offset+len(payload)+1] = payload + b'\0'
    for payload, refs in payload_refs.items():
        for ref in refs:
            struct.pack_into('<I', modified, ref, base + placements[payload])
            allowed[ref:ref+4] = b'\1' * 4
            ranges.append(dict(offset=ref, capacity=4, id='record_arena_pointer', kind='pointer'))
    for entry in entries:
        expected = entry['target_en'].encode('ascii') + b'\0'
        for ref in entry['pointer_offsets']:
            target = word(modified, ref) - base
            if modified[target:target+len(expected)] != expected:
                raise ValueError('Translated record round trip failed')
    for offset, refs in references.items():
        for ref in refs:
            expected = translated[offset].get(ref, strings[offset]) + b'\0'
            target = word(modified, ref) - base
            if modified[target:target+len(expected)] != expected:
                raise ValueError('Untranslated record round trip failed')
    if len(modified) != len(original) or modified[:data_min] != original[:data_min]:
        raise ValueError('Code/header or file size changed')
    if any(a != b and not allowed[i] for i, (a, b) in enumerate(zip(original, modified))):
        raise ValueError('Unplanned arena change')
    return bytes(modified), ranges, dict(strings=len(strings), anchored=len(anchored), translated_in_place=len(inplace),
                                         translated_entries=len(entries), translated_references=len(edits_by_ref),
                                         payloads=len(payload_refs), free_bytes=sum(b-a for a,b in free), initial_free_bytes=initial_free)
