"""Prepare bounded ELF text slots for the next build; never write an ISO."""
import copy
import hashlib
import json
from collections import Counter, defaultdict

from compile_chapter1_preview import ROOT, candidates, read
from compile_chapter1_packed import eligible_entries
from build_intro_probe import elf_address, elf_interior_aliases, aggregate_aliases
from repack_strings import repack_pool


def bounded_end(data, offset, expected):
    old = expected.encode('cp932')
    end = offset + len(old) + 1
    if data[offset:end] != old + b'\0':
        raise ValueError('ELF source text differs')
    # Only padding up to the next 16-byte boundary, never
    # scan into a distant empty region or consume the following nonzero byte.
    limit = min((end + 15) // 16 * 16, len(data))
    while end < limit and data[end] == 0:
        end += 1
    return end


def compile_slots():
    base_path = ROOT / 'translation/dialogue/chapter1_packed.json'
    spec = copy.deepcopy(read(str(base_path)))
    spec['name'] = 'chapter1_packed_with_bounded_elf_slots_candidate'
    file = 'SLPS_256.06'
    original = (ROOT / 'extracted/jp/disc' / file).read_bytes()
    source = next(r for r in read('manifests/jp.json')['disc'] if r['path'] == file)
    if hashlib.sha256(original).hexdigest() != source['sha256']:
        raise ValueError('Original ELF hash differs')
    grouped = defaultdict(list)
    existing = {e['offset'] for e in spec.get('executable_entries', []) if e['file'] == file}
    pools = [p for p in spec.get('executable_pools', []) if p['file'] == file]
    for row in candidates(read('translation/chapter1/manifest.json')):
        if row['file'] == file and row['offset'] not in existing:
            grouped[row['offset']].append(row)
    ready, skipped, guards = [], [], []
    for offset, rows in sorted(grouped.items()):
        info = dict(offset=offset, ids=[r['id'] for r in rows])
        try:
            entries = eligible_entries(rows, [], set())
            end = bounded_end(original, offset, entries[0]['expected_jp'])
            if offset < 0x350000 or offset % 8:
                raise ValueError('unsupported_ELF_slot_region_or_alignment')
            if any(p['start'] < end and offset < p['end'] for p in pools):
                raise ValueError('existing_ELF_pool_overlap')
            if len(entries[0]['target_en'].encode('ascii')) + 1 > end - offset:
                raise ValueError('bounded_slot_capacity_exceeded')
            address = elf_address(original, offset, end - offset)
            # Existing index examines all aligned raw VAs and whole-file
            # HI/LO/GP candidates. Include NUL and all padding in its extent.
            guards.append(dict(offset=offset, expected_jp='x' * (end - offset - 1)))
            ready.append(dict(info, end=end, address=address, entries=entries))
        except ValueError as error:
            skipped.append(dict(info, reason=str(error)))
    blocked = elf_interior_aliases(original, guards)
    groups = []
    for row in ready:
        if row['offset'] in blocked:
            skipped.append(dict(offset=row['offset'], ids=row['ids'], reason='interior_or_padding_address_candidate'))
            continue
        # Keep each start address unchanged, including when two slots touch.
        # Coalescing them could move a later string addressed by a distant
        # HI/LO sequence, while the interior guard only proves its interior.
        groups.append(dict(start=row['offset'], end=row['end'], entries=list(row['entries'])))
    accepted = []
    for group in groups:
        definition = dict(file=file, container='elf', start=group['start'], end=group['end'],
                          alignment=8, reference_min_offset=0x2c0000)
        try:
            _, ranges, report = repack_pool(original, definition, aggregate_aliases(group['entries']))
            if len(report['mapping']) != 1 or report['mapping'][0]['old_offset'] != report['mapping'][0]['new_offset']:
                raise ValueError('ELF bounded slot would relocate a string')
        except ValueError as error:
            skipped.append(dict(start=group['start'], end=group['end'], ids=[e['id'] for e in group['entries']], reason=str(error)))
            continue
        definition['reference_offsets'] = [r['offset'] for r in ranges if r['kind'] == 'pointer']
        spec.setdefault('executable_pools', []).append(definition)
        spec['executable_entries'].extend(group['entries'])
        accepted.append(dict(definition, entries=len(group['entries']), kinds=dict(Counter(e['kind'] for e in group['entries'])), report=report))
    plan = dict(iso_written=False, runtime_verified=False, source_sha256=source['sha256'],
                base_spec_sha256=hashlib.sha256(base_path.read_bytes()).hexdigest(),
                new_entries=sum(g['entries'] for g in accepted),
                total_entries=len(spec['entries']) + len(spec['executable_entries']),
                accepted=accepted, skipped=skipped)
    for path, data in [('translation/dialogue/chapter1_elf_slots.json', spec), ('analysis/chapter1/elf_slot_plan.json', plan)]:
        (ROOT / path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return plan


if __name__ == '__main__':
    plan = compile_slots()
    print(json.dumps({k:v for k,v in plan.items() if k not in ('accepted', 'skipped')}, ensure_ascii=False))
    print('Skipped:', dict(Counter(r['reason'] for r in plan['skipped'])))
