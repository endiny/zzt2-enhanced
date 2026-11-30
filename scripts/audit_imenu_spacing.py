"""Read-only raster/advance evidence for IMENU help; no font or ISO writes."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def glyphs(name):
    folder = ROOT / 'extracted/jp/archives/ROOT/FONT'
    data = (folder / f'{name}.DAT').read_bytes()
    table = (folder / f'{name}.TBL').read_bytes()
    if data[:4] != b'FONT' or struct.unpack_from('<4I', data, 4) != (144, 6, 24, 2):
        raise ValueError('Unsupported FONT raster format')
    result = {}
    for code in range(32, 127):
        index = struct.unpack_from('<H', table, code * 2)[0]
        raw = data[32 + index * 144:32 + (index + 1) * 144]
        if len(raw) != 144:
            raise ValueError('Invalid glyph index')
        ink = {(x, y) for y in range(24) for x in range(24)
               if raw[y * 6 + x // 4] >> (2 * (x % 4)) & 3}
        result[chr(code)] = ink
    return result, dict(dat_sha256=hashlib.sha256(data).hexdigest(),
                        tbl_sha256=hashlib.sha256(table).hexdigest())


def line_evidence(text, glyph_map, step=12):
    # Unscaled, zero-anchor reconstruction. Common transforms do not remove
    # overlap. This is raster evidence, not an emulator framebuffer capture.
    occupied, overlaps = {}, []
    for i, char in enumerate(text):
        hits = {}
        for x, y in glyph_map[char]:
            point = (i * step + x, y)
            if point in occupied:
                prior = occupied[point]
                hits[prior] = hits.get(prior, 0) + 1
            occupied[point] = i
        overlaps.extend(dict(left_index=prior, right_index=i,
                             pair=text[prior] + char, common_ink_pixels=count)
                        for prior, count in sorted(hits.items()))
    return dict(text=text, assumed_advance=step, overlaps=overlaps)


def main():
    from imenu_text_layout import advances
    spec = json.loads((ROOT / 'translation/dialogue/chapter1_preview.json').read_text(encoding='utf-8'))
    entry = next(e for e in spec['entries'] if e['id'] == 'IMENU_HELP@0x0001E6A4')
    result = dict(id=entry['id'], file=entry['file'], text_offset=entry['offset'],
                  record_pointer_offsets=entry['pointer_offsets'], jp=entry['expected_jp'],
                  target_en=entry['target_en'], build_profile=dict(columns=32, rows=2),
                  runtime_verified=False, runtime_patch_prepared=True,
                  engine_patch='native24_v1',
                  corrected_line_advances=[sum(advances(line)) for line in entry['target_en'].split('\n')],
                  fonts={})
    for name in ('FONTALL', 'FONT_IMENU'):
        chars, source = glyphs(name)
        result['fonts'][name] = dict(source, wide_ascii={char: dict(left=min(x for x, _ in ink),
                    right=max(x for x, _ in ink)) for char, ink in chars.items()
                    if ink and max(x for x, _ in ink) >= 12},
                    lines=[line_evidence(line, chars) for line in entry['target_en'].split('\n')])
    output = ROOT / 'analysis/font/imenu_spacing.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
