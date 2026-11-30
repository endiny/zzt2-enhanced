"""Conservative constant-argument audit of direct calls to the choice function."""
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path

from find_text import cstring

ROOT = Path(__file__).resolve().parents[1]
FILES = ('M1_00_00.BIN', 'M1_01_00.BIN', 'M1_01_01.BIN', 'M1_01_05.BIN')
TARGET = 0x1D2F00


def word(data, offset):
    return struct.unpack_from('<I', data, offset)[0]


def signed16(value):
    return (value & 0xffff) - (0x10000 if value & 0x8000 else 0)


def transfer(instruction):
    op, rs, fn = instruction >> 26, (instruction >> 21) & 31, instruction & 63
    return (op in (1, 2, 3, 4, 5, 6, 7, 20, 21, 22, 23)
            or op in (16, 17, 18, 19) and rs == 8
            or op == 0 and fn in (8, 9))


def step(registers, instruction):
    op = instruction >> 26
    rs, rt, rd = (instruction >> 21) & 31, (instruction >> 16) & 31, (instruction >> 11) & 31
    imm, fn = signed16(instruction), instruction & 63
    a, b = registers[rs], registers[rt]
    if instruction == 0:
        pass
    elif op == 15:
        registers[rt] = (instruction & 0xffff) << 16
    elif op in (9, 25):
        registers[rt] = None if a is None else (a + imm) & 0xffffffff
    elif op == 13:
        registers[rt] = None if a is None else a | (instruction & 0xffff)
    elif op == 0 and fn in (0x21, 0x2d, 0x25):
        registers[rd] = None if a is None or b is None else ((a | b) if fn == 0x25 else (a + b) & 0xffffffff)
    elif op == 0 and fn in (0, 2, 3):
        shift = (instruction >> 6) & 31
        registers[rd] = None if b is None else ((b << shift) & 0xffffffff if fn == 0 else b >> shift)
    elif op in (0x28, 0x29, 0x2a, 0x2b, 0x2c, 0x2d, 0x2e, 0x3f, 0x1f):
        pass  # stores, including R5900 SQ; no GPR destination
    elif op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x26, 0x27, 0x37, 0x1e):
        registers[rt] = None  # loads, including R5900 LQ
    elif op == 0:
        registers[rd] = None
    elif op in (8, 10, 11, 12, 14):
        registers[rt] = None
    else:
        # Unsupported/MMI/COP instruction: forget constants rather than
        # accidentally retaining an argument which might have been changed.
        registers[:] = [None] * 32
    registers[0] = 0


def text_record(data, base, address):
    offset = address - base
    if offset < 0x40 or offset + 32 > len(data) or word(data, offset) & 0xff000000 != 0x01000000:
        raise ValueError('Argument is not a supported text record')
    text_offset = word(data, offset + 4) - base
    text, raw = cstring(data, text_offset)
    if not text or any(ord(c) < 32 and c != '\n' for c in text):
        raise ValueError('Invalid text record content')
    ident = None
    if word(data, offset + 8):
        ident, _ = cstring(data, word(data, offset + 8) - base)
        if not ident.startswith('MES_'):
            raise ValueError('Unknown record identifier')
    return dict(record_offset=offset, pointer_offset=offset + 4, text_offset=text_offset,
                jp=text, raw_hex=raw.hex(), mes_id=ident)


def audit_file(file):
    path = ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC' / file
    data = path.read_bytes()
    base, code_size = struct.unpack_from('<II', data, 8)
    end = 0x40 + code_size
    instructions = {o: word(data, o) for o in range(0x40, end, 4)}
    branch_entries = set()
    for offset, instruction in instructions.items():
        op = instruction >> 26
        if op in (1, 4, 5, 6, 7, 20, 21, 22, 23) or op in (16, 17, 18, 19) and (instruction >> 21) & 31 == 8:
            branch_entries.add(offset + 4 + signed16(instruction) * 4)
        elif op == 2:
            branch_entries.add(((instruction & 0x3ffffff) << 2) - base)
    calls = [o for o, instruction in instructions.items() if instruction == 0x0c000000 | (TARGET >> 2)]
    resolved, unresolved = [], []
    for call in calls:
        start = max(0x40, call - 0xa0)
        for o in range(start, call, 4):
            if transfer(instructions[o]):
                start = o + 8
        start = max([start, *[o for o in branch_entries if start <= o <= call]])
        registers = [None] * 32
        registers[0] = 0
        for o in range(start, call, 4):
            step(registers, instructions[o])
        delay = word(data, call + 4)
        if transfer(delay):
            unresolved.append(dict(call_offset=call, reason='Control transfer in delay slot'))
            continue
        step(registers, delay)
        args = registers[6:12]  # a2/a3/t0/t1/t2/t3; function stores these as varargs
        options, failure = [], None
        for value in args:
            if value == 0:
                break
            if value is None:
                failure = 'Unresolved pointer/terminator argument'
                break
            try:
                options.append(text_record(data, base, value))
            except (ValueError, UnicodeError) as error:
                failure = str(error)
                break
        else:
            failure = 'No zero terminator within six register arguments; stack args not analysed'
        evidence = dict(file=file, call_offset=call, target_va=TARGET, block_start=start,
                        code_hex=data[start:call + 8].hex(), argument_values=args,
                        runtime_verified=False)
        if failure or not options:
            unresolved.append(dict(evidence, reason=failure or 'Empty argument vector'))
        else:
            resolved.append(dict(evidence, options=options, option_count=len(options),
                                 proof='Constant record arguments and terminator in straight slice; direct branch entries checked.'))
    return dict(file=file, source_sha256=hashlib.sha256(data).hexdigest(), load_base=base,
                direct_calls=len(calls), resolved=resolved, unresolved=unresolved)


def main():
    files = [audit_file(file) for file in FILES]
    result = dict(files=files, direct_calls=sum(f['direct_calls'] for f in files),
                  resolved=sum(len(f['resolved']) for f in files),
                  unresolved=sum(len(f['unresolved']) for f in files),
                  limitations=['Direct JAL and bounded constant slices only; no claim about indirect callers or executed branches.',
                               'Unsupported instructions forget constants; unresolved calls are not silently accepted.',
                               'This is static menu membership evidence, not runtime layout or consequence validation.'])
    output = ROOT / 'analysis/chapter1'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'choice_menus.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('direct_calls', 'resolved', 'unresolved')}))
    print(json.dumps(dict(option_counts=Counter(m['option_count'] for f in files for m in f['resolved']))))


if __name__ == '__main__':
    main()
