"""RU CP932 adaptation of the shared conservative same-size pool packer.
The shared English packer is unchanged.
"""
import re
import struct
import unicodedata
from text_layout import color_visible_length


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def reject_elf_code_references(data, base, start, end):
    """Scan every aligned ELF word, without guessing where stripped code ends."""
    for offset in range(0, len(data) - 3, 4):
        ins = word(data, offset)
        if ins >> 26 != 15:
            continue
        high, reg = (ins & 65535) << 16, ins >> 16 & 31
        if not reg:
            continue
        # Consider ADDIU/DADDIU and load offsets as well as unsigned ORI.
        for after in range(offset + 4, min(offset + 132, len(data) - 3), 4):
            low_ins = word(data, after)
            op, rs, low = low_ins >> 26, low_ins >> 21 & 31, low_ins & 65535
            if rs != reg or op not in (9, 13, 25, 32, 33, 35, 36, 37, 39, 55):
                continue
            address = high | low if op == 13 else (high + (low if low < 32768 else low - 65536)) & 0xffffffff
            if start <= address - base < end:
                raise ValueError(f'ELF code-address candidate into pool at {offset:#x}/{after:#x}')
    # Reject possible direct GP-relative uses if the ELF records a GP value.
    shoff, step, count = word(data, 32), struct.unpack_from('<H', data, 46)[0], struct.unpack_from('<H', data, 48)[0]
    for index in range(count):
        sh = shoff + index * step
        if word(data, sh + 4) != 0x70000006:
            continue
        gp = word(data, word(data, sh + 16) + 20)
        if not gp:
            continue
        for offset in range(0, len(data) - 3, 4):
            ins = word(data, offset)
            if ins >> 21 & 31 != 28 or ins >> 26 not in (9, 25, 32, 33, 35, 36, 37, 39, 55):
                continue
            low = ins & 65535
            address = (gp + (low if low < 32768 else low - 65536)) & 0xffffffff
            if start <= address - base < end:
                raise ValueError(f'GP-relative ELF reference into pool at {offset:#x}')
    return 0


def register_written(instruction, register):
    op, rt, rd = instruction >> 26, instruction >> 16 & 31, instruction >> 11 & 31
    if op == 0:
        return rd == register and instruction & 63 not in (8, 12, 13, 16, 17, 18, 19, 24, 25, 26, 27)
    if op in (8, 9, 10, 11, 12, 13, 14, 15, 24, 25, 26, 27, 30, 32, 33, 34, 35, 36, 37, 38, 39, 55):
        return rt == register
    if op == 28:
        return rd == register
    if op in (16, 17, 18):
        return instruction >> 21 & 31 in (0, 1, 2) and rt == register
    return register == 31 and op == 3


def reject_code_references(data, base, code_end, start, end):
    """Conservatively inspect compatible LUI/low cross-products, resolving each locally."""
    high_values = {}
    for offset in range(0x40, code_end, 4):
        ins = word(data, offset)
        if ins >> 26 == 15:
            high_values.setdefault(ins >> 16 & 31, set()).add((ins & 65535) << 16)
    candidates = 0
    for offset in range(0x40, code_end, 4):
        ins = word(data, offset)
        op, rs, low = ins >> 26, ins >> 21 & 31, ins & 65535
        if op not in (9, 13):
            continue
        signed = low if low < 32768 else low - 65536
        def address(high):
            return ((high + signed) if op == 9 else high | low) & 0xffffffff
        if not any(start <= address(high) - base < end for high in high_values.get(rs, ())):
            continue
        candidates += 1
        resolved = False
        for previous in range(offset - 4, max(0x3c, offset - 128), -4):
            prior = word(data, previous)
            if prior >> 26 == 15 and prior >> 16 & 31 == rs:
                actual = address((prior & 65535) << 16) - base
                if start <= actual < end:
                    raise ValueError(f'Code directly addresses string pool at {offset:#x}; unsupported')
                resolved = True
                break
            if register_written(prior, rs):
                raise ValueError(f'Ambiguous code address candidate at {offset:#x}')
        if not resolved:
            raise ValueError(f'Unresolved code address candidate at {offset:#x}')
    return candidates


