"""UI draft preparation. Refuses to overwrite canonical target cards."""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'scripts'))
from check_segment_sources import source
from check_unmarked_text import structural_records
from catalog_choice_menus import audit_file


def save(folder, name, value):
    (folder / name).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def prepare(segment, targets, pairing_records=None, reasons=None, external_unmarked_dependencies=None):
    folder = ROOT / 'translation/segments' / segment
    folder.mkdir(parents=True, exist_ok=True)
    assert not (folder / 'unmarked.json').exists(), 'Never overwrite manual targets.'
    queue = json.loads((ROOT / f'analysis/segmentation/segments/{segment}.json').read_text(encoding='utf-8'))
    files = queue['files']
    sources, hashes, us_records = {}, [], {}
    for edition in ('jp', 'undub'):
        for file in files:
            relative = f'archives/ROOT/OVERLAY/DISC/{file}'
            data = source(edition, relative)
            sources[edition, file] = data
            hashes.append(dict(path=f'extracted/{edition}/{relative}', sha256=hashlib.sha256(data).hexdigest()))
            if edition == 'undub':
                us_records[file] = {r['record_offset']: r for r in structural_records(data, file)}
    live = {r['key']: r for file in files for r in structural_records(sources['jp', file], file)}
    dependencies = external_unmarked_dependencies or []
    external_keys = {r['key'] for r in dependencies}
    assert len(external_keys) == len(dependencies)
    assert set(live) == {r['key'] for r in queue['unmarked']} | external_keys
    assert set(targets) == set(live) - external_keys
    rows = []
    for entry in queue['unmarked']:
        if entry['key'] in external_keys:
            continue
        row = dict(live[entry['key']])
        row.update(classification_status=entry['classification_status'], source_cstring_boundary=entry['source_cstring_boundary'])
        file, record = row['file'], row['record_offset']
        counterpart_record = (pairing_records or {}).get(row['key'], record)
        counterpart = us_records[file].get(counterpart_record) if counterpart_record is not None else None
        row['jp_record_hex'] = sources['jp', file][record:record+32].hex()
        row.update(source_en=counterpart['jp'] if counterpart else None,
                   source_en_pair_status='author_read_complete_JP_then_US_group_content_and_table_structure_not_offset_only' if counterpart else 'US_pair_not_established',
                   target_en=targets[row['key']], meaning_status='draft',
                   reason=(reasons or {}).get(row['key'], 'JP-first comparison of complete UI group; retain correct US meaning. No fit or runtime approval.'),
                   author_check_status='jp_checked_by_author_not_independent', runtime_verified=False)
        if counterpart:
            row.update(source_en_offset=counterpart['offset'], source_en_pointer_offsets=counterpart['pointer_offsets'],
                       source_en_raw_hex=counterpart['jp_raw_hex'], source_en_record_offset=counterpart_record,
                       source_en_record_hex=sources['undub', file][counterpart_record:counterpart_record+32].hex())
        rows.append(row)
    audits = [audit_file(file) for file in files]
    choices = [dict(file=a['file'], call_offset=c['call_offset'],
                    option_keys=[f'{a["file"]}:record@0x{o["record_offset"]:08X}' for o in c['options']])
               for a in audits for c in a['resolved']]
    save(folder, 'scene.json', dict(segment=segment, status='draft', groups=[], entries=[]))
    save(folder, 'unmarked.json', dict(segment=segment, status='draft', entries=rows, choice_groups=choices))
    save(folder, 'items.json', dict(segment=segment, items=[], documents=[], inventory_ui=[], external_item_dependencies=[]))
    save(folder, 'source-hashes.json', hashes)
    save(folder, 'choice-evidence.json', audits)
    save(folder, 'timing_status.json', dict(segment=segment, status='manual_candidate_not_runtime_verified',
        per_file={file: 'unknown_UI_event_and_notice_intervals' for file in files}, runtime_verified=False,
        note='UI group and no new page commands do not prove display count; actual renderer/composition/width/buffers remain pending.'))
    save(folder, 'manifest.json', dict(segment=segment, scene_sources=[f'translation/segments/{segment}/scene.json'],
        unmarked_sources=[f'translation/segments/{segment}/unmarked.json'], item_source=f'translation/segments/{segment}/items.json',
        required_item_keys=[], required_document_keys=[], required_inventory_ui_keys=[],
        external_item_dependencies=[], external_document_dependencies=[], expected_queue_item_keys=[],
        status='draft_author_complete_independent_review_pending', source_hashes=f'translation/segments/{segment}/source-hashes.json',
        build_status='not_integrated', runtime_verified=False, active_build_manifest_changed=False))
    if dependencies:
        path = folder / 'manifest.json'
        manifest = json.loads(path.read_text(encoding='utf-8'))
        manifest['external_prepared_unmarked_dependencies'] = dependencies
        save(folder, 'manifest.json', manifest)
    print(f'{segment}: {len(rows)} draft UI records, {len(choices)} structural choices; original source hashes checked.')


if __name__ == '__main__':
    prepare('U02', {
        'ATLAS.BIN:record@0x000082F0': 'This is where I left my stuff.',
        'CMPSMENU.BIN:record@0x00003710': '???',
        'CMPSMENU.BIN:record@0x00003730': 'The compass has not yet been obtained.',
        'CMPSMENU.BIN:record@0x00003750': 'Equip this compass',
        'CMPSMENU.BIN:record@0x00003770': 'Cancel',
        'CMPSMENU.BIN:record@0x00003790': '[V0] equipped.',
        'CMPSMENU.BIN:record@0x000037B0': '[V0] is already equipped.',
        'CMPSMENU.BIN:record@0x000037D0': "You can't equip this compass\nbecause you haven't obtained it.",
    }, reasons={
        'CMPSMENU.BIN:record@0x00003710': 'US ??? retained; original fullwidth alignment spaces are not assumed to map to ASCII space width. Real compass row alignment pending.',
        'CMPSMENU.BIN:record@0x000037D0': 'US only says unavailable. Restore JP cause (not obtained) and consequence (cannot equip); full meaning retained, actual notice width pending.'
    })
