"""Inspect US texture font 1001 and compare its original glyphs with JP FONTALL."""
import json
import struct
from pathlib import Path

from inspect_font import CHARS, ROOT, png, read_font


def main():
    output = ROOT / 'analysis/font'
    output.mkdir(parents=True, exist_ok=True)
    data = (ROOT / 'extracted/undub/archives/ROOT/TEX/1001.TM2').read_bytes()
    assert data[:4] == b'TIM2'
    image_size = struct.unpack_from('<I', data, 24)[0]
    header_size, colors = struct.unpack_from('<HH', data, 28)
    width, height = struct.unpack_from('<HH', data, 36)
    assert (width, height, colors, data[35]) == (384, 384, 16, 4)
    start = 16 + header_size
    assert image_size == width * height // 2
    palette = data[start + image_size:start + image_size + colors * 4]

    def pixel(x, y):
        i = y * width + x
        index = (data[start + i // 2] >> (4 * (i % 2))) & 15
        r, g, b, alpha = palette[index * 4:index * 4 + 4]
        return r, g, b, min(alpha * 2, 255)

    atlas = bytearray()
    for y in range(height):
        for x in range(width):
            r, g, b, alpha = pixel(x, y)
            atlas.extend((r * alpha // 255, g * alpha // 255, b * alpha // 255))
    png(output / 'undub_font_atlas.png', width, height, atlas)

    exe = (ROOT / 'extracted/undub/disc/SLUS_215.01').read_bytes()
    phoff = struct.unpack_from('<I', exe, 28)[0]
    _, file_offset, virtual_address, _, file_size, *_ = struct.unpack_from('<8I', exe, phoff)
    # Confirmed argument of the width-table setter in FontLoad, file offset 0x241940.
    table_address = 0x44D020
    table_offset = table_address - virtual_address + file_offset
    assert file_offset <= table_offset and table_offset + 512 <= file_offset + file_size
    advances = struct.unpack_from('<256h', exe, table_offset)
    jp, us = read_font('FONTALL'), {}
    for char in CHARS:
        ox, oy = ord(char) % 16 * 24, ord(char) // 16 * 24
        pixels = [[pixel(ox + x, oy + y)[3] for x in range(24)] for y in range(24)]
        points = [(x, y) for y, row in enumerate(pixels) for x, value in enumerate(row) if value]
        us[char] = dict(pixels=pixels, advance=advances[ord(char)],
                        bbox=[min(p[0] for p in points), min(p[1] for p in points),
                              max(p[0] for p in points), max(p[1] for p in points)])
    report = dict(texture='TEX/1001.TM2', width=width, height=height,
                  columns=16, rows=16, cell_width=24, cell_height=24, bpp=4,
                  width_table_address=table_address, width_table_offset=table_offset,
                  advances_ascii={chr(c): advances[c] for c in range(32, 127)},
                  glyphs={char: {key: value for key, value in entry.items() if key != 'pixels'}
                          for char, entry in us.items()})
    (output / 'undub_font_metrics.json').write_text(json.dumps(report, indent=2), encoding='utf-8')

    scale, margin = 7, 14
    cell_w, cell_h = 24 * scale + 14, 24 * scale + 28
    sheet_width, sheet_height = len(CHARS) * cell_w + margin * 2, cell_h * 2 + margin * 2
    sheet = bytearray([24, 28, 34] * (sheet_width * sheet_height))

    def dot(x, y, color):
        pos = (y * sheet_width + x) * 3
        sheet[pos:pos + 3] = bytes(color)

    for row_index, font in enumerate([jp, us]):
        for column, char in enumerate(CHARS):
            ox, oy = margin + column * cell_w, margin + row_index * cell_h
            for y, row in enumerate(font[char]['pixels']):
                for x, value in enumerate(row):
                    level = [30, 100, 175, 250][value] if row_index == 0 else max(30, value)
                    for yy in range(scale):
                        for xx in range(scale):
                            dot(ox + x * scale + xx, oy + y * scale + yy, (level, level, level))
            for x in range(24 * scale):
                if x % 8 < 4:
                    dot(ox + x, oy + 19 * scale, (55, 140, 210))
                dot(ox + x, oy + 24 * scale, (240, 90, 90))
    png(output / 'jp_undub_glyph_comparison.png', sheet_width, sheet_height, sheet)
    print(json.dumps(report['glyphs']))
    print('US texture atlas, metrics and JP/US comparison exported.')


if __name__ == '__main__':
    main()
