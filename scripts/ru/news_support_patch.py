# RU-owned frozen adaptation of scripts/news_layout_patch.py; English changes do not propagate automatically.
"""Checked, same-size JP news patch; see news-dynamic-layout.md."""
import struct


def measurement_code():
    """Two leaf entries: maximum bytes at +0, maximum font units at +12.

    Width entry follows JP CP932 mode 0, half-width enabled, step=21.
    Only caller-saved registers are used. No stack, HI/LO, BSS or relocations.
    """
    words, labels, branches = [], {}, []

    def emit(word):
        words.append(word)

    def label(name):
        labels[name] = len(words)

    def branch(op, rs, rt, target):
        branches.append((len(words), target))
        emit(op << 26 | rs << 21 | rt << 16)

    emit(0x240d0000)                 # addiu t5,zero,0: legacy byte count
    branch(4, 0, 0, 'start')
    emit(0)
    emit(0x240d0001)                 # +12: font units for news draw caller
    label('start')
    emit(0x24020000)                 # max=0
    emit(0x24080000)                 # line=0
    emit(0x2409000a)                 # LF
    label('loop')
    emit(0x90830000)                 # lbu v1,0(a0)
    branch(4, 3, 0, 'finish')
    emit(0x24840001)
    branch(4, 3, 9, 'newline')
    emit(0x240a0001)                 # byte mode: increment=1
    branch(4, 13, 0, 'add')
    emit(0)
    emit(0x2c610080)                 # sltiu at,v1,0x80
    branch(5, 1, 0, 'half')
    emit(0)
    emit(0x2c6100a1)
    branch(5, 1, 0, 'full')
    emit(0)
    emit(0x2c6100e0)
    branch(5, 1, 0, 'half')
    emit(0)
    label('full')
    emit(0x24840001)                 # consume CP932 trail byte
    branch(4, 0, 0, 'add')
    emit(0x240a0015)                 # full-width advance=21
    label('half')
    emit(0x240a000a)                 # half-width advance=10
    label('add')
    emit(0x010a4021)                 # addu t0,t0,t2
    branch(4, 0, 0, 'loop')
    emit(0)
    label('newline')
    emit(0x0048082a)                 # slt at,v0,t0
    emit(0x0101100b)                 # movn v0,t0,at
    branch(4, 0, 0, 'loop')
    emit(0x24080000)                 # reset line in delay slot
    label('finish')
    emit(0x0048082a)
    emit(0x0101100b)
    emit(0x03e00008)
    emit(0)
    for index, target in branches:
        words[index] |= (labels[target] - index - 1) & 0xffff
    code = b''.join(struct.pack('<I', word) for word in words)
    if len(code) > 0x13c:
        raise ValueError('Measurement code exceeds original helper extent')
    return code.ljust(0x13c, b'\0')


ORIGINAL_MEASUREMENT = (
    '90ffbd270a0005246000bfff5000b57f4000b47f3000b37f2000b27f1000b17f0000b07f'
    'd6920b0c2d8080002d200002d2930b0c2d884000370020122d80400001002426d6920b0c'
    '0a00052401002426d2930b0c2d8840002b0020122da0400001002426d6920b0c0a000524'
    '01002426d2930b0c2d8840001f0020122d98400001002426d6920b0c0a00052401002426'
    'd2930b0c2d884000130020122d90400001002426d6920b0c0a00052401002426d2930b0c'
    '2da840000700a0122d884000f81a060c0100a42623182202ffff71242a0851000a884100'
    '23105102ffff52242a0832020a90210223107202ffff53242a0853020a98410223109302'
    'ffff54242a0874020aa0610223101402ffff42242a0882020a1081026000bfdf5000b57b'
    '4000b47b3000b37b2000b27b1000b17b0000b07b0800e0037000bd27'
)

# Exact original bytes are required, independently of the executable SHA check.
PATCHES = (
    (0x86818, '0300a104431005000100a22443100200ffff4224',
     'ffff0224ffffa324fdff6324feff610401004224', 'news_page_count_ceil_div3'),
    (0x86FA4, '00000000', '03000824', 'news_three_line_count'),
    (0x86FC8, '2d406000', '21104600', 'news_three_line_start'),
    (0x31CAA7, '02', '03', 'news_window_height_three'),
    (0x87C60, ORIGINAL_MEASUREMENT, measurement_code().hex(), 'news_measurement'),
    (0x8700C, 'f81a060c', 'fb1a060c', 'news_measure_font_units'),
    (0x86F04, 'f81a060c', 'fb1a060c', 'news_offset_measure_font_units'),
    (0x141320, '1818657003006104431003000100622443100200',
     '2d10a00003000010000000000000000000000000', 'news_center_font_units'),
    (0x141240, '1818677003006104431003000100622443100200',
     '2d10e00003000010000000000000000000000000', 'news_offset_center_font_units'),
)


def apply_news_layout_patch(original):
    patched = bytearray(original)
    changes = []
    for offset, old_hex, new_hex, name in PATCHES:
        old, new = bytes.fromhex(old_hex), bytes.fromhex(new_hex)
        if len(old) != len(new) or original[offset:offset + len(old)] != old:
            raise ValueError(f'Unexpected news patch source: {name}')
        patched[offset:offset + len(new)] = new
        changes.append(dict(id=name, kind='engine_patch', offset=offset,
                            capacity=len(old), old_hex=old_hex, new_hex=new_hex))
    return bytes(patched), changes
