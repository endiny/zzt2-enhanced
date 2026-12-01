"""Render every native256x32 transition card in all six chapters from EN PO."""
import struct

import en_catalog as catalog
from extract import archive_entries
from prepare_opening_title_probe import raster
from catalog_graphic_text import decode
from inspect_font import png


def scan_transition_members():
    """Exhaustive header inventory, independent of IDs, palette and translations."""
    result = set()
    base = catalog.ROOT/'extracted/jp/archives/ROOT'
    for path in base.glob('AREA*/*.DAT'):
        for member in archive_entries(path, path):
            if not member['path'].endswith('.TM2'):
                continue
            with path.open('rb') as stream:
                stream.seek(member['offset']); header = stream.read(64)
            if header[:4] == b'TIM2' and struct.unpack_from('<HH', header, 36) == (256, 32):
                result.add((path.relative_to(base).as_posix(), member['path']))
    return result


def prepare(preview_directory=None):
    root = catalog.ROOT
    spec = catalog.read(root/'translation/graphics/transition-titles.json')
    expected = {(s['archive'], line['member']) for s in spec['scenes'] for line in s['lines']}
    if scan_transition_members() != expected:
        raise ValueError('Transition recipe does not cover every native scene title')
    index, _, rows = catalog.load()
    locked = {r['path']: r for r in catalog.read(root/'manifests/jp.json')['archives']['ROOT']}
    font_folder = root/'extracted/jp/archives/ROOT/FONT'
    font, table = (font_folder/'FONTALL.DAT').read_bytes(), (font_folder/'FONTALL.TBL').read_bytes()
    for name, data in [('FONTALL.DAT', font), ('FONTALL.TBL', table)]:
        if catalog.sha(data) != locked['FONT/'+name]['sha256']:
            raise ValueError('Transition font source differs')
    candidates, reports, validated, inks = {}, [], set(), {}
    if preview_directory is not None:
        preview_directory.mkdir(parents=True, exist_ok=True)
    for scene in spec['scenes']:
        path = root/'extracted/jp/archives/ROOT'/scene['archive']
        original = path.read_bytes()
        if catalog.sha(original) != locked[scene['archive']]['sha256']:
            raise ValueError('Transition archive differs')
        members = {r['path']: r for r in archive_entries(path, path)}
        result = bytearray(original)
        for line in scene['lines']:
            key = line['unit']; unit = index['units'][key]; row = rows[key]
            if key not in validated:
                catalog.validate_graphic_binding(unit); validated.add(key)
            if not row.msgstr.strip() or 'fuzzy' in row.flags:
                raise ValueError('Transition translation needs review')
            member = members[line['member']]
            offset, size = member['offset'], member['size']
            old = original[offset:offset+size]
            info, _ = decode(old)
            if (info['width'], info['height'], info['image_offset'], info['palette_type']) != (256, 32, 64, 3):
                raise ValueError('Unexpected native transition texture')
            kind = info['image_type']
            if kind not in (4, 5):
                raise ValueError('Unexpected transition bit depth')
            # Retain the native CLUT, including its transparency and shadow.
            colors = list(struct.iter_unpack('<4B', old[info['palette_offset']:]))
            if kind == 5:
                colors = [colors[(i & ~24) | ((i & 8)<<1) | ((i & 16)>>1)] for i in range(256)]
            def nearest(r, g, b, a):
                return min(range(len(colors)), key=lambda i:
                    sum((colors[i][k]*colors[i][3]/128-v*a/128)**2
                        for k, v in enumerate((r, g, b)))+3*(colors[i][3]-a)**2)
            grid = [[nearest(0, 0, 0, 0)]*256 for _ in range(32)]
            if row.msgstr not in inks:
                advance = len(raster(row.msgstr, 24, font, table)[0])
                size = min(spec['size'], 248*24//advance)
                if size < spec.get('min_size', spec['size']):
                    raise ValueError('Transition text requires a new layout: '+key)
                inks[row.msgstr] = raster(row.msgstr, size, font, table)
            ink = inks[row.msgstr]; size = len(ink)
            width = len(ink[0]); x0 = 4 if line['align'] == 'left' else 252-width
            y0 = 4+(spec['size']-size)//2
            if x0 < 4 or x0+width+1 > 253 or y0+len(ink)+1 > 32:
                raise ValueError('Transition text exceeds native 256x32 sprite: '+key)
            for y, values in enumerate(ink):
                for x, a in enumerate(values):
                    if a > .15:
                        grid[y0+y+1][x0+x+1] = nearest(0, 0, 0, 85)
            for y, values in enumerate(ink):
                for x, a in enumerate(values):
                    if a > 0:
                        grid[y0+y][x0+x] = nearest(255, 255, 255, a*128)
            pixels = (bytes(i for line_pixels in grid for i in line_pixels) if kind == 5 else
                      bytes(line_pixels[x] | line_pixels[x+1]<<4 for line_pixels in grid for x in range(0, 256, 2)))
            begin, end = offset+64, offset+64+len(pixels)
            result[begin:end] = pixels
            reports.append(dict(file=scene['archive'], member=line['member'], unit=key,
                start=begin, end=end, text=row.msgstr, width=width, height=size,
                original_sha256=catalog.sha(original), replacement_sha256=catalog.sha(pixels)))
            if preview_directory is not None:
                changed = old[:64]+pixels+old[64+len(pixels):]
                _, rgb = decode(changed)
                png(preview_directory/(key.split('::')[1]+'.png'), 256, 32, rgb)
        candidates[scene['archive']] = bytes(result)
    return candidates, dict(payloads=reports, scene_archives=len(candidates),
        native_members=len(expected), catalog_units=len(validated),
        exhaustive_scene_header_scan=True, headers_FAT_palette_preserved=True, runtime_verified=False)
