"""Decode the original 24x24, 2bpp FONT glyphs and render an inspection sheet."""
import binascii
import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHARS = 'aengypqjhi'


def read_font(name):
    folder = ROOT / 'extracted/jp/archives/ROOT/FONT'
    data = (folder / f'{name}.DAT').read_bytes()
    table = (folder / f'{name}.TBL').read_bytes()
    assert data[:4] == b'FONT'
    stride, row_bytes, height, bpp = struct.unpack_from('<4I', data, 4)
    assert (stride, row_bytes, height, bpp) == (144, 6, 24, 2)
    assert (len(data) - 32) % stride == 0
    result = {}
    for char in CHARS:
        index = struct.unpack_from('<H', table, ord(char) * 2)[0]
        offset = 32 + index * stride
        glyph = data[offset:offset + stride]
        assert len(glyph) == stride
        pixels = [[(glyph[y * row_bytes + x // 4] >> (2 * (x % 4))) & 3
                   for x in range(24)] for y in range(height)]
        points = [(x, y) for y, row in enumerate(pixels) for x, value in enumerate(row) if value]
        result[char] = dict(glyph_index=index, file_offset=offset, pixels=pixels,
                            bbox=[min(p[0] for p in points), min(p[1] for p in points),
                                  max(p[0] for p in points), max(p[1] for p in points)])
    return result


def png(path, width, height, pixels):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', binascii.crc32(kind + body) & 0xffffffff)
    scan = b''.join(b'\0' + bytes(pixels[y * width * 3:(y + 1) * width * 3]) for y in range(height))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(scan)) + chunk(b'IEND', b''))


def main():
    output = ROOT / 'analysis/font'
    output.mkdir(parents=True, exist_ok=True)
    fonts = {name: read_font(name) for name in ('FONTALL', 'FONT_IMENU')}
    scale, cell_w, cell_h, margin = 7, 24 * 7 + 14, 24 * 7 + 28, 14
    width, height = cell_w * len(CHARS) + margin * 2, cell_h * len(fonts) + margin * 2
    sheet = bytearray([24, 28, 34] * (width * height))

    def dot(x, y, color):
        pos = (y * width + x) * 3
        sheet[pos:pos + 3] = bytes(color)

    for row, glyphs in enumerate(fonts.values()):
        for column, char in enumerate(CHARS):
            ox, oy = margin + column * cell_w, margin + row * cell_h
            for y in range(24):
                for x in range(24):
                    value = glyphs[char]['pixels'][y][x]
                    level = [30, 100, 175, 250][value]
                    for yy in range(scale):
                        for xx in range(scale):
                            dot(ox + x * scale + xx, oy + y * scale + yy, (level, level, level))
            # One shared reference rule at y=16 and the cell bottom at y=24.
            # These are pixel-grid guides, not a claimed typographic baseline.
            for x in range(24 * scale):
                if x % 8 < 4:
                    dot(ox + x, oy + 16 * scale, (55, 120, 160))
                dot(ox + x, oy + 24 * scale, (240, 90, 90))
    png(output / 'glyph_alignment.png', width, height, sheet)
    report = {name: {char: {key: value for key, value in glyph.items() if key != 'pixels'}
                     for char, glyph in glyphs.items()} for name, glyphs in fonts.items()}
    (output / 'glyph_metrics.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    for name, glyphs in fonts.items():
        print(name, {char: glyph['bbox'] for char, glyph in glyphs.items()})
    print('Inspection image:', output / 'glyph_alignment.png')


if __name__ == '__main__':
    main()
