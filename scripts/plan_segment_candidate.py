"""Inventory segment candidates and pointer conflicts; never build or write an ISO."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from check_segment_sources import ROOT, card_file, check, read


def rows(segment):
    manifest = read(f'translation/segments/{segment}/manifest.json')
    for path in manifest['scene_sources']:
        card = read(path)
        for group in [dict(entries=card.get('entries', [])), *card.get('groups', [])]:
            for row in group['entries']:
                file = card_file(row, group, card)
                yield dict(segment=segment, source=path, category='mes',
                    key=f'{file}:{row["id"]}', file=file,
                    pointer_offsets=[row['jp_record']['text_pointer_offset']], target_en=row['target_en'])
    for path in manifest['unmarked_sources']:
        for row in read(path)['entries']:
            yield dict(segment=segment, source=path, category='unmarked', key=row['key'],
                file=row['file'], pointer_offsets=row['pointer_offsets'], target_en=row['target_en'])
    path = manifest['item_source']
    card = read(path)
    for row in card['items']:
        for field in ('name', 'description'):
            yield dict(segment=segment, source=path, category='item_field',
                key=row['key'] + ':' + field, file='SLPS_256.06',
                pointer_offsets=[row['fields'][field]['pointer_offset']], target_en=row['target_en'][field])
    for category in ('documents', 'inventory_ui'):
        for row in card.get(category, []):
            yield dict(segment=segment, source=path, category=category, key=row['key'],
                file='SLPS_256.06', pointer_offsets=row['pointer_offsets'], target_en=row['target_en'])
    if manifest.get('global_dependency_source'):
        path = manifest['global_dependency_source']
        for row in read(path)['entries']:
            yield dict(segment=segment, source=path, category='global_dependency', key=row['key'],
                file='SLPS_256.06', pointer_offsets=row['pointer_offsets'], target_en=row['target_en'])


def plan(segments):
    reports = [check(segment) for segment in segments]
    entries = [row for segment in segments for row in rows(segment)]
    pointers = defaultdict(list)
    for row in entries:
        row['cp932_bytes_with_nul'] = len(row['target_en'].encode('cp932')) + 1
        for pointer in row['pointer_offsets']:
            pointers[row['file'], pointer].append(row)
    conflicts = [dict(file=file, pointer_offset=pointer,
        entries=[dict(segment=row['segment'], key=row['key'], target_en=row['target_en']) for row in group])
        for (file, pointer), group in pointers.items() if len({row['target_en'] for row in group}) > 1]
    sources = sorted({row['source'] for row in entries})
    return dict(segments=segments, source_reports=reports,
        counts_by_category=dict(Counter(row['category'] for row in entries)),
        candidate_entries=len(entries), unique_pointer_fields=len(pointers), pointer_conflicts=conflicts,
        source_sha256={path: hashlib.sha256((ROOT / path).read_bytes()).hexdigest() for path in sources},
        entries=entries, encoding_blockers=[row for report in reports for row in report['encoding_blockers']],
        external_dependency_sources_copied_into_this_candidate=False,
        existing_bank_dependency_status='not_inferred_from_source_inventory',
        layout_status='actual_window_profiles_and_wrapping_pending',
        meaning_status='consult_independent_review_and_acceptance_files_per_segment',
        active_bank_manifest_changed=False, build_checked=False, runtime_verified=False, iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('segments', nargs='+')
    args = parser.parse_args()
    report = plan(args.segments)
    out = ROOT / 'analysis/segmentation/candidate_plan.json'
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: report[key] for key in ('segments', 'candidate_entries',
        'unique_pointer_fields', 'counts_by_category', 'pointer_conflicts', 'encoding_blockers', 'iso_written')}, ensure_ascii=False))
