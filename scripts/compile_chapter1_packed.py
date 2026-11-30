"""Prepare same-size overlay string pools; never write or replace the ISO.

Only consecutive NUL strings explicitly sourced by the translation catalog or
MES exporter may enter a pool. Unknown nonzero runs end a pool. All strings,
including untranslated records and MES IDs, are preserved by the repacker.
"""
import copy
import hashlib
import json
import re
import struct
from bisect import bisect_right
from collections import Counter, defaultdict

from compile_chapter1_preview import ROOT, candidates, read, choice_offsets, normalized
from text_layout import wrap_colored
from imenu_text_layout import wrap_imenu
from repack_strings import repack_pool
from build_intro_probe import aggregate_aliases

FILES = ('M1_01_00.BIN', 'M1_01_01.BIN', 'M1_01_05.BIN', 'AREA01.BIN', 'IMENU.BIN')


def pinned_strings(data, known):
    """Split around possible instruction-addressed strings and unsafe raw aliases.

    Do not rewrite machine instructions. HI/LO cross-products intentionally
    overestimate references; all compatible load/store forms are included.
    The existing repacker independently rejects remaining address candidates.
    """
    base, code_size = struct.unpack_from('<II', data, 8)
    code_end = code_size + 0x40
    highs, lows = defaultdict(set), defaultdict(set)
    for offset in range(0x40, code_end, 4):
        ins = struct.unpack_from('<I', data, offset)[0]
        op, rs, rt, low = ins >> 26, ins >> 21 & 31, ins >> 16 & 31, ins & 65535
        if op == 15 and rt:
            highs[rt].add(low << 16)
        elif op in (9, 13, 25, 26, 27, 30, 31, *range(32, 64)):
            lows[rs].add((op == 13, low))
    starts = sorted(known)
    pinned = set()

    def pin(target):
        if not 0 <= target < len(data):
            return
        index = bisect_right(starts, target) - 1
        if index >= 0:
            start = starts[index]
            # Pin the following zero padding too: an instruction can address
            # an empty string or storage beyond a terminator.
            pinned.add(start)

    for register, values in highs.items():
        for high in values:
            for unsigned, low in lows[register]:
                address = high | low if unsigned else (high + (low if low < 32768 else low - 65536)) & 0xffffffff
                pin(address - base)
    for offset in range(len(data) - 3):
        target = struct.unpack_from('<I', data, offset)[0] - base
        if not 0 <= target < len(data):
            continue
        # Aligned data pointers to exact starts can be relocated. Everything
        # else pins the affected string, including an alias to its NUL byte.
        if offset < code_end or offset % 4 or target not in known:
            pin(target)
    return pinned


def sourced_pools(data, known, minimum_strings=2):
    """No arbitrary CP932-looking bytes, tail growth, or unknown strings."""
    result, cluster = [], []
    for match in re.finditer(rb'[^\0]+', data):
        if known.get(match.start()) == match.group():
            cluster.append(match.start())
            continue
        if len(cluster) >= minimum_strings:
            result.append(dict(start=cluster[0], end=match.start(), alignment=8))
        cluster = []
    if len(cluster) >= minimum_strings and data[-1:] == b'\0':
        result.append(dict(start=cluster[0], end=len(data), alignment=8))
    return result


def fit_additions(data, pool, selected, additions):
    """Defer whole translations, never truncate text or discard existing edits."""
    strings = {pool['start'] + m.start(): len(m.group()) for m in re.finditer(rb'[^\0]+', data[pool['start']:pool['end']])}
    existing = {e['offset']: len(e['target_en'].encode('ascii')) for e in selected}
    groups = defaultdict(list)
    for entry in additions:
        groups[entry['offset']].append(entry)

    def slot(size):
        return (size + 1 + 7) // 8 * 8

    def used():
        lengths = dict(existing)
        lengths.update({offset: len(rows[0]['target_en'].encode('ascii')) for offset, rows in groups.items()})
        cursor = pool['start']
        for offset, old in strings.items():
            cursor = (cursor + 7) // 8 * 8
            cursor += lengths.get(offset, old) + 1
        return cursor

    deferred = []
    while groups and used() > pool['end']:
        offset = max(groups, key=lambda off: slot(len(groups[off][0]['target_en'].encode('ascii'))) - slot(strings[off]))
        deferred.extend(groups.pop(offset))
    return [entry for rows in groups.values() for entry in rows], deferred


