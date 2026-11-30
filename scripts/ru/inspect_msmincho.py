"""Inspect the supplied MS Mincho TTF, its cmap and embedded monochrome glyphs."""
import hashlib
import json
import struct
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from inspect_font import png

ROOT = Path(__file__).resolve().parents[2]
LETTERS = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯабвгдеёжзийклмнопрстуфхцчшщъыьэюя'


def u16(data, off):
    return struct.unpack_from('>H', data, off)[0]


def u32(data, off):
    return struct.unpack_from('>I', data, off)[0]


class Font:
    def __init__(self, path):
        self.data = path.read_bytes()
        d = self.data
        assert d[:4] == b'\0\1\0\0'
        self.tables = {}
        for i in range(u16(d, 4)):
            tag, _, off, size = struct.unpack_from('>4sIII', d, 12 + i * 16)
            self.tables[tag] = (off, size)
        self.names = {}
        off = self.tables[b'name'][0]
        strings = off + u16(d, off + 4)
        for i in range(u16(d, off + 2)):
            platform, _, lang, nid, size, rel = struct.unpack_from('>6H', d, off + 6 + i * 12)
            if platform == 3 and lang == 0x409:
                self.names[nid] = d[strings + rel:strings + rel + size].decode('utf-16-be')
        off = self.tables[b'cmap'][0]
        for i in range(u16(d, off + 2)):
            platform, enc, rel = struct.unpack_from('>HHI', d, off + 4 + i * 8)
            if (platform, enc) == (3, 1):
                self.cmap = off + rel
        assert u16(d, self.cmap) == 4
        off = self.tables[b'EBLC'][0]
        self.strikes = {}
        for i in range(u32(d, off + 4)):
            pos = off + 8 + i * 48
            assert d[pos + 46] == 1
            self.strikes[d[pos + 45]] = pos

    def glyph(self, char):
        d, a, code = self.data, self.cmap, ord(char)
        count = u16(d, a + 6) // 2
        for i in range(count):
            end = u16(d, a + 14 + i * 2)
            start = u16(d, a + 16 + count * 2 + i * 2)
            if start <= code <= end:
                delta = struct.unpack_from('>h', d, a + 16 + count * 4 + i * 2)[0]
                rp = a + 16 + count * 6 + i * 2
                rel = u16(d, rp)
                if not rel:
                    return (code + delta) % 65536
                g = u16(d, rp + rel + 2 * (code - start))
                return (g + delta) % 65536 if g else 0
        return 0

    def bitmap(self, char, ppem):
        d, gid = self.data, self.glyph(char)
        strike = self.strikes[ppem]
        eblc = self.tables[b'EBLC'][0]
        arr = eblc + u32(d, strike)
        for i in range(u32(d, strike + 8)):
            start, end, rel = struct.unpack_from('>HHI', d, arr + i * 8)
            if not start <= gid <= end:
                continue
            sub = arr + rel
            fmt, imagefmt, imageoff = struct.unpack_from('>HHI', d, sub)
            metrics = None
            if fmt in (2, 5):
                image_size = u32(d, sub + 8)
                metrics = struct.unpack_from('>BBbbB', d, sub + 12)
                if fmt == 5:
                    count = u32(d, sub + 20)
                    ids = [u16(d, sub + 24 + j * 2) for j in range(count)]
                    if gid not in ids:
                        return None
                    number = ids.index(gid)
                else:
                    number = gid - start
                first, last = number * image_size, (number + 1) * image_size
            elif fmt not in (1, 3):
                raise ValueError(('unsupported index format', fmt))
            else:
                step = 4 if fmt == 1 else 2
                read = u32 if fmt == 1 else u16
                first = read(d, sub + 8 + (gid - start) * step)
                last = read(d, sub + 8 + (gid - start + 1) * step)
            if first == last:
                return None
            at = self.tables[b'EBDT'][0] + imageoff + first
            assert imagefmt in (1, 2, 5), imagefmt
            if imagefmt == 5:
                assert metrics is not None
                height, width, bx, by, advance = metrics
                bits = d[at:at + last - first]
            else:
                height, width, bx, by, advance = struct.unpack_from('>BBbbB', d, at)
                bits = d[at + 5:at + last - first]
            pixels = []
            for y in range(height):
                row = []
                for x in range(width):
                    bit = y * ((width + 7) // 8) * 8 + x if imagefmt == 1 else y * width + x
                    row.append((bits[bit // 8] >> (7 - bit % 8)) & 1)
                pixels.append(row)
            return pixels
        return None


def crop(pixels, binary=True):
    if not pixels:
        return None
    points = [(x, y) for y, row in enumerate(pixels) for x, v in enumerate(row) if v]
    if not points:
        return None
    x0, y0 = min(x for x, y in points), min(y for x, y in points)
    x1, y1 = max(x for x, y in points), max(y for x, y in points)
    return [[int(bool(v)) if binary else v for v in row[x0:x1 + 1]] for row in pixels[y0:y1 + 1]]


def game_bitmap(name, char):
    folder = ROOT / 'extracted/jp/archives/ROOT/FONT'
    table = (folder / f'{name}.TBL').read_bytes()
    data = (folder / f'{name}.DAT').read_bytes()
    if ord(char) < 128:
        slot = ord(char)
    else:
        b = char.encode('euc_jp')
        slot = 256 + (b[0] - 161) * 94 + b[1] - 161
    gid = struct.unpack_from('<H', table, slot * 2)[0]
    assert gid != 0xFFFF
    g = data[32 + gid * 144:32 + (gid + 1) * 144]
    return [[(g[y * 6 + x // 4] >> (2 * (x % 4))) & 3 for x in range(24)] for y in range(24)]


def sheet(path, rows):
    cell, scale = 112, 4
    width, height = max(map(len, rows)) * cell, len(rows) * cell
    pixels = bytearray([24, 28, 34] * width * height)
    for rownum, row in enumerate(rows):
        for colnum, bitmap in enumerate(row):
            bitmap = crop(bitmap, binary=False)
            if not bitmap:
                continue
            maximum = max(max(values) for values in bitmap)
            for y, values in enumerate(bitmap):
                for x, v in enumerate(values):
                    for dy in range(scale):
                        for dx in range(scale):
                            xx = colnum * cell + 8 + x * scale + dx
                            yy = rownum * cell + 8 + y * scale + dy
                            at = (yy * width + xx) * 3
                            pixels[at:at + 3] = bytes([24 + round(v * 226 / maximum)] * 3)
    png(path, width, height, pixels)


def main():
    path = ROOT / 'assets/ru/fonts/MSMINCHO.TTF'
    font = Font(path)
    chars = 'AaengypqjhiαβγＡａあア'
    report = {'sha256': hashlib.sha256(font.data).hexdigest(), 'names': font.names,
              'russian_glyph_ids': {c: font.glyph(c) for c in LETTERS},
              'embedded_sizes': sorted(font.strikes),
              'comparison': {}, 'comparison_method': 'crop to ink; game pixel > 0 becomes 1; compare binary matrices, ignoring positioning and advance'}
    for name in ('FONTALL', 'FONT_IMENU'):
        result = {}
        for c in chars:
            target = crop(game_bitmap(name, c))
            matches = [size for size in font.strikes if crop(font.bitmap(c, size)) == target]
            result[c] = {'exact_binary_shape_sizes': matches, 'game_ink_size': [len(target[0]), len(target)]}
        report['comparison'][name] = result
        print(name, {c: v['exact_binary_shape_sizes'] for c, v in result.items()})
    out = ROOT / 'analysis/ru/font'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'msmincho_check.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    sample = 'Aaengypqjαβγ'
    sheet(out / 'msmincho_comparison.png', [[game_bitmap('FONTALL', c) for c in sample], [font.bitmap(c, 22) for c in sample]])
    sample = 'АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ'
    sheet(out / 'msmincho_cyrillic.png', [[font.bitmap(c, 22) for c in sample], [font.bitmap(c.lower(), 22) for c in sample]])
    print('Family:', font.names.get(1), 'version:', font.names.get(5))
    print('Russian coverage:', sum(bool(font.glyph(c)) for c in LETTERS), '/66')


if __name__ == '__main__':
    main()
