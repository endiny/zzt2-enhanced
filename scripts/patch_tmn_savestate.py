"""Make a guarded, separate TMN layout probe from the supplied PCSX2 state."""
import argparse
import copy
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from news_mips import DELTA, Machine

CHANGES = (
    (0x8B0860, 'The rain is still showing no sign of\nstopping,',
     'The rain is still showing no\nsign of stopping,'),
    (0x8B0890, "and the breach in the Haneshiro\nRiver's banks continues to widen.",
     "and the Haneshiro River's\nbreach continues to widen."),
    (0x8B0910, 'We will bring you further\ninformation as it becomes available.',
     'We will bring further news\nas it becomes available.'),
)


def render(ram, text):
    """Run original LF/clip/advance with a conservative 300x42, step21 model.

    This is a placement estimate, not captured TMN call arguments.
    Texture submission and GS output are deliberately outside this check.
    """
    m, window = Machine(ram[DELTA:]), 0x800000
    m.write(0x4929F0 - 0x3A78, window)
    m.write(0x70CDE0, 0)
    for off, value in {0x10: 300, 0x14: 42, 0x20: 21,
                       0x24: 21, 0x4C: 1}.items():
        m.write(window + off, value)
    positions = []
    for char in text.encode('ascii'):
        if char == 10:
            m.r[4] = char
            m.run(0x232990)
        else:
            m.r[6] = window
            reached = m.run(0x2329CC, (0x232A18, 0x232C68))
            if reached == 0x232A18:
                positions.append((char, m.read(window + 0x28, 4, True),
                                  m.read(window + 0x2C, 4, True)))
        m.r[4] = char
        m.run(0x230460)
    return positions


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        raise ValueError('Source state must remain untouched')
    source_sha = hashlib.sha256(args.source.read_bytes()).hexdigest()
    with zipfile.ZipFile(args.source) as original:
        ram = original.read('eeMemory.bin')
        patched = bytearray(ram)
        report = []
        for address, old, new in CHANGES:
            expected = old.encode('ascii') + b'\0'
            if ram[address:address + len(expected)] != expected:
                raise ValueError(f'Unexpected source text at {address:#x}')
            replacement = new.encode('ascii') + b'\0'
            assert len(new.split('\n')) == 2
            assert max(map(len, new.split('\n'))) <= 28
            if len(replacement) > len(expected):
                raise ValueError('Replacement exceeds the existing allocation')
            positions = render(ram, new)
            assert bytes(c for c, _, _ in positions) == new.replace('\n', '').encode('ascii')
            assert all(0 <= y < 42 and 0 <= x and x + 21 <= 300 for _, x, y in positions)
            assert [sum(y == row * 21 for _, _, y in positions) for row in range(2)] == list(map(len, new.split('\n')))
            patched[address:address + len(expected)] = replacement.ljust(len(expected), b'\0')
            report.append(dict(address=hex(address), old=old, new=new,
                               line_lengths=list(map(len, new.split('\n'))),
                               glyphs_checked=len(positions)))
        with zipfile.ZipFile(args.output, 'w') as output:
            output.comment = original.comment
            for info in original.infolist():
                output.writestr(copy.copy(info), patched if info.filename == 'eeMemory.bin' else original.read(info))
        with zipfile.ZipFile(args.output) as output:
            assert output.testzip() is None
            assert output.namelist() == original.namelist()
            for name in original.namelist():
                assert output.read(name) == (patched if name == 'eeMemory.bin' else original.read(name))
    assert hashlib.sha256(args.source.read_bytes()).hexdigest() == source_sha
    allowed = set()
    for address, old, _ in CHANGES:
        allowed.update(range(address, address + len(old) + 1))
    delta = [i for i, (a, b) in enumerate(zip(ram, patched)) if a != b]
    assert set(delta) <= allowed
    receipt = dict(source=str(args.source), output=str(args.output),
                   source_sha256=source_sha,
                   output_sha256=hashlib.sha256(args.output.read_bytes()).hexdigest(),
                   changed_ram_bytes=len(delta), changes=report,
                   model='Conservative 28 ASCII columns; 300x42 step21 estimate, not captured runtime arguments',
                   verified='ZIP CRC; all other members identical; original MIPS LF/clip/advance',
                   runtime_verified=False)
    args.output.with_suffix('.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
