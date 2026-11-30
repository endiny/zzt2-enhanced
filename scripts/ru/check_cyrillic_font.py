"""Check Russian letters in the JP font's inferred 256 + 94x94 table layout.

This is a resource check, not a test of the game's text decoder.
"""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LETTERS = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя'


def slot(char):
    encoded = char.encode('euc_jp')
    assert len(encoded) == 2 and all(0xA1 <= b <= 0xFE for b in encoded)
    return 256 + (encoded[0] - 0xA1) * 94 + encoded[1] - 0xA1


def main():
    report = {'layout': '256 single-byte entries + 94x94 JIS entries; inferred, game decoder not traced', 'fonts': {}}
    for name in ('FONTALL', 'FONT_IMENU'):
        folder = ROOT / 'extracted/jp/archives/ROOT/FONT'
        table = (folder / f'{name}.TBL').read_bytes()
        data = (folder / f'{name}.DAT').read_bytes()
        assert len(table) == 2 * (256 + 94 * 94)
        assert data[:4] == b'FONT'
        entries = {}
        for char in LETTERS + 'Ａａあアαβγ':
            index = slot(char)
            glyph = struct.unpack_from('<H', table, index * 2)[0]
            entry = {'cp932': char.encode('cp932').hex(), 'slot': index,
                     'table_offset': index * 2, 'glyph_index': glyph}
            if glyph != 0xFFFF:
                raster = data[32 + glyph * 144:32 + (glyph + 1) * 144]
                assert len(raster) == 144
                entry['nonzero_raster_bytes'] = sum(b != 0 for b in raster)
            entries[char] = entry
        missing = [char for char in LETTERS if entries[char]['glyph_index'] == 0xFFFF]
        indices = set(struct.unpack('<%dH' % (len(table) // 2), table)) - {0xFFFF}
        count = (len(data) - 32) // 144
        capacity = {'glyph_count': count, 'referenced_glyph_count': len(indices),
                    'unreferenced_glyph_indices': sorted(set(range(count)) - indices),
                    'out_of_bounds_indices': sorted(indices - set(range(count))),
                    'bytes_to_add_66_glyphs': 66 * 144,
                    'expanded_dat_bytes': len(data) + 66 * 144}
        report['fonts'][name] = {'table_sha256': hashlib.sha256(table).hexdigest(),
                                 'missing_russian_letters': missing, 'entries': entries,
                                 'capacity': capacity}
        print(f'{name}: {len(missing)}/66 Russian letters have 0xFFFF; controls:',
              {c: entries[c]['glyph_index'] for c in 'Ａａあアαβγ'})
        print(name, 'capacity:', capacity)
    output = ROOT / 'analysis/ru/font/cyrillic_check.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
