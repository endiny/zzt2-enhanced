"""Audit remaining T/U/G scope and live source-pointer inventory, never build/ISO.

Manual acceptance is recorded separately; this script cannot grant semantic approval.
"""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from catalog_items import export_catalog
from check_segment_sources import ROOT, check as check_overlay, prepared_authority, read, require
from check_global_segment_sources import check as check_global
from check_item_subset_sources import check as check_items
from check_name_segment_sources import check as check_names

OVERLAYS = ['T01', 'U01', 'U02', 'U03', 'G01']
GLOBALS = ['G02-A', 'G02-B', *['G03-'+s for s in 'ABCDEFG']]
ITEMS = ['G04-'+s for s in 'ABCD']
NAMES = ['G05-'+s for s in 'CDEFGH']
SCOPE = 'translation/plan/remaining_tug_scope.json'
REPORT = 'translation/plan/remaining_tug_source_checkpoint.json'


def sha(path):
    return hashlib.sha256((ROOT/path).read_bytes()).hexdigest()


def save(path, value):
    (ROOT/path).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def create_scope():
    """Freeze the old remaining queue, excluding only the already prepared baseline."""
    require(not (ROOT/SCOPE).exists(), 'Do not overwrite frozen assigned scope')
    base_paths = ['analysis/segmentation/candidate_plan.json', 'translation/plan/en_common_text_review_checkpoint.json']
    covered = {(r['file'], p) for path in base_paths for r in read(path)['entries'] for p in r['pointer_offsets']}
    catalog = {r['key']: r for r in export_catalog()['items']}
    entries = []
    for parent in ['T01', 'U01', 'U02', 'U03', 'G01', 'G02', 'G03', 'G04', 'G05']:
        queue = read(f'analysis/segmentation/segments/{parent}.json')
        for r in queue['mes']:
            entries.append(dict(parent=parent, category='mes', key=r['file']+':'+r['id'], file=r['file'], pointer_offset=r['text_pointer_offset']))
        for r in [*queue['unmarked'], *queue['elf_records']]:
            for pointer in r['pointer_offsets']:
                if (r['file'], pointer) not in covered:
                    entries.append(dict(parent=parent, category='unmarked' if r['file'] != 'SLPS_256.06' else 'elf', key=r['key'], file=r['file'], pointer_offset=pointer))
        for r in queue['item_definitions']:
            for field in r['remaining_fields']:
                pointer = catalog[r['key']]['jp'][field]['pointer_offset']
                if ('SLPS_256.06', pointer) not in covered:
                    entries.append(dict(parent=parent, category='item_field', key=r['key']+'.'+field, file='SLPS_256.06', pointer_offset=pointer))
        for r in queue['name_fields']:
            if ('SLPS_256.06', r['pointer_offset']) not in covered:
                entries.append(dict(parent=parent, category='name_field', key=r['id'], file='SLPS_256.06', pointer_offset=r['pointer_offset']))
    require(len(entries) == 1772 and len({(r['file'],r['pointer_offset']) for r in entries}) == 1772, 'Original assigned scope differs')
    save(SCOPE, dict(date='2026-11-29', assignment='All remaining T/U/G except X01; original queue snapshot, not visibility proof.',
                     original_queue_fields=len(entries), counts_by_parent=dict(Counter(r['parent'] for r in entries)),
                     entries=entries, baseline_scope_inputs=base_paths,
                     note='Includes one previously prepared TITLE profile and two original payload candidates. Item shortening updates targets, not this assigned pointer scope.'))


def flatten(card):
    rows = list(card.get('entries', []))
    rows += [r for g in card.get('groups', []) for r in g.get('entries', [])]
    return rows


