"""Guarded FONT_IMENU native-24 spacing, with matching grid-fragment origins."""
import hashlib
import struct
from functools import lru_cache
from audit_imenu_spacing import glyphs

DELTA = 0xfef80


class Assembler:
    def __init__(self):
        self.blocks, self.labels, self.fixups = {}, {}, []

    def at(self, address):
        self.pc = address

    def label(self, name):
        self.labels[name] = self.pc

    def emit(self, value):
        if self.pc in self.blocks:
            raise ValueError(f'Code overlap at {self.pc:x}')
        self.blocks[self.pc] = value
        self.pc += 4

    def i(self, op, rt, rs, imm):
        self.emit(op << 26 | rs << 21 | rt << 16 | (imm & 65535))

    def r(self, fn, rd, rs, rt=0, sa=0):
        self.emit(rs << 21 | rt << 16 | rd << 11 | sa << 6 | fn)

    def move(self, rd, rs):
        self.r(0x2d, rd, rs)

    def branch(self, op, rs, rt, label):
        self.fixups.append((self.pc, 'branch', label))
        self.emit(op << 26 | rs << 21 | rt << 16)

    def jump(self, label, link=False):
        self.fixups.append((self.pc, 'jump', label))
        self.emit((3 if link else 2) << 26)

    def address(self, rt, label):
        self.fixups.append((self.pc, 'hi', label))
        self.i(15, rt, 0, 0)
        self.fixups.append((self.pc, 'lo', label))
        self.i(13, rt, rt, 0)

    def resolve(self):
        for pc, kind, target in self.fixups:
            target = self.labels[target] if isinstance(target, str) else target
            value = ((target - pc - 4) // 4 & 65535) if kind == 'branch' else (
                target >> 2 & 0x3ffffff) if kind == 'jump' else (
                target >> 16) if kind == 'hi' else target & 65535
            self.blocks[pc] |= value


@lru_cache(maxsize=1)
def metric_table():
    chars, source = glyphs('FONT_IMENU')
    if source['dat_sha256'] != 'f3ece37359cdd780ab4dd9d5f17ce10e24454314e71aefc53bce25501a371a2a':
        raise ValueError('Unexpected FONT_IMENU raster')
    if source['tbl_sha256'] != 'f4ca636ca13a945dd21b6c8c0c2c288d1cd71d6bff9e717a494866fdfbfa89d0':
        raise ValueError('Unexpected FONT_IMENU mapping')
    widths = [max(12, max((x for x, _ in chars[chr(c)]), default=10) + 2) for c in range(32, 127)]
    deltas = [w - 12 for w in widths] + [0]
    return bytes(deltas[i] | deltas[i + 1] << 4 for i in range(0, 96, 2))


def lookup(a, char, table, dest, scratch):
    # Printable ASCII only. Each nibble is extra advance above 12.
    a.i(9, scratch, char, -32)
    a.r(2, dest, 0, scratch, 1)
    a.r(0x21, dest, table, dest)
    a.i(36, dest, dest, 0)
    a.i(12, scratch, scratch, 1)
    a.r(0, scratch, 0, scratch, 2)
    a.r(6, dest, scratch, dest)       # srlv dest,dest,scratch
    a.i(12, dest, dest, 15)


