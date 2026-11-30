"""Prepare the banquet/initial-escape record-arena candidate; no ISO writes."""
import copy
import hashlib
import json
import re
from collections import defaultdict, Counter

from compile_chapter1_preview import ROOT, candidates, read, normalized, choice_offsets
from compile_chapter1_packed import sourced_pools
from record_arena import pack_records
from text_layout import wrap_colored


def main():
    baseline = read('translation/dialogue/intro_probe.json')
    spec = copy.deepcopy(baseline)
    spec['name'] = 'banquet_initial_escape_record_arena'
    spec['scope'] = 'User-confirmed banquet and initial escape; excludes later Shinohara chapters and tutorial.'
    base_by_key = {(e['file'], e['id']): e for e in [*baseline['entries'], *baseline.get('executable_entries', [])]}
    by_file, known, rejected = defaultdict(dict), defaultdict(dict), []
    choices = choice_offsets()
    for row in candidates(read('translation/chapter1/manifest.json')):
        file, offset = row['file'], row['offset']
        known[file][offset] = row['jp'].encode('cp932')
        if (file, row['id']) in base_by_key:
            continue
        if not row.get('meaning_status', '').startswith('meaning_checked'):
            rejected.append(dict(file=file, id=row['id'], reason='meaning_not_checked'))
            continue
        choice = (file, offset) in choices
        width, lines = (39, 3) if choice else (26, 1) if row['category'] == 'item_name' else (32, 3) if row['category'] in ('item_description', 'inventory_ui') else (39, 4)
        try:
            laid_out = wrap_colored(normalized(row['target_en']), width, lines)
        except ValueError as error:
            rejected.append(dict(file=file, id=row['id'], reason=str(error), target_en=row['target_en']))
            continue
        entry = dict(file=file, id=row['id'], offset=offset, pointer_offsets=row['pointer_offsets'],
                     expected_jp=row['jp'], target_en=laid_out, kind='choice' if choice else row['category'],
                     max_line_length=width, max_lines=lines, translation_sources=[row['source']])
        key = row['id']
        if key in by_file[file] and by_file[file][key] != entry:
            raise ValueError(f'Conflicting manual source key: {file}/{key}')
        by_file[file][key] = entry
    for entry in [*baseline['entries'], *baseline.get('executable_entries', [])]:
        by_file[entry['file']][entry['id']] = entry
        known[entry['file']][entry['offset']] = entry['expected_jp'].encode('cp932')
    for row in read('analysis/text/jp_messages.json'):
        known[row['file']][row['text_offset']] = row['text'].encode('cp932')
        known[row['file']][row['id_offset']] = row['id'].encode('ascii')
    # All global definitions remain untranslated unless included in the manual
    # chapter sources, but their exact original strings may be retained/moved.
    for row in read('analysis/items/global_catalog.json')['items']:
        for field in ('name', 'description', 'model'):
            value = row['jp'][field]
            known['SLPS_256.06'][value['offset']] = bytes.fromhex(value['raw_hex'])
    manifest = read('manifests/jp.json')
    hashes = {r['path'].split('/')[-1]: r['sha256'] for r in manifest['archives']['ROOT']}
    hashes.update({r['path']: r['sha256'] for r in manifest['disc']})
    definitions, reports, failures = [], [], []
    spec['entries'], spec['executable_entries'] = [], []
    for file, rows in sorted(by_file.items()):
        selected = list(rows.values())
        elf = file == 'SLPS_256.06'
        path = ROOT / ('extracted/jp/disc' if elf else 'extracted/jp/archives/ROOT/OVERLAY/DISC') / file
        original = path.read_bytes()
        if hashlib.sha256(original).hexdigest() != hashes[file]:
            raise ValueError(f'Original source hash differs: {file}')
        if file == 'MCMENU.BIN':
            spec['entries'].extend(selected)
            continue
        for pool in [*baseline.get('string_pools', []), *baseline.get('executable_pools', [])]:
            if pool['file'] == file:
                for match in re.finditer(rb'[^\0]+', original[pool['start']:pool['end']]):
                    known[file][pool['start']+match.start()] = match.group()
        regions = sourced_pools(original, known[file], minimum_strings=1)
        # Only known text regions in the supported data section, never code.
        data_min = 0x350000 if elf else 0x40 + int.from_bytes(original[12:16], 'little')
        regions = [r for r in regions if r['start'] >= data_min]
        definition = dict(file=file, alignment=4, regions=[dict(start=r['start'], end=r['end']) for r in regions],
                          source_strings=[dict(offset=offset, raw_hex=raw.hex()) for offset, raw in sorted(known[file].items())
                                          if raw and original[offset-1] == 0 and any(r['start'] <= offset < r['end'] for r in regions)])
        try:
            _, _, report = pack_records(original, definition, selected)
        except ValueError as error:
            failures.append(dict(file=file, error=str(error), entries=len(selected)))
            continue
        definitions.append(definition)
        reports.append(dict(file=file, **report))
        spec['executable_entries' if elf else 'entries'].extend(selected)
    spec['record_arenas'] = definitions
    spec['string_pools'] = [p for p in baseline.get('string_pools', []) if p['file'] == 'MCMENU.BIN']
    spec['executable_pools'] = []
    plan = dict(iso_written=False, runtime_verified=False, reports=reports, failures=failures, rejected=rejected,
                entries=len(spec['entries'])+len(spec['executable_entries']))
    for path, data in [('translation/dialogue/chapter1_complete.json', spec), ('analysis/chapter1/complete_plan.json', plan)]:
        (ROOT/path).write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(entries=plan['entries'], reports=reports, failures=failures, rejected=dict(Counter(x['reason'] for x in rejected))),ensure_ascii=False))


if __name__ == '__main__':
    main()