def live_baseline_entry(entry):
    card = read(entry['source'])
    category, key = entry.get('category'), entry['key']
    if category == 'item_field':
        item, field = key.rsplit(':' if ':' in key else '.', 1)
        rows = [r for r in card['items'] if r['key'] == item]
        require(len(rows) == 1, 'Baseline item authority ambiguous')
        return rows[0]['target_en'][field]
    if category == 'mes':
        file, ident = key.split(':', 1)
        rows = [r for r in flatten(card) if r.get('id') == ident and (r.get('file') or r.get('jp_record', {}).get('file') or card.get('source_file')) == file]
    else:
        pool = card.get('documents', []) if category == 'documents' else (
            card.get('inventory_ui', []) + card.get('entries', []) if category in ('inventory_ui', 'global_dependency') else flatten(card))
        rows = [r for r in pool if r.get('key') == key]
    require(len(rows) == 1, 'Baseline authority ambiguous: '+entry['source']+' / '+key)
    return rows[0]['target_en']


def verify_partition(scope, entries, preserved, external_in_queue):
    assigned = {(r['file'],r['pointer_offset']) for r in scope['entries']}
    observed = {(r['file'],p) for r in entries for p in r['pointer_offsets']}
    kept = {(r['file'],p) for r in preserved for p in r['pointer_offsets']}
    existing = {(r['file'],p) for r in external_in_queue for p in r['pointer_offsets']}
    require(len(observed) == len(entries), 'New fields contain duplicate pointers')
    require(not(observed & kept or observed & existing or kept & existing), 'Scope partitions overlap')
    require(observed | kept | existing == assigned, 'Assigned original scope missing or extended')
    return assigned, observed


def checked_authority_paths(manifest):
    """Include validated external cards in the snapshot, not only new targets."""
    paths = set(manifest.get('scene_sources', []) + manifest.get('unmarked_sources', []))
    for field in ('item_source', 'source_hashes', 'global_dependency_source'):
        if manifest.get(field):
            paths.add(manifest[field])
    paths.update(manifest.get('source_sha256', {}).keys())
    if manifest.get('source_hashes'):
        paths.update(r['path'] for r in read(manifest['source_hashes']))
    for field in ('external_prepared_mes_dependencies', 'external_prepared_unmarked_dependencies',
                  'external_item_dependencies', 'external_document_dependencies', 'external_dependencies'):
        paths.update(r['source'] for r in manifest.get(field, []) if isinstance(r, dict) and r.get('source'))
    if manifest.get('item_source'):
        paths.update(r['source'] for r in read(manifest['item_source']).get('external_item_dependencies', []) if r.get('source'))
    return paths