def make_code(scaled_helper=None):
    a = Assembler()
    # Compact equivalent of the original byte/CP932 string traversal.
    a.at(0x32f100); a.label('print')
    a.i(9, 29, 29, -32); a.i(63, 31, 29, 16); a.i(31, 16, 29, 0)
    a.move(16, 4)
    a.i(35, 3, 28, -0x3a78); a.i(35, 3, 3, 0x30); a.i(9, 2, 0, 1)
    a.branch(5, 3, 2, 'print_end'); a.emit(0)
    a.label('print_loop')
    a.i(36, 4, 16, 0)
    a.branch(4, 4, 0, 'print_end'); a.i(9, 16, 16, 1)
    a.i(15, 3, 0, 0x71); a.i(35, 3, 3, -0x3220)
    a.i(9, 2, 0, 1)
    a.branch(4, 3, 2, 'print_char'); a.i(11, 2, 4, 0x80)
    a.branch(5, 2, 0, 'print_char'); a.i(11, 2, 4, 0xa1)
    a.branch(5, 3, 0, 'print_pair'); a.emit(0)
    a.branch(5, 2, 0, 'print_pair'); a.i(11, 2, 4, 0xe0)
    a.branch(5, 2, 0, 'print_char'); a.emit(0)
    a.label('print_pair')
    a.i(36, 2, 16, 0); a.r(0, 4, 0, 4, 8)
    a.r(0x25, 4, 4, 2); a.i(9, 16, 16, 1)
    a.label('print_char')
    a.jump(0x32f230, True); a.emit(0)
    a.jump('print_loop'); a.emit(0)
    a.label('print_end')
    a.i(55, 31, 29, 16); a.i(30, 16, 29, 0)
    a.r(8, 0, 31); a.i(9, 29, 29, 32)
    print_end = a.pc

    # Called instead of the single-character wrapper's glyph-queue call.
    a.label('draw')
    a.i(9, 29, 29, -32); a.i(63, 31, 29, 16); a.i(31, 16, 29, 0)
    a.move(16, 4)
    a.i(35, 3, 28, -0x3a78); a.i(35, 3, 3, 0x30); a.i(9, 2, 0, 1)
    a.branch(5, 3, 2, 'draw_return'); a.emit(0)
    a.jump(0x331910, True); a.emit(0)
    a.i(35, 3, 28, -0x3a78)
    if scaled_helper is not None:
        a.jump(scaled_helper, True); a.move(4, 16)
    else:
        a.jump('enabled', True); a.emit(0)
        a.branch(4, 2, 0, 'draw_end'); a.i(9, 12, 16, -32)
        a.i(11, 12, 12, 95)
        a.branch(4, 12, 0, 'draw_end'); a.emit(0)
        lookup(a, 16, 2, 12, 13)
        a.i(35, 13, 3, 0x28); a.r(0x21, 13, 13, 12); a.i(43, 13, 3, 0x28)
    a.label('draw_end')
    a.jump('advance', True); a.move(4, 16)
    a.label('draw_return')
    a.i(55, 31, 29, 16); a.i(30, 16, 29, 0)
    a.r(8, 0, 31); a.i(9, 29, 29, 32)
    draw_end = a.pc

    # The rest is placed in the old advance function's extent.
    a.at(0x32f3e0); a.label('advance')
    a.i(35, 3, 28, -0x3a78); a.i(35, 5, 3, 0x20)
    a.i(15, 8, 0, 0x71); a.i(35, 8, 8, -0x3220)
    a.i(9, 9, 0, 1)
    a.branch(4, 8, 9, 'half_flag'); a.i(9, 9, 0, 2)
    a.branch(4, 8, 9, 'mode2'); a.i(10, 9, 4, 0x80)
    a.branch(5, 8, 0, 'state'); a.emit(0)
    a.branch(5, 9, 0, 'mode0_half'); a.i(9, 9, 4, -0xa1)
    a.i(11, 9, 9, 0x3f)
    a.branch(4, 9, 0, 'state'); a.emit(0)
    a.label('mode0_half')
    a.i(35, 9, 3, 0x48)
    a.branch(5, 9, 0, 'state'); a.i(35, 9, 3, 0x4c)
    a.label('half_flag')
    # Mode1 branches directly here, so reload for that entry too.
    a.i(35, 9, 3, 0x4c)
    a.branch(4, 9, 0, 'state'); a.emit(0)
    a.label('half')
    a.r(2, 9, 0, 5, 31); a.r(0x21, 5, 5, 9); a.r(3, 5, 0, 5, 1)
    a.jump('state'); a.emit(0)
    a.label('mode2')
    a.i(13, 9, 0, 0xa3a1); a.r(0x23, 9, 4, 9)
    a.i(11, 10, 9, 94)
    a.branch(4, 10, 0, 'mode2_other'); a.i(9, 9, 9, 0x21)
    a.move(4, 9)
    a.label('mode2_other')
    a.i(10, 9, 4, 0x80)
    a.branch(4, 9, 0, 'mode2_special'); a.i(35, 9, 3, 0x4c)
    a.branch(5, 9, 0, 'half'); a.emit(0)
    a.label('mode2_special'); a.i(35, 9, 28, -0x616c)
    a.branch(4, 4, 9, 'half'); a.emit(0)
    a.label('state')
    a.i(35, 8, 3, 0x38)
    a.branch(5, 8, 0, 'check'); a.i(43, 0, 3, 0x38)
    a.i(35, 8, 3, 0x28); a.r(0x21, 8, 8, 5); a.i(43, 8, 3, 0x28)
    a.label('check')
    a.i(35, 8, 3, 0x28); a.i(35, 9, 3, 0x10)
    a.r(0x21, 8, 8, 5); a.r(0x2a, 8, 9, 8)
    a.i(43, 8, 3, 0x34)
    a.branch(4, 8, 0, 'advance_end'); a.i(35, 9, 3, 0x2c)
    a.i(35, 8, 3, 0x24); a.r(0x21, 8, 8, 9)
    a.i(43, 0, 3, 0x28); a.i(43, 8, 3, 0x2c)
    a.label('advance_end'); a.r(8, 0, 31); a.emit(0)
    advance_end = a.pc

    # Shared guard, preserving a0/a1 and v1=window. Only native 24/24 CP932
    # half-width windows using the actually loaded FONT_IMENU are enabled.
    a.label('enabled')
    if scaled_helper is not None:
        a.i(35, 12, 3, 0x20); a.i(9, 12, 12, -1); a.i(11, 12, 12, 128)
        a.branch(4, 12, 0, 'disabled'); a.i(35, 12, 3, 0x18)
        a.i(9, 12, 12, -1); a.i(11, 12, 12, 128)
        a.branch(4, 12, 0, 'disabled'); a.i(35, 12, 3, 0x48)
    else:
        a.i(35, 12, 3, 0x20); a.i(9, 13, 0, 24)
        a.branch(5, 12, 13, 'disabled'); a.i(35, 12, 3, 0x18)
        a.branch(5, 12, 13, 'disabled'); a.i(35, 12, 3, 0x48)
    a.branch(5, 12, 0, 'disabled'); a.i(35, 12, 3, 0x4c)
    a.branch(4, 12, 0, 'disabled'); a.i(15, 12, 0, 0x71)
    a.i(35, 13, 12, -0x3220)
    if scaled_helper is not None:
        a.i(11, 13, 13, 2)
        a.branch(4, 13, 0, 'disabled'); a.i(35, 13, 12, -0x3204)
    else:
        a.branch(5, 13, 0, 'disabled'); a.i(35, 13, 12, -0x3204)
    a.i(15, 12, 0, 0x4d49); a.i(13, 12, 12, 0x5f54)  # filename[8:12]=T_IM
    a.branch(5, 12, 13, 'disabled'); a.emit(0)
    a.address(2, 'metrics'); a.r(8, 0, 31); a.emit(0)
    a.label('disabled'); a.r(8, 0, 31); a.move(2, 0)

    # The known grid renderer emits color fragments consecutively, left to
    # right. Keep the completed fragment's X on the same row; column zero
    # and every other configuration retain the original absolute positioning.
    a.label('fragment')
    a.i(35, 3, 28, -0x3a78); a.move(24, 31)
    a.jump('enabled', True); a.emit(0)
    a.move(31, 24)
    a.branch(4, 2, 0, 'old_position'); a.emit(0)
    a.branch(6, 4, 0, 'old_position'); a.i(35, 12, 3, 0x24)
    a.r(0x18, 12, 5, 12); a.i(35, 13, 3, 0x2c)
    a.branch(5, 12, 13, 'old_position'); a.emit(0)
    a.r(8, 0, 31); a.emit(0)
    a.label('old_position'); a.jump(0x32f5b0); a.emit(0)
    code_end = a.pc
    if draw_end > 0x32f230 or code_end > 0x32f588:
        raise ValueError(f'Engine code exceeds owned functions: {draw_end:x}/{code_end:x}')
    a.at(0x32f230); a.jump('draw'); a.emit(0)
    a.at(0x32f238); a.label('metrics')
    for value in struct.unpack('<12I', metric_table()):
        a.emit(value)
    a.resolve()
    return a, dict(print_end=print_end, draw_end=draw_end, advance_end=advance_end,
                   code_end=code_end, entries=a.labels)


