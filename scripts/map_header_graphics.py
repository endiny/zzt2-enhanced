"""Native FONTALL labels for the disaster-map banner and TMN panel."""
import struct

import en_catalog as catalog
from prepare_opening_title_probe import raster


def labels():
    index, _, rows = catalog.load()
    result = {}
    for name in ('DISASTER_INFO', 'TMN_NEWS', 'NIRASAWA_DISTRICT', 'MINATO_DISTRICT',
                 'HANESHIRO_DISTRICT', 'CHUO_DISTRICT', 'HASUNO_DISTRICT',
                 'INAHO_DISTRICT', 'UMEKAWA_DISTRICT', 'FUSHIYAMA_DISTRICT', 'KAKINUMA_DISTRICT'):
        key = 'graphics/map_headers::' + name
        catalog.validate_graphic_binding(index['units'][key])
        row = rows[key]
        if 'fuzzy' in row.flags or not row.msgstr.strip():
            raise ValueError('Map header needs translation review')
        result[name] = row.msgstr
    return result


def prepare_header(old, number, text, font, table, layout):
    w, h = struct.unpack_from('<HH', old, 36)
    bits = 4 if old[35] == 4 else 8
    image_bytes = struct.unpack_from('<I', old, 24)[0]
    raw_palette = old[64+image_bytes:]
    colors = list(struct.iter_unpack('<4B', raw_palette))
    if bits == 8 and not old[34] & 128:
        colors = [colors[(i & ~24) | ((i & 8) << 1) | ((i & 16) >> 1)] for i in range(256)]
    grid = [[old[64+y*w+x] if bits == 8 else
             (old[64+(y*w+x)//2] >> (4*((y*w+x)%2))) & 15
             for x in range(w)] for y in range(h)]
    if number == 12521:
        # Erase only the original four characters; retain gradient and torn edge.
        for y in range(4, 132):
            for x in range(10, 46):
                grid[y][x] = grid[y][4]
    else:
        # Header strip is solid red; retain panel, shadow and border.
        for y in range(2, 18):
            for x in range(8, 145):
                grid[y][x] = grid[y][200]
    ink = raster(text, layout['size'], font, table)
    if layout.get('bold_pixels', 0):
        distance = layout['bold_pixels']
        ink = [[max(row[max(0, x-distance):min(x+1, len(row))], default=0)
                for x in range(len(row)+distance)] for row in ink]
    if number == 12521:
        # Rotate the whole English label clockwise, as on the existing Map tab.
        ink = [list(row) for row in zip(*ink[::-1])]
    x0, y0 = layout['x'], layout['y']
    if x0 < 0 or y0 < 0 or x0+len(ink[0]) > w or y0+len(ink) > h-4:
        raise ValueError('Map header exceeds native texture')
    for yy, row in enumerate(ink):
        for xx, coverage in enumerate(row):
            if coverage <= 0:
                continue
            x, y = x0+xx, y0+yy
            bg = colors[grid[y][x]]
            target_a = coverage*128+(1-coverage)*bg[3]
            target_rgb = [coverage*255+(1-coverage)*bg[k]*bg[3]/128 for k in range(3)]
            grid[y][x] = min(range(len(colors)), key=lambda i:
                sum((colors[i][k]*colors[i][3]/128-target_rgb[k])**2 for k in range(3))
                + 3*(colors[i][3]-target_a)**2)
    if bits == 8:
        pixels = bytes(i for row in grid for i in row)
    else:
        pixels = bytes(row[x] | row[x+1] << 4 for row in grid for x in range(0, w, 2))
    new = old[:64]+pixels+old[64+image_bytes:]
    assert len(new) == len(old) and new[:64] == old[:64]
    assert new[64+image_bytes:] == old[64+image_bytes:]
    return new
