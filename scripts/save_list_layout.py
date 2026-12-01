"""Fit both save-slot location fields on their existing single line."""
import struct
from imenu_spacing_patch import Assembler

MODE = 'inline_fit_v1'
BASE = 0x735f80
START, END = 0x736420, 0x736458


def validate_locations(entries):
    for entry in entries:
        if entry['file'] != 'MCMENU.BIN' or not entry['id'].startswith('MCMENU.BIN:record@'):
            continue
        if not 0x4cb0 <= int(entry['id'].split('@')[1], 16) <= 0x5770:
            continue
        text = entry['target_en']
        if any(not 32 <= ord(c) < 127 for c in text) or len(text) > 46:
            raise ValueError('Save-list field requires a single ASCII line of at most46 characters')


def helper_code(address):
    a = Assembler(); a.at(address)
    a.i(9, 29, 29, -0x50)
    for reg, offset in [(r, (r-16)*8) for r in range(16, 23)]+[(31, 56)]:
        a.i(63, reg, 29, offset)
    a.move(16, 4); a.move(17, 5); a.move(18, 6)
    a.move(19, 0); a.move(20, 0)
    a.branch(4, 16, 0, 'second_length'); a.emit(0)
    a.jump(0x2e4f48, True); a.move(4, 16); a.move(19, 2)
    a.label('second_length')
    a.branch(4, 17, 0, 'measure'); a.emit(0)
    a.jump(0x2e4f48, True); a.move(4, 17); a.move(20, 2)
    a.label('measure'); a.r(0x21, 8, 19, 20)
    a.branch(4, 8, 0, 'done'); a.emit(0)
    a.branch(4, 19, 0, 'size'); a.emit(0)
    a.branch(4, 20, 0, 'size'); a.emit(0)
    a.i(9, 8, 8, 1)  # one half-width space between nonempty fields
    a.label('size'); a.i(9, 8, 8, 1)  # final full glyph quad, not just advance
    a.i(9, 9, 0, 768); a.r(0x1b, 0, 9, 8); a.r(0x12, 21, 0)
    a.i(10, 8, 21, 17); a.branch(5, 8, 0, 'even'); a.emit(0)
    a.i(9, 21, 0, 16)
    a.label('even'); a.i(12, 21, 21, 0xfffe)
    a.i(9, 5, 0, 16); a.jump(0x32f2e0, True); a.move(4, 21)
    a.i(9, 22, 0, 236)
    for pointer, length, label in [(16, 19, 'second'), (17, 20, 'restore')]:
        a.branch(4, length, 0, label); a.emit(0)
        a.move(4, 22); a.jump(0x32f620, True); a.i(9, 5, 18, 54)
        a.jump(0x32f100, True); a.move(4, pointer)
        if pointer == 16:
            a.r(2, 8, 0, 21, 1); a.i(9, 9, 19, 1)
            a.r(0x18, 8, 8, 9); a.r(0x21, 22, 22, 8)
        a.label(label)
    a.i(9, 4, 0, 16); a.jump(0x32f2e0, True); a.i(9, 5, 0, 16)
    a.label('done')
    for reg, offset in [(r, (r-16)*8) for r in range(16, 23)]+[(31, 56)]:
        a.i(55, reg, 29, offset)
    a.r(8, 0, 31); a.i(9, 29, 29, 0x50)
    a.resolve()
    return b''.join(struct.pack('<I', a.blocks[p]) for p in sorted(a.blocks))


def apply(data, address):
    # Lock the whole original print block, including both conditional draws.
    expected = bytes.fromhex(
        '06000012000000003600452688bd0c0cec00042440bc0c0c2d200002'
        '0600c012000000003600452688bd0c0cb201042440bc0c0c2d20c002')
    start, end = START-BASE, END-BASE
    if data[start:end] != expected:
        raise ValueError('Save-list print block differs')
    a = Assembler(); a.at(START)
    a.move(4, 16); a.move(5, 22); a.jump(address, True); a.move(6, 18)
    a.jump(END); a.emit(0)
    while a.pc < END: a.emit(0)
    a.resolve()
    replacement = b''.join(struct.pack('<I', a.blocks[p]) for p in sorted(a.blocks))
    return data[:start]+replacement+data[end:], [dict(id='save_list_inline_fit', offset=start,
        capacity=end-start, old_hex=expected.hex(), new_hex=replacement.hex())]
