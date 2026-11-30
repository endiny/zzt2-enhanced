"""Execute patched integer instructions, including MIPS branch delay slots."""
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from news_layout_patch import PATCHES, apply_news_layout_patch


def execute(words, start, end, initial):
    registers = [0] * 32
    for reg, value in initial.items():
        registers[reg] = value
    pc, delayed, steps = start, None, 0
    while pc != end:
        steps += 1
        if steps > 10000:
            raise AssertionError('Loop failed to terminate')
        word = words[pc]
        op, rs, rt = word >> 26, (word >> 21) & 31, (word >> 16) & 31
        imm = (word & 65535) - (65536 if word & 32768 else 0)
        old_delayed, delayed = delayed, None
        if word == 0:
            pass
        elif op == 9:
            registers[rt] = registers[rs] + imm
        elif op == 0 and word & 63 == 0:
            registers[(word >> 11) & 31] = registers[rt] << ((word >> 6) & 31)
        elif op == 0 and word & 63 in (0x21, 0x2d):
            registers[(word >> 11) & 31] = registers[rs] + registers[rt]
        elif op in (1, 4):
            taken = registers[rs] >= 0 if op == 1 and rt == 1 else registers[rs] == registers[rt]
            delayed = pc + 4 + imm * 4 if taken else pc + 8
        else:
            raise AssertionError(f'Unsupported instruction {word:08x}')
        registers[0] = 0
        pc = old_delayed if old_delayed is not None else pc + 4
    return registers


class NewsLayoutTests(unittest.TestCase):
    def fixture(self):
        data = bytearray(0x31cab0)
        for offset, old, _, _ in PATCHES:
            data[offset:offset + len(bytes.fromhex(old))] = bytes.fromhex(old)
        return bytes(data)

    def test_page_count_and_full_page_coverage(self):
        patched, _ = apply_news_layout_patch(self.fixture())
        words = {i: struct.unpack_from('<I', patched, i)[0] for i in range(0x86818, 0x8682c, 4)}
        for count in range(1, 4097):
            result = execute(words, 0x86818, 0x8682c, {5: count})
            last = result[2]
            self.assertEqual(last, (count + 2) // 3 - 1)
            self.assertEqual(result[5], count)
            visible = [i for page in range(last + 1) for i in range(page * 3, min(page * 3 + 3, count))]
            self.assertEqual(visible, list(range(count)))

    def test_all_three_category_paths(self):
        source = Path(__file__).resolve().parents[1] / 'extracted/jp/disc/SLPS_256.06'
        patched, _ = apply_news_layout_patch(source.read_bytes())
        words = {i: struct.unpack_from('<I', patched, i)[0] for i in range(0x86f94, 0x86fec, 4)}
        for category, stride in ((0, 1), (1, 3), (2, 12)):
            for page in range(100):
                r = execute(words, 0x86f94, 0x86fec, {16: category, 3: 2, 2: 1, 6: page, 5: 123})
                self.assertEqual(r[8], stride)
                self.assertEqual(r[7], 1 if category == 0 else stride * page + 1)

    def test_unexpected_source_is_rejected(self):
        data = bytearray(self.fixture())
        data[0x86824] ^= 1
        with self.assertRaisesRegex(ValueError, 'Unexpected news patch source'):
            apply_news_layout_patch(data)


if __name__ == '__main__':
    unittest.main()
