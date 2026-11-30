"""Build a JP test ISO using checked text replacements and news layout patches."""
import hashlib
import argparse
import json
import re
import struct
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

from extract import digest_file, destination
from repack_strings import repack_pool
from text_layout import color_visible_length
from find_text import messages
from news_layout_patch import apply_news_layout_patch
from choice_color_patch import apply_choice_color_patch
from imenu_spacing_patch import apply_imenu_spacing_patch
from imenu_text_layout import advances as imenu_advances
from news_text_layout import NEWS, layout_news

ROOT = Path(__file__).resolve().parents[1]


def elf_address(data, offset, size=1):
    """Require one complete file-backed PT_LOAD mapping; never map BSS/header bytes."""
    if data[:7] != b'\x7fELF\x01\x01\x01':
        raise ValueError('Expected ELF32 little endian')
    phoff = struct.unpack_from('<I', data, 28)[0]
    stride, count = struct.unpack_from('<HH', data, 42)
    if stride < 32 or phoff + stride * count > len(data):
        raise ValueError('Invalid ELF program-header table')
    mappings = []
    for index in range(count):
        kind, start, va, _, filesz, memsz, _, _ = struct.unpack_from('<8I', data, phoff + index * stride)
        if kind == 1 and filesz and start <= offset and offset + size <= start + filesz:
            if filesz > memsz or start + filesz > len(data):
                raise ValueError('Invalid ELF PT_LOAD extent')
            mappings.append(va + offset - start)
    if len(mappings) != 1:
        raise ValueError('String/reference lacks unique file-backed PT_LOAD mapping')
    return mappings[0]


def aggregate_aliases(entries):
    """Keep MES coverage entries, but perform exactly one write per identical string."""
    groups = {}
    for entry in entries:
        offset = entry['offset']
        if offset not in groups:
            groups[offset] = dict(entry, pointer_offsets=list(entry['pointer_offsets']), alias_ids=[entry['id']])
            continue
        prior = groups[offset]
        for field in ('expected_jp', 'target_en'):
            if prior[field] != entry[field]:
                raise ValueError(f'Conflicting shared-text aliases at {offset:#x}: {field}')
        prior['pointer_offsets'] = sorted(set(prior['pointer_offsets'] + entry['pointer_offsets']))
        prior['alias_ids'].append(entry['id'])
        prior['strict_original_capacity'] = prior.get('strict_original_capacity', False) or entry.get('strict_original_capacity', False)
        for field in ('max_line_length', 'max_lines'):
            if field in entry:
                prior[field] = min(prior.get(field, entry[field]), entry[field])
    return list(groups.values())


