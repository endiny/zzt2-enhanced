"""Compile the selected initial chapter into a resident text-bank spec."""
import copy
import json
import re
from collections import defaultdict, Counter

from compile_chapter1_preview import ROOT, candidates, read, normalized, choice_offsets
from text_layout import color_visible_length
from imenu_text_layout import wrap_imenu

DYNAMIC = re.compile(r'\[(?:PIL,\d+|PIF,\d+|PL|NP,\d+|BITEM|V\d+)\]')


def measured(text):
    def reserve(match):
        return 'x' * (26 if match[0] == '[BITEM]' else 8 if match[0].startswith('[V') else 20)
    return color_visible_length(DYNAMIC.sub(reserve, text))


def wrap_bank(text, width, max_rows, paragraphs=False):
    output = []
    for paragraph in text.split('\n') if paragraphs else [normalized(text)]:
        if not paragraph.strip():
            output.append('')
            continue
        current = ''
        for token in paragraph.split():
            if measured(token) > width:
                raise ValueError('unbreakable_word_exceeds_profile')
            proposed = current + (' ' if current else '') + token
            if current and measured(proposed) > width:
                output.append(current)
                current = token
            else:
                current = proposed
        if current:
            output.append(current)
    if len(output) > max_rows:
        raise ValueError('needs_more_visible_rows')
    result = '\n'.join(output)
    if normalized(result) != normalized(text):
        raise ValueError('Wrapping changed translation or commands')
    return result


def compile_bank():
    baseline = read('translation/dialogue/intro_probe.json')
    spec = copy.deepcopy(baseline)
    spec['imenu_spacing_patch']='scaled_v2'
    spec['inventory_color_scroll_patch']='palette_rows_v1'
    spec['inventory_buttons_patch']='us_payloads_v1'
    spec['map_graphics_patch']='native_map_v1'
    spec['opening_titles_patch']='fontall_v1'
    spec['name'] = 'banquet_initial_escape_resident_english'
    spec['scope'] = 'User confirmed: banquet and initial escape, excluding later Shinohara route and training area.'
    fixed = {(e['file'], e['id']):e for e in [*baseline['entries'], *baseline.get('executable_entries', [])]}
    groups, skipped, profiles = defaultdict(dict), [], Counter()
    choices = choice_offsets()
    for row in candidates(read('translation/chapter1/manifest.json')):
        key = row['file'], row['id']
        if key in fixed:
            continue
        if not row.get('meaning_status', '').startswith('meaning_checked'):
            skipped.append(dict(file=row['file'], id=row['id'], reason='meaning_not_checked', source=row['source']))
            continue
        category = 'choice' if (row['file'], row['offset']) in choices else row['category']
        width, lines = (39, 3) if category=='choice' else (32, 1) if category=='item_name' else (32, 5) if category in ('item_description', 'inventory_ui') else (39, 256) if category=='documents' else (39, 4)
        if row['file']=='IMENU.BIN':
            lines=2
        try:
            laid_out = (wrap_imenu(row['target_en'], rows=lines)
                        if row['file']=='IMENU.BIN' and spec.get('imenu_spacing_patch') in ('native24_v1','scaled_v2')
                        else wrap_bank(row['target_en'], width, lines, paragraphs=category=='documents'))
        except ValueError as error:
            skipped.append(dict(file=row['file'], id=row['id'], reason=str(error), source=row['source'], target_en=row['target_en']))
            continue
        entry = dict(file=row['file'], id=row['id'], offset=row['offset'], pointer_offsets=row['pointer_offsets'],
                     expected_jp=row['jp'], target_en=laid_out, kind=category, max_line_length=width,
                     max_lines=lines, translation_sources=[row['source']])
        if row['id'] in groups[row['file']] and groups[row['file']][row['id']] != entry:
            raise ValueError(f'Duplicate inconsistent key: {key}')
        groups[row['file']][row['id']] = entry
        profiles[category] += 1
    for key, entry in fixed.items():
        groups[key[0]][key[1]] = entry
    spec['entries'] = [e for file, rows in sorted(groups.items()) if file!='SLPS_256.06' for e in rows.values()]
    spec['executable_entries'] = list(groups['SLPS_256.06'].values())
    spec['executable_entries'].extend(read('translation/chapter1/runtime_names.json')['entries'])
    spec['executable_entries'].extend(read('translation/ui/map_strings.json')['entries'])
    name_probe = read('translation/chapter1/name_probe.json')
    spec['player_name_patch'] = name_probe['player_name_patch']
    spec['entries'].extend(name_probe['entries'])
    spec.pop('string_pools', None)
    spec.pop('executable_pools', None)
    spec['strategy'] = 'resident_english_bank_v1'
    plan = dict(entries=len(spec['entries'])+len(spec['executable_entries']), skipped=skipped, profiles=dict(profiles),
                iso_written=False, runtime_verified=False)
    for path, value in [('translation/dialogue/chapter1_bank.json',spec),('analysis/chapter1/bank_plan.json',plan)]:
        (ROOT/path).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(plan,ensure_ascii=False))
    return spec


if __name__ == '__main__':
    compile_bank()
