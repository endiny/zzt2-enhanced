"""Static extension for ELF choice records and bounded caller stack varargs."""
import argparse
import json
import struct
from pathlib import Path

from catalog_choice_menus import audit_file, step, text_record, transfer, signed16
from check_segment_sources import read, require, source

ROOT = Path(__file__).resolve().parents[1]
DELTA = 0xFEF80


def verify_callee(elf):
    # Six argument registers occupy frame+0x60..0x88. The frame is 0x90;
    # the next eight-byte vararg slot is caller sp+0, then caller sp+8.
    expected = {0x1D2F00: 0x27BDFF70, 0x1D2F1C: 0xFFA60060,
        0x1D2F20: 0xFFA70068, 0x1D2F24: 0xFFA80070,
        0x1D2F28: 0xFFA90078, 0x1D2F2C: 0xFFAA0080,
        0x1D2F30: 0xFFAB0088, 0x1D2F94: 0x28830008,
        0x1D2FB4: 0x27A30090, 0x1D2FB8: 0x00641823,
        0x1D2FBC: 0x8C650000, 0x1D3020: 0x26100008,
        0x1D3024: 0x8E05FFF8, 0x1D3028: 0x14A0FFE7}
    for va, value in expected.items():
        require(struct.unpack_from('<I', elf, va - DELTA)[0] == value,
                f'Choice varargs callee changed: {va:#x}')
    return len(expected)


def caller_stack(evidence):
    registers = [None] * 32
    registers[0] = 0
    slots = {}
    # Exclude JAL itself; include delay slot. audit_file already rejects
    # control transfers and incoming branch entries in its straight slice.
    words = list(struct.unpack('<' + 'I' * (len(bytes.fromhex(evidence['code_hex'])) // 4),
                               bytes.fromhex(evidence['code_hex'])))
    for instruction in words[:-2] + words[-1:]:
        require(not transfer(instruction), 'Unexpected caller transfer')
        op, rs, rt = instruction >> 26, (instruction >> 21) & 31, (instruction >> 16) & 31
        imm = signed16(instruction)
        require(not (rt == 29 and op in (8, 9, 13, 15, 25)) and
                not (op == 0 and (instruction >> 11) & 31 == 29), 'Caller sp changed in slice')
        stores = (0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x39, 0x3D, 0x3E, 0x3F, 0x1F)
        require(op not in stores or (rs == 29 and op in (0x28, 0x29, 0x2B, 0x3F, 0x1F)),
                'Unsupported or potentially aliasing caller store')
        if rs == 29 and op in (0x28, 0x29, 0x2B, 0x3F, 0x1F):
            # Only exact aligned SD low words are supported. Any other store
            # potentially overlapping a slot makes it unknown.
            size = {0x28: 1, 0x29: 2, 0x2B: 4, 0x3F: 8, 0x1F: 16}[op]
            for slot in range(0, 64, 8):
                if imm < slot + 8 and imm + size > slot:
                    slots[slot] = registers[rt] if op == 0x3F and imm == slot else None
        step(registers, instruction)
    return slots


def resolve(evidence, overlay, elf):
    args = list(evidence['argument_values'])
    stack_used = 0
    if all(value is not None and value != 0 for value in args):
        verify_callee(elf)
        slots = caller_stack(evidence)
        for slot in range(0, 64, 8):
            value = slots.get(slot)
            require(value is not None, f'Unresolved caller stack slot: {slot:#x}')
            args.append(value)
            stack_used += 1
            if value == 0:
                break
    options = []
    base = struct.unpack_from('<I', overlay, 8)[0]
    for va in args:
        require(va is not None, 'Unresolved choice argument')
        if va == 0:
            require(bool(options), 'Empty choice vector')
            return dict(file=evidence['file'], call_offset=evidence['call_offset'],
                options=options, option_count=len(options), stack_slots_including_terminator=stack_used,
                argument_values=args, proof=(
                    'Original constant slice, bounded stack SD slots and checked varargs callee; '
                    if stack_used else 'Original constant register slice and terminator; ') +
                    'record pointers resolved against each indicated overlay or ELF source file by exact bytes.',
                code_hex=evidence['code_hex'], runtime_verified=False)
        if base <= va < base + len(overlay):
            row = text_record(overlay, base, va)
            row['file'] = evidence['file']
        else:
            row = text_record(elf, DELTA, va)
            row['file'] = 'SLPS_256.06'
        row['key'] = f'{row["file"]}:record@0x{row["record_offset"]:08X}'
        options.append(row)
    raise ValueError('No constant terminator in bounded varargs')


def audit(segment):
    definition = next(r for r in read('translation/plan/segments.json')['segments'] if r['id'] == segment)
    elf = source('jp', 'disc/SLPS_256.06')
    result = dict(segment=segment, extended_resolved=[], unresolved=[], runtime_verified=False, iso_written=False)
    for file in definition['files']:
        overlay = source('jp', f'archives/ROOT/OVERLAY/DISC/{file}')
        for evidence in audit_file(file)['unresolved']:
            try:
                result['extended_resolved'].append(resolve(evidence, overlay, elf))
            except (ValueError, UnicodeError, struct.error) as error:
                result['unresolved'].append(dict(evidence, extension_reason=str(error)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segment')
    args = parser.parse_args()
    report = audit(args.segment)
    (ROOT / f'analysis/segmentation/{args.segment}_choice_extensions.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(segment=args.segment, extended_resolved=len(report['extended_resolved']),
                          unresolved=len(report['unresolved'])), ensure_ascii=False))
