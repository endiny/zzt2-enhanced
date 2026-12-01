"""Render the title-card atlas from authoritative PO into two locked JP copies."""
import struct
from pathlib import Path

import en_catalog as catalog
from extract import archive_entries
from prepare_opening_title_probe import raster, write_rgba

ROOT = catalog.ROOT


def prepare_title_card(asset_directory=None, _spec=None):
    spec = _spec or catalog.read(ROOT / 'translation/graphics/title-card.json')
    if 'variants' in spec:
        files, reports, placements = {}, [], []
        for variant in spec['variants']:
            current = {k: v for k, v in spec.items() if k != 'variants'}
            current.update(variant)
            current['lines'] = [dict(line, unit=variant['profile_unit'])
                                if line['unit'].endswith('PROFILE') else line
                                for line in spec['lines']]
            folder = Path(asset_directory)/Path(variant['member']).stem if asset_directory else None
            part, report = prepare_title_card(folder, current)
            if files.keys() & part.keys():
                raise ValueError('Duplicate title-card archive')
            files.update(part); reports.extend(report['archives'])
            placements.extend(dict(row, member=variant['member']) for row in report['placements'])
        return files, dict(archives=reports, placements=placements,
                           outside_payloads_unchanged=True, runtime_verified=False)
    index, _, rows = catalog.load()
    manifest = catalog.read(ROOT / 'manifests/jp.json')
    locked = {row['path']: row for row in manifest['archives']['ROOT']}
    folder = ROOT / 'extracted/jp/archives/ROOT/FONT'
    font, table = (folder/'FONTALL.DAT').read_bytes(), (folder/'FONTALL.TBL').read_bytes()
    for name, data in (('FONTALL.DAT', font), ('FONTALL.TBL', table)):
        if catalog.sha(data) != locked['FONT/'+name]['sha256']:
            raise ValueError('Title-card font source differs')
    w, h = spec['width'], spec['height']
    grid = [[0]*w for _ in range(h)]
    placements = []
    for line in spec['lines']:
        unit, row = index['units'][line['unit']], rows[line['unit']]
        catalog.validate_graphic_binding(unit)
        text = row.msgstr
        if 'fuzzy' in row.flags or not text.strip():
            raise ValueError('Title-card translation needs review')
        image = raster(text, line['size'], font, table)
        tw = len(image[0]); y0 = line['y']
        x0 = (w-tw)//2 if line['align'] == 'center' else line['right']-tw
        if x0 < 0 or x0+tw+1 > w or y0 < 0 or y0+len(image)+1 > h:
            raise ValueError('Title-card text exceeds native atlas')
        if line['unit'].endswith(('TITLE', 'SUBTITLE')) and y0+len(image)+1 > 104:
            raise ValueError('Title-card header exceeds the104-row crop')
        for y, values in enumerate(image):
            for x, alpha in enumerate(values):
                if alpha > .15:
                    grid[y0+y+1][x0+x+1] = 1
        for y, values in enumerate(image):
            for x, alpha in enumerate(values):
                if alpha > 0:
                    grid[y0+y][x0+x] = 1+max(1, min(14, round(alpha*14)))
        placements.append(dict(unit=line['unit'], text=text, x=x0, y=y0, width=tw,
                               height=line['size'], target_sha256=catalog.sha(text.encode('utf-8'))))
    palette = [(0, 0, 0, 0), (0, 0, 0, 85)]+[(255, 255, 255, round(i*128/14)) for i in range(1, 15)]
    pixels = bytes(grid[y][x] | grid[y][x+1] << 4 for y in range(h) for x in range(0, w, 2))
    payload = pixels+b''.join(bytes(color) for color in palette)
    candidates, reports = {}, []
    for archive in spec['archives']:
        path = ROOT/'extracted/jp/archives/ROOT'/archive
        original = path.read_bytes()
        if catalog.sha(original) != locked[archive]['sha256']:
            raise ValueError('Title-card source archive differs')
        members = archive_entries(path, path)
        member = next(row for row in members if row['path'] == spec['member'])
        offset, size = member['offset'], member['size']
        old = original[offset:offset+size]
        kind = old[35]
        image_bytes = w*h//2 if kind == 4 else w*h
        palette_bytes = 64 if kind == 4 else 1024
        if (old[:8] != b'TIM2\x04\x00\x01\x00' or old[34] != 3 or kind not in (4, 5)
            or struct.unpack_from('<HH', old, 36) != (w, h)
            or struct.unpack_from('<H', old, 28)[0] != 48
            or struct.unpack_from('<II', old, 20) != (palette_bytes, image_bytes)
            or size != 64+image_bytes+palette_bytes):
            raise ValueError('Title-card native TIM2 profile differs')
        if kind == 5:
            pixels = bytes(value for row in grid for value in row)
            # PSMT8 CLUT uses the native CSM1 permutation.
            colors = palette+[(0,0,0,0)]*240
            permuted = [colors[(i & ~24) | ((i & 8)<<1) | ((i & 16)>>1)] for i in range(256)]
            payload = pixels+b''.join(bytes(color) for color in permuted)
        else:
            payload = bytes(grid[y][x] | grid[y][x+1] << 4 for y in range(h) for x in range(0,w,2))+b''.join(bytes(color) for color in palette)
        begin, end = offset+64, offset+size
        changed = original[:begin]+payload+original[end:]
        if len(changed) != len(original) or changed[:begin] != original[:begin] or changed[end:] != original[end:]:
            raise ValueError('Title-card changed bytes outside payload')
        candidates[archive] = changed
        reports.append(dict(file=archive, original_sha256=catalog.sha(original),
                            candidate_sha256=catalog.sha(changed), member=member['path'],
                            offset=offset, start=64, end=size, bytes=len(payload),
                            replacement_payload_sha256=catalog.sha(payload),
                            native_header_and_FAT_preserved=True))
    if asset_directory is not None:
        asset_directory = Path(asset_directory); asset_directory.mkdir(parents=True, exist_ok=True)
        rgba = bytes(channel for row in grid for value in row for channel in
                     (*palette[value][:3], min(255, palette[value][3]*2)))
        write_rgba(asset_directory/'title_card.png', w, h, rgba)
    return candidates, dict(archives=reports, placements=placements,
                           transparent_background=True, outside_payloads_unchanged=True,
                           font_sha256=catalog.sha(font), runtime_verified=False)


if __name__ == '__main__':
    files, report = prepare_title_card(ROOT/'assets/graphics/title_card')
    catalog.dump(ROOT/'translation/reviews/title_card_candidate.json', report)
    print(dict(archives=len(files), text_lines=len(report['placements']), headers_FAT_sizes_preserved=True))
