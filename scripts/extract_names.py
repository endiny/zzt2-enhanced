"""Export character name tables from the two verified executables."""
import csv
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TABLES = {'jp': ('SLPS_256.06', 0x306F20), 'undub': ('SLUS_215.01', 0x3076A0)}


def read_table(version):
    executable, start = TABLES[version]
    data = (ROOT / 'extracted' / version / 'disc' / executable).read_bytes()
    assert data[:7] == b'\x7fELF\x01\x01\x01'
    phoff = struct.unpack_from('<I', data, 28)[0]
    kind, offset, address, _, size, *_ = struct.unpack_from('<8I', data, phoff)
    assert kind == 1
    rows, previous = {}, -1
    for record in range(256):
        table_offset = start + record * 20
        flags, ident, *pointers = struct.unpack_from('<5I', data, table_offset)
        if not (previous < ident < 1000 and flags & 15 == 15):
            break
        strings, locations = [], []
        for pointer in pointers:
            location = offset + pointer - address
            assert offset <= location < offset + size
            end = data.index(b'\0', location)
            raw = data[location:end]
            text = raw.decode('cp932')
            assert text.encode('cp932') == raw
            strings.append(text)
            locations.append(location)
        rows[ident] = dict(id=ident, executable=executable, table_offset=table_offset,
                           flags=flags, display=strings[0], surname=strings[1],
                           given=strings[2], string_offsets=locations)
        previous = ident
    return rows


def main():
    jp, en = read_table('jp'), read_table('undub')
    result = []
    for ident in sorted(jp.keys() | en.keys()):
        result.append({'id': ident, 'jp': jp.get(ident), 'undub': en.get(ident)})
    output = ROOT / 'analysis' / 'names'
    output.mkdir(parents=True, exist_ok=True)
    (output / 'character_tables.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    with (output / 'character_tables.csv').open('w', encoding='utf-8-sig', newline='') as f:
        fields = ['id', 'jp_display', 'jp_surname', 'jp_given', 'en_display', 'en_surname', 'en_given']
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for item in result:
            row = {'id': item['id']}
            for key, prefix in [('jp', 'jp'), ('undub', 'en')]:
                for field in ['display', 'surname', 'given']:
                    row[f'{prefix}_{field}'] = (item[key] or {}).get(field, '')
            writer.writerow(row)
    print(f'Name tables: JP={len(jp)}, Undub={len(en)}, shared IDs={len(jp.keys() & en.keys())}')


if __name__ == '__main__':
    main()