GUARDS = (
    (0x32f100, 0x32f270, '80d0e75dcfc2f0441c632d99e236f1e5ef8a702a91d2ac7f82dd50b1040e263a'),
    (0x32f3e0, 0x32f588, '3c9a7d3a9823b8a48a037a037c2daa1a01c40fad8d37dada63a5e27c0f1e093f'),
)


def apply_imenu_spacing_patch(original, scaled_helper=None):
    a, info = make_code(scaled_helper)
    patched, changes = bytearray(original), []
    for start, end, checksum in GUARDS:
        offset, size = start - DELTA, end - start
        old = original[offset:offset + size]
        if hashlib.sha256(old).hexdigest() != checksum:
            raise ValueError(f'Unexpected IMENU engine code at {start:x}')
        new = b''.join(struct.pack('<I', a.blocks.get(va, 0)) for va in range(start, end, 4))
        patched[offset:offset + size] = new
        changes.append(dict(id=f'imenu_spacing_{start:x}', kind='engine_patch', offset=offset,
                            capacity=size, old_hex=old.hex(), new_hex=new.hex()))
    offset = 0x191b0c - DELTA
    old = struct.pack('<I', 0x0c000000 | (0x32f5b0 >> 2))
    if original[offset:offset + 4] != old:
        raise ValueError('Unexpected grid fragment position call')
    new = struct.pack('<I', 0x0c000000 | (a.labels['fragment'] >> 2))
    patched[offset:offset + 4] = new
    changes.append(dict(id='imenu_fragment_position', kind='engine_patch', offset=offset,
                        capacity=4, old_hex=old.hex(), new_hex=new.hex()))
    return bytes(patched), changes


def scaled_helper_code(address):
    """Return extra advance at actual quad width, leaving legacy advance intact."""
    _, info = make_code(address)
    a=Assembler();a.at(address)
    a.i(9,29,29,-16);a.i(63,31,29,0)
    a.jump(info['entries']['enabled'],True);a.emit(0)
    a.branch(4,2,0,'return');a.i(9,9,4,-32)
    a.i(11,9,9,95);a.branch(4,9,0,'return');a.emit(0)
    lookup(a,4,2,9,10)
    a.i(9,9,9,12);a.i(35,10,3,0x18)
    a.r(0x18,9,9,10);a.i(9,9,9,23);a.i(9,10,0,24)
    a.r(0x1b,0,9,10);a.r(0x12,9,0)  # divu t1,t2; mflo t1
    a.i(35,10,3,0x20);a.r(3,10,0,10,1)
    a.r(0x23,9,9,10);a.branch(6,9,0,'return');a.i(35,10,3,0x28)
    a.r(0x21,10,10,9);a.i(43,10,3,0x28)
    a.label('return');a.i(55,31,29,0);a.r(8,0,31);a.i(9,29,29,16)
    a.resolve()
    return b''.join(struct.pack('<I',a.blocks[pc]) for pc in range(address,a.pc,4))
