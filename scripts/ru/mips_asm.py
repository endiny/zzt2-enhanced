"""RU-owned small MIPS encoder, copied from the verified project assembler.
No runtime dependency on English patch generators.
"""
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
            if kind == 'branch' and ((target-pc-4)%4 or not -32768 <= (target-pc-4)//4 <= 32767):
                raise ValueError(f'Branch out of range: {pc:x}->{target:x}')
            if kind == 'jump' and (target%4 or (target & 0xf0000000) != ((pc+4)&0xf0000000)):
                raise ValueError(f'Jump out of region: {pc:x}->{target:x}')
            value = ((target - pc - 4) // 4 & 65535) if kind == 'branch' else (
                target >> 2 & 0x3ffffff) if kind == 'jump' else (
                target >> 16) if kind == 'hi' else target & 65535
            self.blocks[pc] |= value