def elf_interior_aliases(data, entries):
    """Conservative whole-file raw, HI/LO and GP address index.

    Cross-products deliberately ignore register liveness: false positives skip
    preview strings, rather than overlooking a distant retained HI register.
    Starts stay at the same VA; only interior/NUL references forbid editing.
    """
    targets = {}
    for entry in entries:
        offset = entry['offset']
        size = len(entry['expected_jp'].encode('cp932')) + 1
        address = elf_address(data, offset, size)
        for interior in range(address + 1, address + size):
            targets.setdefault(interior, set()).add(offset)
    if not targets:
        return set()
    highs, signed_lows, ori_lows = defaultdict(set), defaultdict(set), defaultdict(set)
    blocked = set()
    for (ins,) in struct.iter_unpack('<I', data[:len(data) // 4 * 4]):
        blocked.update(targets.get(ins, ()))
        op, rs, rt, low = ins >> 26, ins >> 21 & 31, ins >> 16 & 31, ins & 65535
        if op == 15 and rt:
            highs[rt].add(low << 16)
        elif op == 13:
            ori_lows[rs].add(low)
        elif op in (9, 25, 32, 33, 35, 36, 37, 39, 55):
            signed_lows[rs].add(low)
    gps = set()
    shoff = struct.unpack_from('<I', data, 32)[0]
    step, count = struct.unpack_from('<HH', data, 46)
    if count:
        if step < 40 or shoff + step * count > len(data):
            raise ValueError('Invalid ELF section table')
        for index in range(count):
            sh = shoff + step * index
            if struct.unpack_from('<I', data, sh + 4)[0] == 0x70000006:
                roff, rsize = struct.unpack_from('<II', data, sh + 16)
                if rsize < 24 or roff + 24 > len(data):
                    raise ValueError('Invalid ELF reginfo')
                gp = struct.unpack_from('<I', data, roff + 20)[0]
                if gp:
                    gps.add(gp)
    for address, offsets in targets.items():
        low = address & 65535
        signed = low if low < 32768 else low - 65536
        signed_high = (address - signed) & 0xffffffff
        ori_high = address & 0xffff0000
        if any((signed_high in values and low in signed_lows[reg]) or
               (ori_high in values and low in ori_lows[reg]) for reg, values in highs.items()):
            blocked.update(offsets)
        for gp in gps:
            delta = (address - gp) & 0xffffffff
            if (delta <= 32767 or delta >= 0xffff8000) and (delta & 65535) in signed_lows[28]:
                blocked.update(offsets)
    return blocked


def modify_in_place(source, entries, expected_sha):
    original = source.read_bytes()
    if hashlib.sha256(original).hexdigest() != expected_sha:
        raise ValueError(f'Unexpected source overlay: {source}')
    elf = original[:4] == b'\x7fELF'
    if not elf and original[:4] != b'MWo3':
        raise ValueError('Expected MWo3 overlay or ELF32 executable')
    base = None if elf else struct.unpack_from('<I', original, 8)[0]
    if elf and elf_interior_aliases(original, entries):
        raise ValueError('ELF interior string address reference candidate')
    pointer_targets = set()
    for offset in range(0x80, len(original) - 3, 4) if not elf else ():
        value = struct.unpack_from('<I', original, offset)[0]
        if base <= value < base + len(original):
            pointer_targets.add(value - base)
    modified, edits, occupied = bytearray(original), [], set()
    for entry in aggregate_aliases(entries):
        offset = entry['offset']
        old = entry['expected_jp'].encode('cp932')
        new = entry['target_en'].encode('ascii')
        if b'\0' in new or any(c < 32 and c != 10 for c in new):
            raise ValueError('Unsupported target control byte')
        if re.findall(r'\[[^\]]+\]|<(?:mc|mn)>', entry['expected_jp']) != re.findall(r'\[[^\]]+\]|<(?:mc|mn)>', entry['target_en']):
            raise ValueError('Text commands/placeholders changed')
        if original[offset:offset + len(old) + 1] != old + b'\0':
            raise ValueError(f'Source text mismatch: {entry["id"]}')
        address = elf_address(original, offset, len(old) + 1) if elf else base + offset
        if elf:
            # This executable merges code and data into one RWE segment. Only
            # explicitly sourced late data strings/references are supported.
            if offset < 0x350000 or not entry.get('strict_original_capacity'):
                raise ValueError('ELF in-place requires a strict original data-string slot')
            if entry.get('elf_va') != address or not entry['pointer_offsets']:
                raise ValueError('Missing explicit ELF text VA/reference evidence')
        for ref in entry['pointer_offsets']:
            if elf:
                elf_address(original, ref, 4)
                if ref < 0x2c0000:
                    raise ValueError('ELF reference outside supported data tables')
            if struct.unpack_from('<I', original, ref)[0] != address:
                raise ValueError(f'Source pointer mismatch: {entry["id"]}')
        end = offset + len(old) + 1
        if entry.get('strict_original_capacity') and any(offset < target < end for target in pointer_targets):
            raise ValueError('Interior string reference requires separate alias analysis')
        while not entry.get('strict_original_capacity') and end < len(original) and original[end] == 0:
            end += 1
        # Never consume a location referenced by an existing aligned pointer.
        end = min([end, *[target for target in pointer_targets if offset < target < end]])
        capacity = end - offset
        if len(new) + 1 > capacity:
            raise ValueError(f'{entry["id"]}: needs {len(new)+1}, slot has {capacity} bytes')
        if max(map(color_visible_length, entry['target_en'].split('\n'))) > entry.get('max_line_length', 39):
            raise ValueError(f'Probe line exceeds editorial limit: {entry["id"]}')
        if len(entry['target_en'].split('\n')) > entry.get('max_lines', float('inf')):
            raise ValueError(f'Probe exceeds line-count profile: {entry["id"]}')
        region = set(range(offset, end))
        if occupied & region:
            raise ValueError('Overlapping text slots')
        occupied |= region
        modified[offset:end] = new + b'\0' * (capacity - len(new))
        edits.append(dict(id=entry['id'], alias_ids=entry['alias_ids'], kind=entry['kind'], offset=offset,
                          capacity=capacity, old_bytes=len(old), new_bytes=len(new),
                          old_text=entry['expected_jp'], new_text=entry['target_en']))
    assert len(original) == len(modified)
    assert all(a == b or index in occupied for index, (a, b) in enumerate(zip(original, modified)))
    for entry in entries:
        for ref in entry['pointer_offsets']:
            assert modified[ref:ref+4] == original[ref:ref+4]
    return original, bytes(modified), edits


def modify_overlay(source, entries, expected_sha, pools=None):
    pools = pools or []
    for entry in entries:
        if entry.get('strict_original_capacity') and len(entry['target_en'].encode('ascii')) > len(entry['expected_jp'].encode('cp932')):
            raise ValueError('Strict preview entry exceeds original JP string capacity')
    regular = [entry for entry in entries if not any(pool['start'] <= entry['offset'] < pool['end'] for pool in pools)]
    original, modified, edits = modify_in_place(source, regular, expected_sha)
    for pool in pools:
        selected = [entry for entry in entries if pool['start'] <= entry['offset'] < pool['end']]
        modified, ranges, report = repack_pool(modified, pool, selected)
        ranges[0]['pool_report'] = report
        edits.extend(ranges)
    return original, modified, edits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', default='translation/dialogue/intro_probe.json')
    parser.add_argument('--preflight', action='store_true', help='Validate and pack in memory; do not write an ISO or build files')
    args = parser.parse_args()
    spec = json.loads((ROOT / args.spec).read_text(encoding='utf-8'))
    if spec.get('choice_color_patch') not in (None, 'option_rows_v1'):
        raise ValueError('Unknown choice color patch')
    if spec.get('imenu_spacing_patch') not in (None, 'native24_v1'):
        raise ValueError('Unknown IMENU spacing patch')
    if spec.get('news_layout_patch') not in (None, 'dynamic_news_v2'):
        raise ValueError('Unknown news layout patch')
    news_layouts = []
    if spec.get('news_layout_patch') == 'dynamic_news_v2':
        for entry in spec.get('executable_entries', []):
            if entry['file'] != 'SLPS_256.06' or entry['offset'] not in (0x36e5e0, 0x36e600):
                continue
            profile = replace(NEWS, rows=1) if entry['offset'] == 0x36e5e0 else NEWS
            entry['target_en'], layout = layout_news(entry['target_en'], profile)
            if entry['offset'] == 0x36e5e0 and '\n' in entry['target_en']:
                raise ValueError('News header must fit its single visible row')
            entry['max_line_length'] = profile.usable_width // (profile.step // 2)
            entry.pop('max_lines', None)  # Count is governed by verified pagination.
            news_layouts.append(dict(id=entry['id'], **layout))
    manifest = json.loads((ROOT / 'manifests/jp.json').read_text(encoding='utf-8'))
    output = ROOT / 'build'
    iso_out = output / 'ZZT2_JP_English_Intro_Probe.iso'
    output.mkdir(parents=True, exist_ok=True)
    grouped = defaultdict(list)
    for entry in spec['entries']:
        if spec.get('imenu_spacing_patch') == 'native24_v1' and entry['file'] == 'IMENU.BIN':
            if any(sum(imenu_advances(line)) > 384 for line in entry['target_en'].split('\n')):
                raise ValueError(f'IMENU measured line exceeds authoring budget: {entry["id"]}')
        grouped[entry['file']].append(entry)
    root_entries = {entry['path']: entry for entry in manifest['archives']['ROOT']}
    disc_root = next(entry for entry in manifest['disc'] if entry['path'] == 'ROOT.DAT')
    overlays, report, patches = {}, [], []
    for file, entries in grouped.items():
        relative = f'OVERLAY/DISC/{file}'
        member = root_entries[relative]
        source = ROOT / 'extracted/jp/archives/ROOT' / relative
        source_messages, _ = messages(source)
        selected_offsets = {entry['offset'] for entry in entries}
        selected_ids = {entry['id'] for entry in entries}
        aliases = [row['id'] for row in source_messages
                   if row['text_offset'] in selected_offsets and row['id'] not in selected_ids]
        if aliases:
            raise ValueError(f'Explicit translation entries required for shared-text aliases: {aliases}')
        pools = [pool for pool in spec.get('string_pools', []) if pool['file'] == file]
        old, new, edits = modify_overlay(source, entries, member['sha256'], pools)
        overlays[file] = new
        for edit in edits:
            start = disc_root['offset'] + member['offset'] + edit['offset']
            size = edit['capacity']
            patches.append((start, old[edit['offset']:edit['offset']+size],
                            new[edit['offset']:edit['offset']+size]))
        report.append(dict(file=file, source_sha256=member['sha256'],
                           patched_sha256=hashlib.sha256(new).hexdigest(), edits=edits))
    executable_reports, executables = [], {}
    executable_groups = defaultdict(list)
    for entry in spec.get('executable_entries', []):
        executable_groups[entry['file']].append(entry)
    if spec.get('choice_color_patch') and 'SLPS_256.06' not in executable_groups:
        raise ValueError('Choice color patch requires the checked JP executable group')
    if spec.get('imenu_spacing_patch') and 'SLPS_256.06' not in executable_groups:
        raise ValueError('IMENU spacing patch requires the checked JP executable group')
    disc_entries = {entry['path']: entry for entry in manifest['disc']}
    for file, entries in executable_groups.items():
        member = disc_entries[file]
        original = (ROOT / 'extracted/jp/disc' / file).read_bytes()
        if hashlib.sha256(original).hexdigest() != member['sha256']:
            raise ValueError('Unexpected executable source')
        pools = [p for p in spec.get('executable_pools', []) if p['file'] == file]
        regular = [e for e in entries if not any(p['start'] <= e['offset'] < p['end'] for p in pools)]
        _, modified, ranges = modify_in_place(ROOT / 'extracted/jp/disc' / file, regular, member['sha256'])
        for pool in pools:
            selected = [e for e in entries if pool['start'] <= e['offset'] < pool['end']]
            modified, changes, pool_report = repack_pool(modified, pool, selected)
            changes[0]['pool_report'] = pool_report
            ranges.extend(changes)
        if spec.get('news_layout_patch') == 'dynamic_news_v2' and file == 'SLPS_256.06':
            modified, changes = apply_news_layout_patch(modified)
            ranges.extend(changes)
        if spec.get('choice_color_patch') == 'option_rows_v1' and file == 'SLPS_256.06':
            modified, changes = apply_choice_color_patch(modified)
            ranges.extend(changes)
        if spec.get('imenu_spacing_patch') == 'native24_v1' and file == 'SLPS_256.06':
            modified, changes = apply_imenu_spacing_patch(modified)
            ranges.extend(changes)
        for change in ranges:
            offset, size = change['offset'], change['capacity']
            patches.append((member['offset'] + offset, original[offset:offset+size], modified[offset:offset+size]))
        executables[file] = modified
        executable_reports.append(dict(file=file, source_sha256=member['sha256'],
                                       patched_sha256=hashlib.sha256(modified).hexdigest(), edits=ranges))
    patches.sort()
    if any(a[0] + len(a[1]) > b[0] for a, b in zip(patches, patches[1:])):
        raise ValueError('Overlapping physical patch ranges')
    if args.preflight:
        print(json.dumps(dict(spec=args.spec, entries=len(spec['entries']) + len(spec.get('executable_entries', [])),
                              physical_ranges=len(patches), overlays=len(overlays), executables=len(executables),
                              news_layout_patch=spec.get('news_layout_patch'),
                              choice_color_patch=spec.get('choice_color_patch'),
                              imenu_spacing_patch=spec.get('imenu_spacing_patch'), iso_written=False)))
        return
    source_iso = Path(manifest['source'])
    if source_iso.stat().st_size != manifest['source_size']:
        raise ValueError('Unexpected source ISO size')
    if iso_out.resolve().parent != output.resolve() or iso_out.resolve() == source_iso.resolve():
        raise ValueError('Unsafe build destination')
    print('Validating original ISO before replacing current build...', flush=True)
    if digest_file(source_iso) != manifest['source_sha256']:
        raise ValueError('Source ISO hash mismatch; current build preserved')
    # Copy while hashing, then reject a source which differs from extraction.
    print('Copying and hashing source ISO...', flush=True)
    checksum = hashlib.sha256()
    with source_iso.open('rb') as source, iso_out.open('wb') as dest:
        # Preserve the previous report if opening the ISO fails because the emulator holds it.
        (output / 'build_report.json').unlink(missing_ok=True)
        while block := source.read(4 * 1024 * 1024):
            checksum.update(block)
            dest.write(block)
    if checksum.hexdigest() != manifest['source_sha256']:
        raise ValueError('Source ISO hash mismatch; output has not been patched')
    patches.sort()
    assert all(a[0] + len(a[1]) <= b[0] for a, b in zip(patches, patches[1:]))
    with iso_out.open('r+b') as dest:
        for offset, old, new in patches:
            dest.seek(offset)
            if dest.read(len(old)) != old:
                raise ValueError('ISO source bytes differ from overlay bytes')
            dest.seek(offset)
            dest.write(new)
    # Full comparison: every changed byte must belong to an approved text slot.
    print('Verifying full ISO and all patched overlays...', flush=True)
    changed = 0
    with source_iso.open('rb') as source, iso_out.open('rb') as dest:
        position = 0
        while block := source.read(4 * 1024 * 1024):
            actual = dest.read(len(block))
            expected = bytearray(block)
            for offset, _, new in patches:
                begin, end = max(position, offset), min(position + len(block), offset + len(new))
                if begin < end:
                    expected[begin-position:end-position] = new[begin-offset:end-offset]
            if actual != expected:
                raise ValueError(f'Unplanned ISO change near {position:#x}')
            if actual != block:
                changed += sum(a != b for a, b in zip(actual, block))
            position += len(block)
        assert dest.read(1) == b''
        for file, expected in overlays.items():
            member = root_entries[f'OVERLAY/DISC/{file}']
            dest.seek(disc_root['offset'] + member['offset'])
            assert dest.read(member['size']) == expected
        for file, expected in executables.items():
            member = disc_entries[file]
            dest.seek(member['offset'])
            assert dest.read(member['size']) == expected
    for collection, folder in [(overlays, 'overlays'), (executables, 'executables')]:
        for file, new in collection.items():
            target = destination(output / folder, file)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(new)
    result = dict(name=spec['name'], source_sha256=checksum.hexdigest(),
                  output_iso=str(iso_out), output_sha256=digest_file(iso_out),
                  changed_bytes=changed, entries=len(spec['entries']) + len(spec.get('executable_entries', [])),
                  overlays=report, executables=executable_reports, runtime_verified=False,
                  news_layout_patch=spec.get('news_layout_patch'),
                  choice_color_patch=spec.get('choice_color_patch'),
                  imenu_spacing_patch=spec.get('imenu_spacing_patch'),
                  news_layouts=news_layouts,
                  verification='Full ISO differs only in approved text slots, string pools, their data references and explicitly checked engine patches; file sizes unchanged.')
    (output / 'build_report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Built {iso_out}: {result["entries"]} text entries, {changed} changed bytes.')


if __name__ == '__main__':
    main()