def repack_pool(original, definition, entries):
    start, end = definition['start'], definition['end']
    alignment = definition.get('alignment', 8)
    elf = definition.get('container') == 'elf'
    if elf:
        if original[:7] != b'\x7fELF\x01\x01\x01':
            raise ValueError('Expected ELF32 little endian')
        ph = word(original, 28)
        if word(original, ph) != 1:
            raise ValueError('Expected first PT_LOAD')
        base = word(original, ph + 8) - word(original, ph + 4)
        code_end = definition['reference_min_offset']
    else:
        base, code_size = word(original, 8), word(original, 12)
        code_end = 0x40 + code_size
    if not (code_end <= start < end <= len(original)) or alignment not in (1, 2, 4, 8, 16):
        raise ValueError('Invalid pool definition')
    if start and original[start - 1] != 0 or original[end - 1] != 0:
        raise ValueError('Pool splits a string')
    strings = {}
    for match in re.finditer(rb'[^\0]+', original[start:end]):
        offset, raw = start + match.start(), match.group()
        text = raw.decode('cp932')
        if text.encode('cp932') != raw or any(unicodedata.category(c)[0] == 'C' and c not in '\n\r\t' for c in text):
            raise ValueError(f'Pool contains non-text data at {offset:#x}')
        strings[offset] = raw
    replacements = {}
    for entry in entries:
        offset = entry['offset']
        if strings.get(offset) != entry['expected_jp'].encode('cp932'):
            raise ValueError(f'Pool source mismatch: {entry["id"]}')
        new = entry['target_ru'].encode('cp932')
        if any(c < 32 and c != 10 for c in new):
            raise ValueError('Unexpected control bytes')
        commands = r'\[[^\]]+\]|<(?:mc|mn)>'
        if re.findall(commands, entry['expected_jp']) != re.findall(commands, entry['target_ru']):
            raise ValueError('Text commands/placeholders changed')
        if max(map(color_visible_length, entry['target_ru'].split('\n'))) > entry.get('max_line_length', 39):
            raise ValueError(f'Probe line exceeds editorial limit: {entry["id"]}')
        if 'max_lines' in entry and len(entry['target_ru'].split('\n')) > entry['max_lines']:
            raise ValueError(f'Text exceeds visible line count: {entry["id"]}')
        if offset in replacements and replacements[offset] != new:
            raise ValueError('Conflicting edits of shared source text')
        for ref in entry['pointer_offsets']:
            if word(original, ref) != base + offset:
                raise ValueError('Expected text reference mismatch')
        replacements[offset] = new
    code_candidates = (reject_elf_code_references(original, base, start, end) if elf else
                       reject_code_references(original, base, code_end, start, end))
    references = []
    for offset in range(len(original) - 3):
        target = word(original, offset) - base
        if start <= target < end:
            if offset < code_end or offset % 4 or start <= offset < end:
                raise ValueError(f'Unsupported code/unaligned/pool reference at {offset:#x}')
            if target not in strings:
                raise ValueError(f'Reference to padding or interior string at {offset:#x}')
            references.append((offset, target))
    if 'reference_offsets' in definition and {r[0] for r in references} != set(definition['reference_offsets']):
        raise ValueError('Actual pool references differ from verified allowlist')
    packed, mapping = bytearray(end - start), {}
    cursor = start
    for offset, source in strings.items():
        cursor = (cursor + alignment - 1) // alignment * alignment
        content = replacements.get(offset, source)
        if cursor + len(content) + 1 > end:
            raise ValueError(f'Pool overflow: {cursor + len(content) + 1 - end} extra bytes required')
        mapping[offset] = cursor
        packed[cursor-start:cursor-start+len(content)] = content
        cursor += len(content) + 1
    modified = bytearray(original)
    modified[start:end] = packed
    allowed = bytearray(len(original))
    allowed[start:end] = b'\1' * (end - start)
    patch_ranges = [{'offset': start, 'capacity': end - start, 'id': 'string_pool', 'kind': 'pool'}]
    for ref, old_target in references:
        struct.pack_into('<I', modified, ref, base + mapping[old_target])
        allowed[ref:ref+4] = b'\1' * 4
        patch_ranges.append({'offset': ref, 'capacity': 4, 'id': 'pool_reference', 'kind': 'pointer'})
    for offset, source in strings.items():
        target = mapping[offset]
        content = replacements.get(offset, source)
        if modified[target:target+len(content)+1] != content + b'\0':
            raise ValueError('Repacked string validation failed')
    for ref, target in references:
        if word(modified, ref) != base + mapping[target]:
            raise ValueError('Updated reference validation failed')
    if any(a != b and not allowed[i] for i, (a, b) in enumerate(zip(original, modified))):
        raise ValueError('Change outside permitted pool and pointer ranges')
    assert original[:code_end] == modified[:code_end] and len(original) == len(modified)
    report = dict(start=start, end=end, alignment=alignment, strings=len(strings),
                  translated_strings=len(replacements), references=len(references),
                  used_bytes=cursor-start, free_bytes=end-cursor,
                  resolved_false_code_candidates=code_candidates,
                  mapping=[{'old_offset': old, 'new_offset': new} for old, new in mapping.items()])
    return bytes(modified), patch_ranges, report
