"""Prepare a broad, explicitly unverified PO playtest recipe from audited scope."""
import copy
from collections import Counter
from pathlib import Path

import en_catalog as catalog
from playtest_layout import format_text, glyph_steps, snapshot
from en_text_codec import encode_text

ROOT = catalog.ROOT
SCOPE = ROOT / 'translation/reviews/full-playtest-scope'
DOCS = ROOT / 'translation/reviews/full-playtest-documents/document_layout_candidates.json'
DECISIONS = ROOT / 'translation/reviews/full-playtest-review/inactive_alias_decisions.json'
OUTPUT = ROOT / 'translation/recipes/en_full_playtest.json'
BASELINE = ROOT / 'translation/recipes/en_before_full_playtest.json'


def preserve_automatic_cues(recipe, current, index, profiles):
    """Do not regenerate timed cues from the historical four-row baseline."""
    strict = {entry['unit']: entry for entry in current['entries']
              if entry.get('layout_mode') == 'profile'
              and profiles.get(index['units'][entry['unit']].get('profile'), {}).get('automatic_cues')}
    recipe['entries'] = [copy.deepcopy(strict.get(entry['unit'], entry)) for entry in recipe['entries']]


def choice_geometry(targets):
    if any(any(c != '\n' and not 32 <= ord(c) < 127 for c in text)
           or catalog.COMMANDS.search(text) for text in targets):
        return dict(assessed=False, reason='nonplain_or_dynamic')
    lines = [line for text in targets for line in text.split('\n')]
    units = max((len(line)//2+2*(len(line)%2) for line in lines), default=0)
    geometry = []
    for quad in (20, 22, 24):
        right = max((sum(glyph_steps(line, quad, quad)[:-1])+quad if line else 0
                     for line in lines), default=0)
        geometry.append(dict(quad=quad, viewport=units*quad, maximum_quad_right=right,
                             margin=units*quad-right))
    return dict(assessed=True, fits_estimated_templates=units <= 25 and len(lines) <= 30
                and all(row['margin'] >= 0 for row in geometry), fullcell_units=units,
                option_rows=len(lines), templates=geometry, runtime_verified=False)


def main():
    index, profiles, rows = catalog.load()
    baseline = BASELINE if BASELINE.exists() else catalog.RECIPE
    recipe = catalog.read(baseline)
    original_entries = sum(len(recipe[section]) for section in ('entries', 'executable_entries'))
    if original_entries != 2275:
        raise ValueError('Expected the independently verified 2275-entry starting recipe')
    keys = catalog.read(SCOPE / 'canonical_addition_keys.json')['keys']
    for decision in catalog.read(DECISIONS)['decisions']:
        if catalog.sha(rows[decision['canonical_unit']].msgstr.encode('utf-8')) != decision['canonical_target_SHA256']:
            raise ValueError('Alias decision is stale after PO edit')
        keys.append(decision['canonical_unit'])
    glyph_scope = ROOT / 'translation/reviews/en-button-glyphs-scope/glyph_scope.json'
    if glyph_scope.exists():
        keys += catalog.read(glyph_scope)['approved_units']
    keys = list(dict.fromkeys(keys))
    current = catalog.read(catalog.RECIPE)
    curated = {entry['unit']: entry['playtest_layout']
               for section in ('entries', 'executable_entries') for entry in current[section]
               if entry.get('playtest_layout', {}).get('basis', '').startswith('user')}
    documents = {row['unit']: row for row in catalog.read(DOCS)['documents']}
    choices = catalog.read(SCOPE / 'choice_groups.json')['groups']
    resolver = catalog.Resolver(index['source_lock'])
    active_spec, _ = catalog.compile_current(recipe_path=baseline)
    laid = {}
    pointer_keys = {}
    for section in ('entries', 'executable_entries'):
        for instruction, entry in zip(recipe[section], active_spec[section]):
            key = instruction['unit']
            laid[key] = entry['target_en']
            for pointer in entry['pointer_offsets']:
                pointer_keys[entry['file'], pointer] = key
    choice_pointers = {(group['file'], option['pointer_offset'])
                       for group in choices for option in group['options']}
    instructions = {}
    for key in keys:
        unit, text = index['units'][key], rows[key].msgstr
        if key in laid or unit.get('profile') is not None:
            raise ValueError('Unexpected existing layout in additions: ' + key)
        encode_text(text)
        _, pointers = resolver.resolve(unit['file'], unit['jp'], unit['selector'])
        if any((unit['file'], pointer) in pointer_keys for pointer in pointers):
            raise ValueError('Overlapping candidate pointer: ' + key)
        settings = dict(method='pixel_words', width_pixels=480, quad_width=24, step_x=24,
                        row_limit_estimate=4, basis='conservative pixel estimate; actual window/timing unverified')
        kind = 'message'
        if key in documents:
            doc = documents[key]
            if catalog.sha(text.encode('utf-8')) != doc['source_PO_target_sha256']:
                raise ValueError('Document PO changed after parser audit')
            settings.update(snapshot(text, doc['target_en']))
            settings.update(width_pixels=384, parser_approved_target_sha256=doc['target_sha256'],
                            parser_receipt=str(DOCS.relative_to(ROOT)), row_limit_estimate=11)
            kind = 'documents'
        elif unit['local_id'].startswith('ITEM_') and unit['local_id'].endswith('.name'):
            settings.update(method='single_line', width_pixels=133, quad_width=15, step_x=15,
                            row_limit_estimate=1, basis='known item-list label133px; other panels unverified')
            kind = 'item_name'
        elif unit['local_id'].endswith('.description'):
            kind = 'item_description'
        elif unit['local_id'].startswith('CHAR_'):
            settings.update(method='single_line', row_limit_estimate=1)
            kind = 'runtime_character_name'
        elif unit['file'] == 'IMENU.BIN':
            settings.update(width_pixels=372, row_limit_estimate=2,
                            basis='conservative full-quad estimate within existing384px authoring budget')
            kind = 'inventory_ui'
        elif unit['file'] == 'MCMENU.BIN':
            settings.update(width_pixels=408, basis='memory-card34-column authoring budget with pixel estimate')
            kind = 'memory_card_message'
        elif any((unit['file'], pointer) in choice_pointers for pointer in pointers):
            kind = 'choice'
            settings['row_limit_estimate'] = 3
        if key in curated:
            settings = copy.deepcopy(curated[key])
        target, assessment = format_text(text, settings)
        instruction = dict(unit=key, file=unit['file'], id=unit['local_id'],
                           selector=copy.deepcopy(unit['selector']), kind=kind,
                           layout_mode='playtest_unverified', playtest_layout=settings,
                           translation_sources=['translation/catalogs/en/'+unit['catalog']])
        instructions[key] = instruction
        laid[key] = target
        for pointer in pointers:
            pointer_keys[unit['file'], pointer] = key
    # Find a short anchor row whose trailing spaces enlarge the native viewport
    # while every option, including shared consumers, still fits the model.
    padding = []
    for group in choices:
        group_keys = [pointer_keys.get((group['file'], option['pointer_offset'])) for option in group['options']]
        if any(key is None for key in group_keys):
            continue
        current = choice_geometry([laid[key] for key in group_keys])
        if not current.get('assessed') or current['fits_estimated_templates']:
            continue
        best = None
        for key in group_keys:
            if key not in instructions:
                continue
            original_lines = laid[key].split('\n')
            for row_index, line in enumerate(original_lines):
                for length in range(len(line)+1, 51):
                    trial_lines = original_lines.copy()
                    trial_lines[row_index] = line + ' '*(length-len(line))
                    trial = '\n'.join(trial_lines)
                    assessment = choice_geometry([trial if other == key else laid[other] for other in group_keys])
                    if assessment.get('fits_estimated_templates'):
                        score = length-len(line)
                        if best is None or score < best[0]:
                            best = score, key, trial
                        break
        if best:
            _, key, target = best
            laid[key] = target
            settings = instructions[key]['playtest_layout']
            settings.update(snapshot(rows[key].msgstr, target))
            padding.append(dict(group=group['group_id'], unit=key, added_spaces=best[0]))
    assessments = []
    for group in choices:
        group_keys = [pointer_keys.get((group['file'], option['pointer_offset'])) for option in group['options']]
        assessment = choice_geometry([laid[key] for key in group_keys]) if all(group_keys) else dict(assessed=False, reason='untranslated_option')
        assessments.append(dict(group=group['group_id'], keys=group_keys, **assessment))
    for key, instruction in instructions.items():
        section = 'executable_entries' if instruction['file'] == 'SLPS_256.06' else 'entries'
        recipe[section].append(instruction)
    # Preserve the strict timed-report profile when regenerating from the
    # historical 2275-entry baseline, whose four-row layouts caused issue #2.
    preserve_automatic_cues(recipe, current, index, profiles)
    recipe.update(name='english_full_prepared_PO_playtest', allow_unverified_layout=True,
                  scope='All structurally compatible prepared PO fields, including native button glyphs; experimental pixel layout, runtime/timing unverified.')
    for patch in ('warm_menu_patch', 'title_card_patch'):
        if current.get(patch):
            recipe[patch] = current[patch]
    catalog.dump(OUTPUT, recipe)
    assessment_report = dict(original_entries=original_entries, additions=len(keys),
                             total_entries=original_entries+len(keys),
                             kinds=dict(Counter(row['kind'] for row in instructions.values())),
                             padded_rows=padding, choice_groups=assessments,
                             source_scope=str(SCOPE.relative_to(ROOT)), runtime_verified=False)
    catalog.dump(ROOT / 'translation/reviews/full_playtest_layout.json', assessment_report)
    print({key: value for key, value in assessment_report.items() if key not in ('padded_rows', 'choice_groups')})


if __name__ == '__main__':
    main()