def eligible_entries(rows, aliases, choices, imenu_metrics=False):
    approved = [r for r in rows if r.get('meaning_status', '').startswith('meaning_checked')]
    if not approved or len({normalized(r['target_en']) for r in approved}) != 1:
        raise ValueError('unapproved_or_contextual_variant')
    if len({r['jp'] for r in approved}) != 1:
        raise ValueError('conflicting_JP')
    representatives = {r['id']: r for r in approved}
    if any(r['id'] not in representatives for r in aliases):
        raise ValueError('missing_MES_alias')
    row = approved[0]
    file, offset = row['file'], row['offset']
    choice = (file, offset) in choices
    if not choice and any(r.get('kind') == 'choice_option' or r.get('choice_call_offsets') for r in approved):
        raise ValueError('choice_without_call_proof')
    categories = {r['category'] for r in approved}
    width, lines = (39, 1) if choice else (24, 1) if 'item_name' in categories else (32, 2) if categories & {'item_description', 'inventory_ui', 'documents'} else (39, 2)
    target = normalized(row['target_en'])
    commands = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')
    if not target or not target.isascii() or any(ord(c) < 32 for c in target):
        raise ValueError('unsupported_target')
    if commands.findall(row['jp']) != commands.findall(target):
        raise ValueError('changed_commands')
    if any(not re.fullmatch(r'\[C,\d+\]', cmd) for cmd in commands.findall(target)) or '%' in target:
        raise ValueError('dynamic_or_unmeasured_commands')
    laid_out = (wrap_imenu(target, rows=lines) if file == 'IMENU.BIN' and imenu_metrics
                else wrap_colored(target, width, lines))
    refs = sorted({p for r in approved for p in r['pointer_offsets']})
    picked = [representatives[r['id']] for r in aliases]
    nonmes = [r for r in approved if r['id'] not in {a['id'] for a in aliases}]
    if nonmes:
        picked.append(nonmes[0])
    return [dict(file=file, id=r['id'], offset=offset, pointer_offsets=refs,
                 expected_jp=row['jp'], target_en=laid_out,
                 kind='choice' if choice else r['category'], max_line_length=width,
                 max_lines=lines, translation_sources=sorted({r['source'] for r in rows})) for r in picked]


