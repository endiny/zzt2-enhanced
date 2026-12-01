"""Prepare narrowly scoped US image/palette replacements for JP inventory UI."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from extract import archive_entries
from inspect_font import png

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def original(edition, name, group='IMENU'):
    require(group in ('IMENU', 'WARM', 'MCMENU'), 'Unapproved menu archive group')
    path = ROOT / f'extracted/{edition}/archives/ROOT' / group / name
    data = path.read_bytes()
    expected = next(r for r in read(f'manifests/{edition}.json')['archives']['ROOT']
                    if r['path'] == group + '/' + name)
    require(digest(data) == expected['sha256'], f'Unexpected original: {edition}/{name}')
    return path, data, {r['path']: r for r in archive_entries(path, path)}


def texture(data, expected):
    require(data[:8] == b'TIM2\x04\x00\x01\x00', 'Unsupported TIM2 header')
    total, palette_bytes, image_bytes = struct.unpack_from('<III', data, 16)
    header_bytes, colors = struct.unpack_from('<HH', data, 28)
    width, height = struct.unpack_from('<HH', data, 36)
    kind = data[35]
    require((width, height, kind) == (expected['width'], expected['height'], expected['image_type']), 'Texture profile differs')
    palette_type = expected.get('palette_type', 3)
    require(header_bytes == 48 and data[33] == 1 and data[34] == palette_type and palette_type in (1, 3), 'Unsupported image/palette profile')
    require(colors == (16 if kind == 4 else 256), 'Palette count differs')
    require(image_bytes == (width * height // 2 if kind == 4 else width * height), 'Unexpected image stride')
    require(palette_bytes == colors * (2 if palette_type == 1 else 4) and 16 + total == len(data), 'Texture extent differs')
    start = 16 + header_bytes
    require(start + image_bytes + palette_bytes <= len(data), 'Payload outside member')
    return dict(width=width, height=height, image_type=kind, start=start,
                image_bytes=image_bytes, palette_bytes=palette_bytes,
                end=start + image_bytes + palette_bytes, colors=colors, palette_type=palette_type)


def rgba32_to_rgba16(palette):
    """Nearest RGB5/A1 representation in the original JP CLUT format."""
    require(len(palette) % 4 == 0, 'Truncated RGBA32 palette')
    result = bytearray()
    for i in range(0, len(palette), 4):
        r, g, b, a = palette[i:i + 4]
        channels = [(c * 31 + 127) // 255 for c in (r, g, b)]
        value = channels[0] | (channels[1] << 5) | (channels[2] << 10) | ((a >= 64) << 15)
        result.extend(struct.pack('<H', value))
    return bytes(result)


def preview(data, info, path):
    start = info['start']
    palette = data[start + info['image_bytes']:info['end']]
    pixels = bytearray()
    for pos in range(info['width'] * info['height']):
        if info['image_type'] == 4:
            index = (data[start + pos // 2] >> (4 * (pos % 2))) & 15
        else:
            index = data[start + pos]
            # Original indexed TIM2 CLUT, CSM1: exchange index bits 3 and 4.
            index = (index & ~24) | ((index & 8) << 1) | ((index & 16) >> 1)
        if info['palette_type'] == 1:
            value = struct.unpack_from('<H', palette, index * 2)[0]
            r, g, b = (((value >> shift) & 31) * 255 // 31 for shift in (0, 5, 10))
            a = 128 if value & 0x8000 else 0
        else:
            r, g, b, a = palette[index * 4:index * 4 + 4]
        a = min(a * 2, 255)
        pixels.extend(c * a // 255 + 35 * (255 - a) // 255 for c in (r, g, b))
    png(path, info['width'], info['height'], pixels)


def prepare_archives(output=None, preview_directory=None, *, spec_path='translation/ui/inventory_buttons.json'):
    """Return guarded candidate bytes/report; no writes unless paths are passed."""
    spec = read(spec_path)
    group = spec.get('archive_group', 'IMENU')
    if preview_directory is not None:
        preview_directory.mkdir(parents=True, exist_ok=True)
    candidates = {}
    report = dict(scope=spec['scope'], archives=[], iso_written=False,
                  active_builder_changed=False, runtime_verified=False)
    for name in spec['archives']:
        _, jp, left = original('jp', name, group)
        _, us, right = original('undub', name, group)
        result = bytearray(jp)
        spans, rows = [], []
        for selected in spec['textures']:
            member = selected['member']
            a, b = left[member], right[member]
            old = jp[a['offset']:a['offset'] + a['size']]
            donor = us[b['offset']:b['offset'] + b['size']]
            info = texture(old, selected)
            converted = selected.get('donor_palette_conversion') == 'rgba32_to_rgba16'
            donor_profile = dict(selected, palette_type=3) if converted else selected
            donor_info = texture(donor, donor_profile)
            if converted:
                require(info['palette_type'] == 1 and a['size'] + 32 == b['size'] and info['colors'] == 16, 'Unexpected conversion profile')
                for field in ('width', 'height', 'image_type', 'start', 'image_bytes', 'colors'):
                    require(info[field] == donor_info[field], 'Converted texture geometry differs')
                palette_start = donor_info['start'] + donor_info['image_bytes']
                replacement = donor[donor_info['start']:palette_start] + rgba32_to_rgba16(donor[palette_start:donor_info['end']])
            else:
                require(a['size'] == b['size'] and info == donor_info, f'Payload profile differs: {member}')
                replacement = donor[info['start']:info['end']]
            differences = [i for i in range(info['start']) if old[i] != donor[i]]
            allowed = [16, 20, 34, 42, 46] if converted else [41, 42]
            require(set(differences) <= set(allowed), f'Unreviewed TIM2 header differences: {member}/{differences}')
            if not converted and differences:
                before_tex0 = struct.unpack_from('<Q', old, 40)[0]
                donor_tex0 = struct.unpack_from('<Q', donor, 40)[0]
                require((before_tex0 ^ donor_tex0) & ~(63 << 14) == 0, 'Unexpected TEX0 difference')
                donor_strides = (6,) if group == 'WARM' else (2, 4)
                require((before_tex0 >> 14) & 63 == 0 and (donor_tex0 >> 14) & 63 in donor_strides, 'Unexpected TEX0 stride')
            begin, end = a['offset'] + info['start'], a['offset'] + info['end']
            require(len(replacement) == end - begin, 'Replacement changes member size')
            result[begin:end] = replacement
            spans.append((begin, end))
            rows.append(dict(member=member, role=selected['role'], **info,
                             offset=a['offset'], bytes=end - begin,
                             original_payload_sha256=digest(old[info['start']:info['end']]),
                             donor_payload_sha256=digest(donor[donor_info['start']:donor_info['end']]),
                             replacement_payload_sha256=digest(replacement),
                             palette_conversion='rgba32_to_rgba16' if converted else None,
                             preserved_header_differences=differences))
            if preview_directory is not None and name == spec['archives'][0]:
                number = Path(member).stem
                preview(old, info, preview_directory / f'jp_{number}.png')
                preview(donor, donor_info, preview_directory / f'undub_{number}.png')
                preview(old[:info['start']] + replacement + old[info['end']:], info, preview_directory / f'candidate_{number}.png')
        previous = 0
        for begin, end in sorted(spans):
            require(jp[previous:begin] == result[previous:begin], 'Changed bytes outside approved payload')
            previous = end
        require(jp[previous:] == result[previous:] and len(result) == len(jp), 'Changed archive tail/size')
        for row in rows:
            begin = row['offset'] + row['start']
            end = row['offset'] + row['end']
            require(digest(result[begin:end]) == row['replacement_payload_sha256'], 'Replacement payload mismatch')
        target = output / name if output is not None else None
        if target is not None:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result)
            require(target.read_bytes() == result, 'Written archive differs')
            require(archive_entries(target, target) == list(left.values()), 'Archive directory changed')
        report['archives'].append(dict(file=group + '/' + name, original_sha256=digest(jp),
            candidate_sha256=digest(result), original_bytes=len(jp), candidate_bytes=len(result),
            approved_payloads=rows, outside_payloads_unchanged=True,
            candidate_written=target is not None, candidate_path=str(target) if target is not None else None))
        candidates[group + '/' + name] = bytes(result)
    return candidates, report


def main(prepare):
    spec = read('translation/ui/inventory_buttons.json')
    out = ROOT / 'analysis/menu_textures'
    _, report = prepare_archives(ROOT / 'build/menu_buttons/IMENU' if prepare else None, out)
    (out / 'inventory_buttons_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(archives=len(report['archives']), textures_per_archive=len(spec['textures']),
                         candidate_written=prepare, outside_payloads_unchanged=True,
                         iso_written=False, runtime_verified=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true', help='Write candidate archives to build/menu_buttons; no ISO or builder changes')
    main(parser.parse_args().prepare)