def audit():
    scope = read(SCOPE)
    reports, entries, preserved, external_in_queue = [], [], [], []
    paths = {SCOPE, 'manifests/jp.json', 'manifests/undub.json',
             'extracted/jp/disc/SLPS_256.06', 'extracted/undub/disc/SLUS_215.01'}

    def add(segment, path, key, file, pointers, en, category):
        paths.add(path)
        entries.append(dict(segment=segment, source=path, key=key, file=file, pointer_offsets=pointers,
                            target_en=en, category=category, cp932_bytes_with_nul=len(en.encode('cp932'))+1))

    for segment in OVERLAYS:
        reports.append(check_overlay(segment))
        manifest = read(f'translation/segments/{segment}/manifest.json')
        paths.update(checked_authority_paths(manifest))
        paths.add(f'translation/segments/{segment}/manifest.json')
        for path in manifest['scene_sources']:
            for row in flatten(read(path)):
                add(segment,path,row['jp_record']['file']+':'+row['id'],row['jp_record']['file'],[row['jp_record']['text_pointer_offset']],row['target_en'],'mes')
        for path in manifest['unmarked_sources']:
            for row in read(path)['entries']:
                add(segment,path,row['key'],row['file'],row['pointer_offsets'],row['target_en'],'unmarked')
        path = manifest['item_source']
        for row in read(path)['documents']:
            add(segment,path,row['key'],'SLPS_256.06',row['pointer_offsets'],row['target_en'],'documents')
        for ref in manifest.get('external_prepared_unmarked_dependencies', []):
            if ref['file'] == 'TITLE.BIN':
                row = prepared_authority(ref)
                paths.add(ref['source'])
                external_in_queue.append(dict(key=ref['key'],file=ref['file'],pointer_offsets=ref['pointer_offsets'],source=ref['source'],target_en=row['target_en']))
    for segment in GLOBALS:
        reports.append(check_global(segment))
        manifest_path = f'translation/segments/{segment}/manifest.json'
        manifest = read(manifest_path)
        paths.update(checked_authority_paths(manifest))
        paths.add(manifest_path)
        for row in read(manifest['source'])['entries']:
            add(segment,manifest['source'],row['key'],'SLPS_256.06',row['pointer_offsets'],row['target_en'],'global')
        preserved += [dict(row, segment=segment, file='SLPS_256.06') for row in manifest.get('preserved_original_records', [])]
    for segment in ITEMS:
        reports.append(check_items(segment))
        manifest_path = f'translation/segments/{segment}/manifest.json'
        manifest = read(manifest_path)
        paths.update(checked_authority_paths(manifest))
        paths.add(manifest_path)
        for row in read(manifest['source'])['items']:
            for field in ('name', 'description'):
                add(segment,manifest['source'],row['key']+'.'+field,'SLPS_256.06',[row['jp_record'][field]['pointer_offset']],row['target_en'][field],'item_field')
    for segment in NAMES:
        reports.append(check_names(segment))
        manifest_path = f'translation/segments/{segment}/manifest.json'
        manifest = read(manifest_path)
        paths.update(checked_authority_paths(manifest))
        paths.add(manifest_path)
        for row in read(manifest['source'])['entries']:
            add(segment,manifest['source'],row['key'],'SLPS_256.06',[row['jp']['pointer_offset']],row['target_en'],'name_field')
    assigned, observed = verify_partition(scope, entries, preserved, external_in_queue)
    # Older inventories are used only for scope; targets are resolved LIVE after
    # authorized item-name shortening and source edits, never copied back from history.
    base = read('analysis/segmentation/candidate_plan.json')['entries'] + read('translation/plan/en_common_text_review_checkpoint.json')['entries']
    unique, conflicts, baseline_changes = {}, [], []
    for row in base:
        current = live_baseline_entry(row)
        if current != row['target_en']:
            baseline_changes.append(dict(source=row['source'],key=row['key'],status='Live authority differs from historical target; separate authorized/reviewed delta, not reapproved here.'))
        paths.add(row['source'])
        for p in row['pointer_offsets']:
            key = (row['file'],p)
            if key in unique and unique[key] != current:
                conflicts.append(dict(file=key[0],pointer=p))
            unique[key] = current
    require(not(observed & set(unique)), 'New targets duplicate already prepared baseline pointers')
    for row in entries:
        for p in row['pointer_offsets']:
            unique[row['file'],p] = row['target_en']
    require(not conflicts, 'Current source target conflicts')
    return dict(date='2026-11-29',stage='source_scope_audit_not_semantic_build_or_runtime_acceptance',
                original_assigned_queue_fields=len(assigned), new_target_fields=len(entries),
                preserved_original_records_without_target=preserved, existing_authority_in_original_queue=external_in_queue,
                source_reports=reports, counts_by_new_segment=dict(Counter(r['segment'] for r in entries)),
                new_entries=entries, source_file_sha256={p:sha(p) for p in sorted(paths)},
                combined_candidate_entries=len(base)+len(entries),combined_unique_pointer_fields=len(unique),pointer_conflicts=conflicts,
                historical_target_differences=baseline_changes,
                preexisting_editorial_delta='translation/ui/item_name_shortening_changes.json',
                preexisting_changed_file_review_receipts_are_historical=True,
                semantic_review='Consult exact independent receipts and manual acceptance ledgers; no automatic approval.',
                layout_checked=False,build_checked=False,runtime_verified=False,iso_written=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze-scope', action='store_true')
    args = parser.parse_args()
    if args.freeze_scope:
        create_scope()
    result = audit()
    save(REPORT,result)
    print(json.dumps({k:v for k,v in result.items() if k in ('original_assigned_queue_fields','new_target_fields','combined_candidate_entries','combined_unique_pointer_fields','pointer_conflicts','counts_by_new_segment')},ensure_ascii=False,indent=2))
