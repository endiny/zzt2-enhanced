"""Guarded one-line choice probe for build/patients.p2s; leaves source intact."""
import copy
import hashlib
import json
import struct
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from news_mips import Machine, DELTA
from playtest_layout import line_width

OLD = b'No, seriously injured patients come\nfirst.'
NEW = b'No, the seriously injured come first.'


def patch(ram):
    data = bytearray(ram)
    allowed = set()
    def write(address, before, after):
        if len(before) != len(after) or bytes(data[address:address+len(before)]) != before:
            raise ValueError(f'Source guard failed at {address:#x}')
        data[address:address+len(after)] = after
        allowed.update(range(address, address+len(after)))
    def word(address, before, after):
        write(address, struct.pack('<I', before), struct.pack('<I', after))
    bank, grid, colors, option = 0x8770F0, 0x60DA60, 0x60E294, 0x62AD50
    following = [b'No, I come first.', b'Fujimiya comes first.', b'This man is right!']
    expected = [*OLD.split(b'\n'), *following]
    assert ram[grid:grid+250] == b''.join(line.ljust(50, b' ') for line in expected)
    for index, (row, count) in enumerate([(0, 2), (2, 1), (3, 1), (4, 1)]):
        record = option+index*0x24
        assert struct.unpack_from('<I', ram, record)[0] == 0x7956A0+index*32
        assert struct.unpack_from('<I', ram, record+8)[0] == row
        assert struct.unpack_from('<I', ram, record+0x10)[0] == row
        assert struct.unpack_from('<I', ram, record+0x18)[0] == count
    # Execute the original JP line counter/width measurement, with explicit CP932 dispatch.
    m = Machine(ram[DELTA:])
    m.put_string(0x1F00000, NEW)
    m.write(m.r[28]-0x4884, 0x1F20000)
    m.write(0x1F20008, 0x193160)
    m.r[4:8] = [0x1F10000, -1, 0x1F00000, 0]
    m.run(0x193520-DELTA)
    width, rows = m.read(0x1F10000, 4), m.read(0x1F10004, 4)
    assert (width, rows) == (20, 1)
    assert line_width(NEW.decode()) <= 480
    write(bank, OLD+b'\0', (NEW+b'\0').ljust(len(OLD)+1, b'\0'))
    write(grid, ram[grid:grid+250], b''.join(line.ljust(50, b' ') for line in [NEW, *following, b'']))
    # Keep the selected first answer green and move the three other palette rows up.
    palette = bytes([17])*len(NEW)+bytes(50-len(NEW))+ram[colors+100:colors+250]+bytes(50)
    write(colors, ram[colors:colors+250], palette)
    word(option+0x14, 19, width)
    word(option+0x18, 2, rows)
    for index, before in enumerate([2, 3, 4], 1):
        for offset in (8, 0x10):
            word(option+index*0x24+offset, before, before-1)
    word(0x62AF94, 5, 4)  # Next row in the menu controller, not the option count.
    assert struct.unpack_from('<I', data, 0x62AF8C)[0] == 4
    differences = {i for i, (a, b) in enumerate(zip(ram, data)) if a != b}
    assert differences <= allowed
    # Exercise the actual recoloring helper: selection moves to row1, then returns.
    m = Machine(bytes(data)[DELTA:])
    for record, source, target in [(option, 17, 15), (option+0x24, 15, 17),
                                    (option+0x24, 17, 15), (option, 15, 17)]:
        m.r[4:8] = [grid, record, source, target]
        m.run(0x191C8C-DELTA)
    assert bytes(m.read(colors+i, 1) for i in range(250)) == palette
    return data, dict(old=OLD.decode(), new=NEW.decode(), changed_ram_bytes=len(differences),
                      native_measured_width=width, native_measured_rows=rows,
                      estimated_full_quad_width=line_width(NEW.decode()),
                      option_count=4, option_start_rows=[0, 1, 2, 3],
                      selection_color_round_trip=True)


def main():
    source, output = map(Path, sys.argv[1:])
    assert source.resolve() != output.resolve()
    source_sha = hashlib.sha256(source.read_bytes()).hexdigest()
    with zipfile.ZipFile(source) as z:
        ram, report = patch(z.read('eeMemory.bin'))
        with zipfile.ZipFile(output, 'w') as out:
            out.comment = z.comment
            for info in z.infolist():
                out.writestr(copy.copy(info), ram if info.filename == 'eeMemory.bin' else z.read(info))
        with zipfile.ZipFile(output) as out:
            assert out.testzip() is None and out.namelist() == z.namelist()
            for name in z.namelist():
                assert out.read(name) == (ram if name == 'eeMemory.bin' else z.read(name))
    assert hashlib.sha256(source.read_bytes()).hexdigest() == source_sha
    report.update(source=str(source), output=str(output), source_sha256=source_sha,
                  output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                  other_zip_members_unchanged=True, zip_crc_verified=True, runtime_verified=False)
    output.with_suffix('.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
