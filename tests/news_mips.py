"""Small instruction runner for actual news/renderer paths, not a PS2 emulator.

Unsupported instructions fail closed; libc strchr/strlen are explicit hooks.
All branches execute their delay slot. R5900 SQ/LQ and MULT rd are decoded
from raw opcode fields, without Capstone's incompatible DSP interpretation.
"""
import struct

DELTA = 0xfef80


def signed(value, bits=32):
    value &= (1 << bits) - 1
    return value - (1 << bits) if value >> (bits - 1) else value


class Machine:
    def __init__(self, data):
        self.data = data
        self.mem = {}
        self.r = [0] * 32
        self.f = [0] * 32  # raw COP1 words for metadata copies, no FP arithmetic
        self.lo = self.hi = 0
        self.r[28], self.r[29] = 0x4929f0, 0x900000
        self.hooks = {}

    def read(self, address, size, signed_value=False):
        raw = bytes(self.mem.get(address + i, self.data[address + i - DELTA]
                                if DELTA <= address + i < DELTA + len(self.data) else 0)
                    for i in range(size))
        return int.from_bytes(raw, 'little', signed=signed_value)

    def write(self, address, value, size=4):
        raw = (value & ((1 << (8 * size)) - 1)).to_bytes(size, 'little')
        self.mem.update({address + i: v for i, v in enumerate(raw)})

    def string(self, address):
        out = bytearray()
        while c := self.read(address + len(out), 1):
            out.append(c)
        return bytes(out)

    def put_string(self, address, text):
        for i, c in enumerate(text + b'\0'):
            self.write(address + i, c, 1)

    def run(self, offset, end=None, limit=100000):
        pc, delayed = offset + DELTA, None
        stops = {v + DELTA for v in (end if isinstance(end, tuple) else (end,))} if end is not None else {0xdead00}
        if end is None:
            self.r[31] = 0xdead00
        for _ in range(limit):
            if pc in stops:
                return pc - DELTA
            if pc in self.hooks:
                self.hooks[pc](self)
                pc = self.r[31]
                continue
            if pc in (0x2e4b58, 0x2e4f48):
                text = self.string(self.r[4])
                if pc == 0x2e4f48:
                    self.r[2] = len(text)
                else:
                    index = text.find(bytes([self.r[5]]))
                    self.r[2] = self.r[4] + index if index >= 0 else 0
                pc = self.r[31]
                continue
            w = self.read(pc, 4)
            op, rs, rt, rd = w >> 26, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
            imm, sa, fn = signed(w & 65535, 16), w >> 6 & 31, w & 63
            r = self.r
            pending, delayed = delayed, None
            if op == 0:
                if fn == 0:
                    r[rd] = signed(r[rt] << sa)
                elif fn == 3:
                    r[rd] = signed(r[rt]) >> sa
                elif fn == 2:
                    r[rd] = (r[rt] & 0xffffffff) >> sa
                elif fn == 6:
                    r[rd] = (r[rt] & 0xffffffff) >> (r[rs] & 31)
                elif fn == 8:
                    delayed = r[rs]
                elif fn == 9:  # JALR: native text controller callbacks
                    delayed = r[rs]
                    r[rd] = pc + 8
                elif fn in (0x21, 0x2d):
                    r[rd] = signed(r[rs] + r[rt])
                elif fn == 0x23:
                    r[rd] = signed(r[rs] - r[rt])
                elif fn == 0x25:
                    r[rd] = r[rs] | r[rt]
                elif fn == 0x26:
                    r[rd] = r[rs] ^ r[rt]
                elif fn == 0x2a:
                    r[rd] = int(signed(r[rs]) < signed(r[rt]))
                elif fn == 0x2b:
                    r[rd] = int((r[rs] & 0xffffffff) < (r[rt] & 0xffffffff))
                elif fn in (0xa, 0xb):
                    if (r[rt] == 0) == (fn == 0xa):
                        r[rd] = r[rs]
                elif fn == 0x12:
                    r[rd] = self.lo
                elif fn == 0x10:
                    r[rd] = self.hi
                elif fn == 0x1b:  # DIVU rs,rt; consumed by scaled FONT_IMENU helper
                    numerator, denominator = r[rs] & 0xffffffff, r[rt] & 0xffffffff
                    self.lo = numerator // denominator if denominator else 0xffffffff
                    self.hi = numerator % denominator if denominator else numerator
                elif fn == 0x18:  # R5900 MULT rd,rs,rt
                    r[rd] = signed(r[rs] * r[rt])
                elif fn == 0x3c:  # DSLL32, used for native signed16 arguments
                    r[rd] = (r[rt] << (sa + 32)) & ((1 << 64) - 1)
                elif fn == 0x3f:  # DSRA32
                    r[rd] = signed(r[rt], 64) >> (sa + 32)
                else:
                    raise AssertionError(f'Unsupported SPECIAL {w:08x} at {pc:x}')
            elif op == 28 and fn == 0x18:  # R5900 MULT1 rd,rs,rt
                r[rd] = signed(r[rs] * r[rt])
            elif op in (9, 25):
                r[rt] = signed(r[rs] + imm)
            elif op in (10, 11):
                r[rt] = int((signed(r[rs]) if op == 10 else r[rs] & 0xffffffff) < imm)
            elif op == 12:
                r[rt] = r[rs] & (w & 65535)
            elif op == 13:
                r[rt] = r[rs] | (w & 65535)
            elif op == 14:
                r[rt] = r[rs] ^ (w & 65535)
            elif op == 15:
                r[rt] = (w & 65535) << 16
            elif op in (1, 4, 5, 6, 7):
                if op == 1:
                    assert rt in (0, 1)
                    take = (signed(r[rs]) >= 0) if rt == 1 else (signed(r[rs]) < 0)
                else:
                    take = {4: r[rs] == r[rt], 5: r[rs] != r[rt],
                            6: signed(r[rs]) <= 0, 7: signed(r[rs]) > 0}[op]
                delayed = pc + 4 + imm * 4 if take else pc + 8
            elif op in (2, 3):
                delayed = ((pc + 4) & 0xf0000000) | (w & 0x3ffffff) << 2
                if op == 3:
                    r[31] = pc + 8
            elif op in (32, 33, 35, 36, 37, 55, 30):
                size = {32: 1, 33: 2, 35: 4, 36: 1, 37: 2, 55: 8, 30: 16}[op]
                r[rt] = self.read(r[rs] + imm, size, op in (32, 33, 35, 55))
            elif op in (40, 41, 43, 63, 31):
                size = {40: 1, 41: 2, 43: 4, 63: 8, 31: 16}[op]
                self.write(r[rs] + imm, r[rt], size)
            elif op == 49:  # LWC1: exact bit copy
                self.f[rt] = self.read(r[rs] + imm, 4)
            elif op == 57:  # SWC1: exact bit copy
                self.write(r[rs] + imm, self.f[rt])
            else:
                raise AssertionError(f'Unsupported {w:08x} at {pc:x}')
            r[0] = 0
            pc = pending if pending is not None else pc + 4
        raise AssertionError(f'Instruction limit at {pc:x}')


def render_page(data, text, origin, rows=3, mode=0):
    """Execute original LF, clip checks and advance; return queued glyph positions.

    Glyph texture lookup/GS submission are outside this model. Position records
    describe the queue input before scale, quarter-width anchor and shadow.
    """
    m, window = Machine(data), 0x800000
    m.write(0x4929f0 - 0x3a78, window)
    m.write(0x70cde0, mode)
    for off, value in {8: origin, 0x10: 630, 0x14: rows * 21, 0x20: 21,
                       0x24: 21, 0x4c: 1}.items():
        m.write(window + off, value)
    positions = []
    for char in text:
        if char == 10:
            m.r[4] = char
            m.run(0x232990)  # actual g2d LF, including +34/+38 state
        else:
            m.r[6] = window
            reached = m.run(0x2329cc, (0x232a18, 0x232c68))
            # Reaching end means visible; epilogue is reached for clipped glyphs.
            if reached == 0x232a18:
                positions.append((char, origin + m.read(window + 0x28, 4, True),
                                  m.read(window + 0x2c, 4, True)))
        m.r[4] = char
        m.run(0x230460)  # actual advance, width comparison and newline flags
    return positions, m