def compile_packed():
    spec = copy.deepcopy(read('translation/dialogue/chapter1_preview.json'))
    spec['name'] = 'chapter1_same_size_packed_candidate'
    spec['preview_note'] = 'Additional storage candidates; no ISO written, new windows require playtesting.'
    grouped, known, aliases = defaultdict(list), defaultdict(dict), defaultdict(list)
    for row in candidates(read('translation/chapter1/manifest.json')):
        grouped[row['file'], row['offset']].append(row)
        known[row['file']][row['offset']] = row['jp'].encode('cp932')
    for row in read('analysis/text/jp_messages.json'):
        known[row['file']][row['text_offset']] = row['text'].encode('cp932')
        known[row['file']][row['id_offset']] = row['id'].encode('ascii')
        aliases[row['file'], row['text_offset']].append(row)
    for entry in spec['entries']:
        known[entry['file']][entry['offset']] = entry['expected_jp'].encode('cp932')
    existing = {(e['file'], e['offset']) for e in spec['entries']}
    manifest = read('manifests/jp.json')
    hashes = {r['path'].split('/')[-1]: r['sha256'] for r in manifest['archives']['ROOT']}
    choices, packed, skipped = choice_offsets(), [], []
    for file in FILES:
        original = (ROOT / 'extracted/jp/archives/ROOT/OVERLAY/DISC' / file).read_bytes()
        if hashlib.sha256(original).hexdigest() != hashes[file]:
            raise ValueError(f'Source hash differs: {file}')
        # Previously checked pools must remain whole. Extend their selected
        # translation set directly instead of losing their skipped strings
        # when a conservative instruction pin splits the discovery clusters.
        for prior in list(spec.get('string_pools', [])):
            if prior['file'] != file:
                continue
            additions = []
            for (source_file, offset), rows in sorted(grouped.items()):
                if source_file == file and prior['start'] <= offset < prior['end'] and (file, offset) not in existing:
                    try:
                        additions.extend(eligible_entries(rows, aliases[file, offset], choices,
                                         spec.get('imenu_spacing_patch') == 'native24_v1'))
                    except ValueError:
                        continue
            if not additions:
                continue
            selected = [e for e in spec['entries'] if e['file'] == file and prior['start'] <= e['offset'] < prior['end']]
            additions, deferred = fit_additions(original, prior, selected, additions)
            if not additions:
                continue
            try:
                _, ranges, report = repack_pool(original, prior, aggregate_aliases(selected + additions))
            except ValueError as error:
                skipped.append(dict(prior, reason=str(error), extending_existing_pool=True))
                continue
            definition = dict(prior, reference_offsets=[r['offset'] for r in ranges if r['kind'] == 'pointer'])
            spec['string_pools'] = [definition if p == prior else p for p in spec['string_pools']]
            spec['entries'].extend(additions)
            existing.update((e['file'], e['offset']) for e in additions)
            packed.append(dict(definition, added_entries=len(additions), deferred_ids=[e['id'] for e in deferred],
                               extended_existing_pool=True, report=report))
        pinned = pinned_strings(original, known[file])
        movable = {offset: text for offset, text in known[file].items() if offset not in pinned}
        # A single sourced string may use its own verified zero padding too;
        # raw/interior/code references are checked just as for larger pools.
        for pool in sourced_pools(original, movable, minimum_strings=1):
            prior = [p for p in spec.get('string_pools', []) if p['file'] == file and p['start'] < pool['end'] and pool['start'] < p['end']]
            if any(not (pool['start'] <= p['start'] and p['end'] <= pool['end']) for p in prior):
                skipped.append(dict(file=file, **pool, reason='partial_existing_pool_overlap'))
                continue
            additions = []
            for (source_file, offset), rows in sorted(grouped.items()):
                if source_file != file or not pool['start'] <= offset < pool['end'] or (file, offset) in existing:
                    continue
                try:
                    additions.extend(eligible_entries(rows, aliases[file, offset], choices,
                                     spec.get('imenu_spacing_patch') == 'native24_v1'))
                except ValueError:
                    # Storage work never changes semantic/layout approval.
                    continue
            if not additions:
                continue
            selected = [e for e in spec['entries'] if e['file'] == file and pool['start'] <= e['offset'] < pool['end']]
            definition = dict(file=file, **pool)
            additions, deferred = fit_additions(original, pool, selected, additions)
            if not additions:
                skipped.append(dict(definition, reason='no_additional_translation_fits', deferred_ids=[e['id'] for e in deferred]))
                continue
            try:
                _, ranges, report = repack_pool(original, definition, aggregate_aliases(selected + additions))
            except ValueError as error:
                skipped.append(dict(definition, reason=str(error), candidate_entries=len(additions)))
                continue
            definition['reference_offsets'] = [r['offset'] for r in ranges if r['kind'] == 'pointer']
            spec['string_pools'] = [p for p in spec.get('string_pools', []) if p not in prior] + [definition]
            spec['entries'].extend(additions)
            existing.update((e['file'], e['offset']) for e in additions)
            packed.append(dict(definition, added_entries=len(additions), deferred_ids=[e['id'] for e in deferred], report=report))
    placed = {(e['file'], e['offset']) for e in [*spec['entries'], *spec.get('executable_entries', [])]}
    remaining = []
    for (file, offset), rows in sorted(grouped.items()):
        if (file, offset) in placed:
            continue
        try:
            eligible_entries(rows, aliases[file, offset], choices,
                             spec.get('imenu_spacing_patch') == 'native24_v1')
            reason = 'executable_storage_or_reference_analysis' if file == 'SLPS_256.06' else 'overlay_storage_or_pinned_reference'
        except ValueError as error:
            reason = str(error)
        remaining.append(dict(file=file, offset=offset, ids=[r['id'] for r in rows],
                              sources=sorted({r['source'] for r in rows}), reason=reason))
    plan = dict(iso_written=False, runtime_verified=False,
                base_spec='translation/dialogue/chapter1_preview.json',
                base_spec_sha256=hashlib.sha256((ROOT / 'translation/dialogue/chapter1_preview.json').read_bytes()).hexdigest(),
                source_sha256={f:hashes[f] for f in FILES},
                new_entries=sum(p['added_entries'] for p in packed),
                total_entries=len(spec['entries']) + len(spec.get('executable_entries', [])), pools=packed, skipped_pools=skipped,
                remaining_physical_groups=len(remaining), remaining_reasons=dict(Counter(r['reason'] for r in remaining)), remaining=remaining)
    for path, data in [('translation/dialogue/chapter1_packed.json', spec), ('analysis/chapter1/packed_plan.json', plan)]:
        (ROOT / path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return plan


if __name__ == '__main__':
    result = compile_packed()
    print(json.dumps({k:v for k,v in result.items() if k not in ('pools', 'source_sha256', 'skipped_pools', 'remaining')}, ensure_ascii=False))
    print('Accepted pools:', len(result['pools']), 'Skipped pools:', len(result['skipped_pools']))
