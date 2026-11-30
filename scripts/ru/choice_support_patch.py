# RU-owned frozen adaptation of scripts/choice_color_patch.py; English changes do not propagate automatically.
"""Same-size guarded JP choice row-range recoloring; see docs/research/choice-colors.md."""
import struct

DELTA = 0xfef80
ORIGINAL = bytes.fromhex(
    '1d008010000000001b00a004000000007810838c2a08a3001700201000000000'
    '7410888c2a0808000f0020102d4800001818a800211823012118830034086824'
    '340863800a00661000000000000000007410888c010029252a182801f4ff6014'
    '00000000000000000300001000000000f7ff0010000007a10800e00300000000')


def color_code():
    # +0 retains the public (font,row,from,to) ABI. +12 accepts an option
    # pointer instead of row; option+8 is first row, option+24 is row count.
    words, labels, fixups = [], {}, []

    def emit(w):
        words.append(w)

    def branch(op, rs, rt, target):
        fixups.append((len(words), target))
        emit(op << 26 | rs << 21 | rt << 16)

    emit(0x240a0001)                 # t2=1 (legacy entry)
    branch(4, 0, 0, 'common')
    emit(0)
    emit(0x8caa0018)                 # choice entry: t2=option.rows
    emit(0x8ca50008)                 # a1=option.first_row
    labels['common'] = len(words)
    branch(4, 4, 0, 'end')
    emit(0)
    branch(1, 5, 0, 'end')           # bltz row
    emit(0)
    emit(0x8c831078)                 # total rows
    emit(0x00aa5021)                 # end_row=row+count
    emit(0x006a082a)                 # clamp to total rows
    emit(0x0061500b)                 # movn t2,v1,at
    emit(0x8c881074)                 # columns
    emit(0x00a81818)                 # R5900 mult v1,a1,t0
    emit(0x00831821)                 # font+row*columns
    emit(0x24630834)                 # first color cell
    emit(0x01455023)                 # rows=end_row-row
    emit(0x01485018)                 # R5900 mult t2,t2,t0
    emit(0x006a5021)                 # end cell
    labels['loop'] = len(words)
    emit(0x006a082b)                 # sltu at,v1,t2
    branch(4, 1, 0, 'end')
    emit(0)
    emit(0x80680000)                 # signed palette byte, as original
    branch(5, 8, 6, 'next')
    emit(0)
    emit(0xa0670000)                 # replace matching palette only
    labels['next'] = len(words)
    branch(4, 0, 0, 'loop')
    emit(0x24630001)
    labels['end'] = len(words)
    emit(0x03e00008)
    emit(0)
    for index, name in fixups:
        words[index] |= (labels[name] - index - 1) & 0xffff
    code = struct.pack('<' + 'I' * len(words), *words)
    if len(code) > len(ORIGINAL):
        raise ValueError('Choice color code exceeds original function')
    return code.ljust(len(ORIGINAL), b'\0')


# Six paths: old normal/disabled, new normal/disabled, initial normal/disabled.
SITES = (
    (0x1d39f0, '0800658c2d204002110006242047060c0f000724', 3),
    (0x1d3a0c, '0800658c2d204002120006242047060c10000724', 3),
    (0x1d3a44, '0800658c2d2040020f0006242047060c11000724', 3),
    (0x1d3a60, '0800658c2d204002100006242047060c12000724', 3),
    (0x1d415c, '0800058e2d2060020f0006242047060c11000724', 16),
    (0x1d4178, '0800058e2d206002100006242047060c12000724', 16),
)


def patches():
    yield 0x191c80 - DELTA, ORIGINAL, color_code(), 'choice_color_rows'
    for va, old, reg in SITES:
        old = bytes.fromhex(old)
        new = bytearray(old)
        struct.pack_into('<I', new, 0, reg << 21 | 5 << 11 | 0x2d)  # move a1,option
        struct.pack_into('<I', new, 12, 0x0c000000 | (0x191c8c >> 2))
        yield va - DELTA, old, bytes(new), f'choice_color_call_{va:x}'


def apply_choice_color_patch(original):
    patched, changes = bytearray(original), []
    for offset, old, new, name in patches():
        if original[offset:offset + len(old)] != old:
            raise ValueError(f'Unexpected choice color patch source: {name}')
        patched[offset:offset + len(new)] = new
        changes.append(dict(id=name, kind='engine_patch', offset=offset,
                            capacity=len(old), old_hex=old.hex(), new_hex=new.hex()))
    return bytes(patched), changes
