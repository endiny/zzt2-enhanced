"""Validate chapter translation sources and report prepared text separately from ISO coverage."""
import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def scene_entries(scene):
    yield from scene.get('entries', [])
    for group in scene.get('groups', []):
        yield from group['entries']


def normalized(text):
    return ' '.join(text.split())


def collect(write=True):
    manifest = read_json('translation/chapter1/manifest.json')
    jp_rows = read_json('analysis/text/jp_messages.json')
    us_rows = read_json('analysis/text/undub_messages.json')
    jp = {(r['file'], r['id']): r for r in jp_rows}
    us = {(r['file'], r['id']): r for r in us_rows}
    if len(jp) != len(jp_rows) or len(us) != len(us_rows):
        raise ValueError('Non-unique source file/MES key')
    original_hashes = {edition: {r['path']: r['sha256'] for r in read_json(f'manifests/{edition}.json')['archives']['ROOT']}
                       for edition in ('jp', 'undub')}
    source_data, prepared, drafts, pending, errors = {}, {}, {}, [], []
    active = read_json('translation/dialogue/intro_probe.json')
    sources = [(dict(source_file=e['file']), dict(e, jp=e['expected_jp'],
                meaning_status='existing_probe'), 'translation/dialogue/intro_probe.json')
               for e in active['entries'] if (e['file'], e['id']) in jp]
    for path in manifest['scene_sources']:
        scene = read_json(path)
        sources.extend((scene, e, path) for e in scene_entries(scene))
    for scene, entry, path in sources:
        file = scene['source_file']
        key = file, entry['id']
        row = jp.get(key)
        try:
            if row is None or entry['jp'] != row['text']:
                raise ValueError('JP source text differs')
            for edition, record in [('jp', row), ('undub', us.get(key))]:
                if record is None:
                    continue
                cache_key = edition, file
                if cache_key not in source_data:
                    source_data[cache_key] = (ROOT / f'extracted/{edition}/archives/ROOT/OVERLAY/DISC' / file).read_bytes()
                    if hashlib.sha256(source_data[cache_key]).hexdigest() != original_hashes[edition][f'OVERLAY/DISC/{file}']:
                        raise ValueError(f'{edition} original file hash differs')
                data = source_data[cache_key]
                offset = record['text_offset']
                raw = bytes.fromhex(record['raw_hex'])
                if data[offset:offset + len(raw) + 1] != raw + b'\0':
                    raise ValueError(f'{edition} original bytes differ')
                for ptr, target in [('text_pointer_offset', offset), ('id_pointer_offset', record['id_offset'])]:
                    if struct.unpack_from('<I', data, record[ptr])[0] != record['load_base'] + target:
                        raise ValueError(f'{edition} source pointer differs')
                ident = entry['id'].encode('ascii') + b'\0'
                if data[record['id_offset']:record['id_offset'] + len(ident)] != ident:
                    raise ValueError(f'{edition} source MES id differs')
            if 'source_en' in entry and entry['source_en'] != (us[key]['text'] if key in us else None):
                raise ValueError('US source text differs')
            for evidence in entry.get('source_ascii_evidence', []):
                if evidence['file'] != file:
                    raise ValueError('ASCII evidence must refer to the same original file')
                data = source_data['jp', file]
                offset = evidence['offset']
                raw = evidence['expected_ascii'].encode('ascii') + b'\0'
                if data[offset:offset + len(raw)] != raw or any(
                        struct.unpack_from('<I', data, ref)[0] != row['load_base'] + offset
                        for ref in evidence.get('pointer_offsets', [])):
                    raise ValueError('Original ASCII evidence differs')
            status = entry.get('meaning_status', 'draft')
            if status.startswith('pending_'):
                pending.append(dict(file=file, id=entry['id'], status=status,
                                    source=path, questions=entry.get('questions', [])))
                continue
            target = entry['target_en']
            target.encode('ascii')
            if not target.strip() or any(ord(c) < 32 and c != '\n' for c in target):
                raise ValueError('Empty target or unsupported control byte')
            if COMMANDS.findall(entry['jp']) != COMMANDS.findall(target):
                raise ValueError('Original JP commands/placeholders changed')
            item = dict(file=file, id=entry['id'], jp=entry['jp'], target_en=target,
                        meaning_status=status, questions=entry.get('questions', []),
                        source=path, jp_text_offset=row['text_offset'],
                        jp_text_pointer_offset=row['text_pointer_offset'],
                        build_checked=path == 'translation/dialogue/intro_probe.json', runtime_checked=False)
            collection = prepared if status == 'existing_probe' or status.startswith('meaning_checked') else drafts
            if key in prepared:
                if normalized(prepared[key]['target_en']) != normalized(target):
                    raise ValueError(f'Conflicting translation with {prepared[key]["source"]}')
                item['build_checked'] |= prepared[key]['build_checked']
            collection[key] = item
        except (ValueError, UnicodeError) as error:
            errors.append(f'{path}: {file}/{entry["id"]}: {error}')
    if errors:
        raise ValueError('\n'.join(errors))
    files = {f for stage in manifest['source_scopes'] for f in stage['files']}
    totals = Counter(r['file'] for r in jp_rows if r['file'] in files)
    counts = Counter(file for file, _ in prepared)
    aliases = defaultdict(list)
    for row in jp_rows:
        if row['file'] in files:
            aliases[row['file'], row['text_offset']].append(row['id'])
    alias_gaps = [dict(file=file, text_offset=offset, missing_ids=[i for i in ids if (file, i) not in prepared])
                  for (file, offset), ids in aliases.items()
                  if any((file, i) in prepared for i in ids) and any((file, i) not in prepared for i in ids)]
    shared_prepared = defaultdict(list)
    for item in prepared.values():
        shared_prepared[item['file'], item['jp_text_offset']].append(item)
    source_variants = [dict(file=file, text_offset=offset,
                            translations=[dict(id=e['id'], target_en=e['target_en'],
                                               pointer_offset=e['jp_text_pointer_offset']) for e in entries],
                            integration_requirement='Review contextual variants, then split per-reference storage or agree a common rendering; do not overwrite shared strings blindly.')
                       for (file, offset), entries in shared_prepared.items()
                       if len({normalized(e['target_en']) for e in entries}) > 1]
    larger_targets = [dict(file=e['file'], id=e['id'],
                           original_text_bytes=jp[e['file'], e['id']]['text_bytes'],
                           target_text_bytes=len(e['target_en'].encode('ascii')))
                      for e in prepared.values()
                      if len(e['target_en'].encode('ascii')) > jp[e['file'], e['id']]['text_bytes']]
    localized_names = re.compile(r'\b(?:Stephanie|McMurrough|Joshua|Harwell|Goldstein|Sophia|Briggs|Schiller|Kozlov|Bradford|Wyatt|Patton|Riggs|Callaway|Trapp|Randall|Hudson)\b|\bDel Ray\b')
    name_hits = [dict(file=e['file'], id=e['id'], hits=localized_names.findall(e['target_en']))
                 for e in prepared.values() if localized_names.search(e['target_en'])]
    title_hits = [dict(file=e['file'], id=e['id']) for e in prepared.values()
                  if 'Mayor' in e['target_en'] and '知事' in e['jp'] and '市長' not in e['jp']]
    report = dict(prepared_mes=len(prepared), draft_mes=len(set(drafts) - set(prepared)),
                  included_in_current_spec=sum(e['build_checked'] for e in prepared.values()),
                  new_prepared_mes=sum(not e['build_checked'] for e in prepared.values()),
                  pending=pending,
                  runtime_verified=False,
                  by_file={file: dict(source_mes=count, prepared_mes=counts[file]) for file, count in sorted(totals.items())},
                  source_hashes={f'{edition}/{file}': hashlib.sha256(data).hexdigest()
                                 for (edition, file), data in sorted(source_data.items())},
                  alias_gaps=alias_gaps,
                  shared_source_variants=source_variants,
                  storage_estimate=dict(targets_longer_than_original=len(larger_targets),
                                        records=larger_targets,
                                        note='Conservative byte-length comparison only; not a pool-capacity, pointer-safety or runtime-layout proof.'),
                  localization_lint=dict(known_us_name_hits=name_hits, possible_governor_to_mayor_errors=title_hits,
                                         note='Targeted checks only; independent Japanese meaning review remains necessary.'),
                  limitations=manifest['limitations'])
    extra_outputs = []
    if 'item_source' in manifest:
        from catalog_items import check_manual, export_catalog
        path = ROOT / manifest['item_source']
        check_manual(export_catalog(), path)
        manual = json.loads(path.read_text(encoding='utf-8'))
        for category in ('items', 'documents', 'inventory_ui'):
            for item in manual[category]:
                item['_translation_source'] = manifest['item_source']
        for additional in manifest.get('additional_item_sources', []):
            path = ROOT / additional
            check_manual(export_catalog(), path)
            extra = json.loads(path.read_text(encoding='utf-8'))
            for category in ('items', 'documents', 'inventory_ui'):
                manual[category].extend(dict(item, _translation_source=additional) for item in extra.get(category, []))
        all_keys = [item['key'] for category in ('items', 'documents', 'inventory_ui') for item in manual[category]]
        if len(all_keys) != len(set(all_keys)):
            raise ValueError('Duplicate item/document/inventory keys across sources')
        fields = [(f'{e["key"]}.{field}', e.get('field_meaning_status', {}).get(field, e['meaning_status']))
                  for e in manual['items'] for field in ('name', 'description')]
        fields += [(e['key'], e['meaning_status']) for e in manual['documents'] + manual['inventory_ui']]
        report['item_text'] = dict(items=len(manual['items']), documents=len(manual['documents']),
                                   inventory_help=len(manual['inventory_ui']),
                                   prepared_fields=sum(status.startswith('meaning_checked') for _, status in fields),
                                   pending_fields=[key for key, status in fields if not status.startswith('meaning_checked')],
                                   included_in_current_spec=0, runtime_verified=False,
                                   availability='See individual evidence/status; not all candidates proven available in first chapter.')
        ready_fields = []
        for item in manual['items']:
            for field in ('name', 'description'):
                status = item.get('field_meaning_status', {}).get(field, item['meaning_status'])
                if status.startswith('meaning_checked'):
                    ready_fields.append(dict(key=f'{item["key"]}.{field}', source=item['_translation_source'],
                                             source_path=item['source_path'], jp=item['jp'][field],
                                             target_en=item['target_en'][field], meaning_status=status,
                                             offset=item['fields'][field]['offset'],
                                             pointer_offsets=[item['fields'][field]['pointer_offset']],
                                             availability_status=item['availability_status']))
        ready_fields.extend(dict(item, source=item['_translation_source']) for item in manual['documents'] + manual['inventory_ui']
                            if item['meaning_status'].startswith('meaning_checked'))
        extra_outputs.append(('prepared_item_fields', ready_fields))
    if 'item_events_source' in manifest:
        from check_banquet_item_events import verify
        path = ROOT / manifest['item_events_source']
        records, strings, menus = verify(path)
        events = json.loads(path.read_text(encoding='utf-8'))
        cross_variants = []
        for event in events['entries']:
            for mes in shared_prepared.get((event['source_file'], event['offset']), []):
                if normalized(event['target_en']) != normalized(mes['target_en']):
                    cross_variants.append(dict(event=event['key'], mes=mes['id'],
                                               event_target=event['target_en'], mes_target=mes['target_en']))
        report['item_events'] = dict(records=records, unique_source_strings=strings,
                                     confirmed_two_option_calls=menus,
                                     prepared_records=sum(e.get('meaning_status', '').startswith('meaning_checked') for e in events['entries']),
                                     shared_mes_variants=cross_variants,
                                     included_in_current_spec=0, runtime_verified=False)
        extra_outputs.append(('prepared_item_events', [dict(e, source=manifest['item_events_source']) for e in events['entries']
                                                      if e.get('meaning_status', '').startswith('meaning_checked')]))
    if 'inventory_messages_source' in manifest:
        from check_inventory_messages import source_data as inventory_source_data, verify as verify_inventory
        inventory = read_json(manifest['inventory_messages_source'])
        result = verify_inventory(inventory, *inventory_source_data())
        approved = [e for e in inventory['entries'] if e['meaning_status'].startswith('meaning_checked')]
        report['inventory_messages'] = dict(result, prepared_records=len(approved),
                                            pending_records=[e['key'] for e in inventory['entries'] if e not in approved],
                                            included_in_current_spec=0, runtime_verified=False)
        report['source_hashes']['jp/SLPS_256.06'] = inventory['source_sha256']
        report['source_hashes']['undub/SLUS_215.01'] = inventory['source_en_sha256']
        extra_outputs.append(('prepared_inventory_messages', [dict(e, source=manifest['inventory_messages_source']) for e in approved]))
    if manifest.get('unmarked_sources'):
        from check_unmarked_text import source_data as unmarked_source_data, verify as verify_unmarked, menu_coverage, approved
        checked = verify_unmarked([(path, read_json(path)) for path in manifest['unmarked_sources']], unmarked_source_data())
        menus = menu_coverage(checked['rows'])
        if menus['missing_options']:
            raise ValueError('A scoped choice menu has missing record membership')
        report['unmarked_text'] = {key: value for key, value in checked.items() if key != 'rows'}
        report['choice_menus'] = {key: value for key, value in menus.items() if key != 'files'}
        extra_outputs.append(('prepared_unmarked_text', [e for e in checked['rows'] if approved(e)]))
        extra_outputs.append(('draft_unmarked_text', [e for e in checked['rows'] if not approved(e)]))
        for row in checked['rows']:
            if approved(row) and localized_names.search(row['target_en']):
                report['localization_lint']['known_us_name_hits'].append(dict(file=row['file'], key=row['key'], hits=localized_names.findall(row['target_en'])))
    tutorial_keys = set()
    if 'area01_scope_source' in manifest:
        scope = read_json(manifest['area01_scope_source'])
        scoped = [e for group in scope['groups'] for e in group['entries']]
        all_area = {key for key in jp if key[0] == 'AREA01.BIN'}
        if {(e['file'], e['id']) for e in scoped} != all_area or len(scoped) != len(all_area):
            raise ValueError('AREA01 classification does not cover all source MES exactly once')
        for entry in scoped:
            if entry['jp'] != jp[entry['file'], entry['id']]['text']:
                raise ValueError('AREA01 classification source text differs')
            if entry['classification'] == 'tutorial_text_supported':
                tutorial_keys.add((entry['file'], entry['id']))
        story_keys = all_area - tutorial_keys
        if not story_keys <= set(prepared):
            raise ValueError('AREA01 story-candidate MES have not all passed meaning review')
        report['area01_classification'] = dict(source_mes=len(all_area), prepared_story_candidates=len(story_keys),
                                              deferred_tutorial_mes=len(tutorial_keys), runtime_verified=False,
                                              note='Resource/text classification is not execution proof or a chapter boundary.')
    if (ROOT / 'analysis/chapter1/unmarked_coverage.json').exists():
        unmarked = read_json('analysis/chapter1/unmarked_coverage.json')
        processed = {e['key'] for e in checked['rows']} if manifest.get('unmarked_sources') else set()
        queue_rows = read_json('analysis/chapter1/unmarked_worklist.json')
        report['unmarked_text_queue'] = dict(candidate_records=unmarked['records'], by_file=unmarked['by_file'],
                                              remaining_core_records=sum(e['key'] not in processed for e in queue_rows),
                                              note='Structural core queue excludes the 65 earlier item-event records. AREA01 has separate classified scope.')
    if write:
        output = ROOT / 'analysis/chapter1'
        output.mkdir(parents=True, exist_ok=True)
        missing = [dict(file=r['file'], id=r['id'], jp=r['text'], jp_text_offset=r['text_offset'],
                        source_en=us.get((r['file'], r['id']), {}).get('text'),
                        status='deferred_tutorial' if (r['file'], r['id']) in tutorial_keys else 'draft' if (r['file'], r['id']) in drafts else 'unprepared_or_pending')
                   for r in jp_rows if r['file'] in files and (r['file'], r['id']) not in prepared]
        for name, data in [('coverage', report), ('prepared_mes', list(prepared.values())),
                           ('draft_mes', [e for k, e in drafts.items() if k not in prepared]),
                           ('missing_mes', missing), *extra_outputs]:
            (output / f'{name}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({key: report[key] for key in ('prepared_mes', 'draft_mes', 'included_in_current_spec', 'new_prepared_mes', 'runtime_verified')}))
    return report


if __name__ == '__main__':
    collect()
