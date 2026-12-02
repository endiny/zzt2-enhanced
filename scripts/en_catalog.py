"""EN PO catalogs, generated source bindings and reproducible current-build recipe.

Migration is explicit and refuses to overwrite catalogs. Normal commands never
need build/ as input and never write an ISO. Original JSON cards remain evidence.
"""
import argparse
import copy
import hashlib
import json
import re
import struct
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/python'))
try:
    import polib
except ImportError:
    raise SystemExit('Install dependencies: python -m pip install -r requirements-translation.txt')
from compile_chapter1_bank import wrap_bank, measured
from imenu_text_layout import wrap_imenu, advances
from check_segment_sources import COMMANDS, SOURCE_GLYPHS
from find_text import messages
from en_text_codec import encode_text, GLYPHS as EN_GLYPHS

CATALOGS = ROOT / 'translation/catalogs/en'
INDEX = ROOT / 'translation/bindings/en_catalog.json'
PROFILES = ROOT / 'translation/layout/en_profiles.json'
RECIPE = ROOT / 'translation/recipes/en_current.json'
FROZEN = ROOT / 'translation/bindings/en_frozen_layouts.json'
OUTPUT = ROOT / 'build/en_catalog'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def normalized(text):
    return ' '.join(text.split())


def canonical_sha(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def instruction_sha(instruction):
    return canonical_sha({k: v for k, v in instruction.items() if k != 'layout_mode'})


def profile_sha(unit, profiles):
    return canonical_sha(dict(id=unit.get('profile'), limits=profiles.get(unit.get('profile'))))


def freeze_layouts(recipe, index, profiles, path):
    """Explicit one-time migration snapshot; compile/sync never refresh this guard."""
    path = Path(path)
    if path.exists():
        raise ValueError('Frozen layout snapshot exists; refusing to overwrite')
    units = {}
    for section in ('entries', 'executable_entries'):
        for instruction in recipe[section]:
            key = instruction['unit']
            guard = dict(instruction_sha256=instruction_sha(instruction),
                         profile_sha256=profile_sha(index['units'][key], profiles))
            if key in units and units[key] != guard:
                raise ValueError('One frozen unit has incompatible instructions: ' + key)
            units[key] = guard
    dump(path, dict(schema_version=1, purpose='Immutable layout allowlist for the verified pre-integration recipe; no target text or source offsets.',
                    units=units))


def inside(base, relative):
    result = (base / relative).resolve()
    if result == base.resolve() or not result.is_relative_to(base.resolve()):
        raise ValueError('Unsafe relative path: ' + relative)
    return result


def records(card):
    """Only authoritative translation fields, not copied context/evidence targets."""
    for section in ('entries', 'executable_entries', 'items', 'documents', 'inventory_ui'):
        values = card.get(section, [])
        if not isinstance(values, list):
            continue
        for i, row in enumerate(values):
            if not isinstance(row, dict):
                continue
            yield row, card, [section, i]
    for i, group in enumerate(card.get('groups', [])):
        for j, row in enumerate(group.get('entries', [])):
            yield row, dict(card, **{k: v for k, v in group.items() if k != 'entries'}), ['groups', i, 'entries', j]


def source_files():
    paths = {'translation/dialogue/intro_probe.json', 'translation/chapter1/runtime_names.json',
             'translation/chapter1/name_probe.json', 'translation/ui/map_strings.json',
             'translation/segments/S02/common-dependencies.json'}
    paths.update(str(path.relative_to(ROOT)).replace('\\', '/') for path in (ROOT / 'translation/scenes').glob('*.json'))
    fields = ('scene_sources', 'unmarked_sources', 'item_source', 'item_events_source',
        'inventory_messages_source', 'additional_item_sources', 'source', 'global_dependency_source')
    manifests = [ROOT / 'translation/chapter1/manifest.json', *sorted((ROOT / 'translation/segments').glob('*/manifest.json'))]
    for manifest in manifests:
        data = read(manifest)
        for field in fields:
            value = data.get(field, [])
            for name in [value] if isinstance(value, str) else value:
                if isinstance(name, str) and name.startswith('translation/') and (ROOT / name).is_file():
                    paths.add(name)
    return sorted(paths)


def record_fields(card):
    for row, context, path in records(card):
        if 'target_en' not in row:
            continue
        target = row['target_en']
        for field, text in target.items() if isinstance(target, dict) else [(None, target)]:
            if not isinstance(text, str):
                raise ValueError('Unsupported target field')
            local_id = row.get('id', row.get('key'))
            if not local_id and 'index' in row:
                local_id = 'TABLE_INDEX_' + str(row['index'])
            if not local_id:
                raise ValueError('Translation record lacks a stable key')
            source = row.get('jp_record', {})
            jp = row.get('expected_jp', row.get('jp', source.get(field, source.get('text'))))
            if isinstance(jp, dict):
                jp = jp.get(field, jp.get('text')) if field else jp.get('text')
                if isinstance(jp, dict):
                    jp = jp.get('text')
            if not isinstance(jp, str):
                raise ValueError('Missing JP original: ' + local_id)
            file = row.get('file', row.get('source_file', source.get('file', source.get('source_file', context.get('source_file')))))
            if not file and row.get('source_path'):
                file = Path(row['source_path']).name
            pointer = row.get('pointer_offsets', [])
            if not pointer and row.get('pointer_offset') is not None:
                pointer = [row['pointer_offset']]
            if field:
                binding = row.get('fields', {}).get(field, source.get(field, row.get('jp', {}).get(field, {})))
                if isinstance(binding, dict) and 'pointer_offset' in binding:
                    pointer = [binding['pointer_offset']]
            elif source.get('text_pointer_offset') is not None:
                pointer = [source['text_pointer_offset']]
            elif isinstance(row.get('jp'), dict) and 'pointer_offset' in row['jp']:
                pointer = [row['jp']['pointer_offset']]
            if not file and pointer:
                file = 'SLPS_256.06'
            yield dict(id=local_id + ('.' + field if field else ''), file=file, jp=jp,
                target=text, pointers=pointer, path=path + ['target_en'] + ([field] if field else []),
                row=row, context=context)


class Resolver:
    """Read original source structures; cache only within this invocation."""
    def __init__(self, source_lock):
        self.lock = source_lock
        self.raw = {}
        self.indices = {}
        self.mes = {}

    def data(self, file):
        if file not in self.raw:
            source = self.lock[file]
            path = inside(ROOT / 'extracted/jp', source['path'])
            data = path.read_bytes()
            if sha(data) != source['sha256']:
                raise ValueError('Original file SHA differs: ' + file)
            self.raw[file] = data
        return self.raw[file]

    def fields(self, file):
        if file not in self.indices:
            data = self.data(file)
            elf = file == 'SLPS_256.06'
            delta = 0xfef80 if elf else struct.unpack_from('<I', data, 8)[0]
            start = 0x2c0000 if elf else 0x40 + struct.unpack_from('<I', data, 12)[0]
            result = defaultdict(list)
            strings = {}
            for at in range((start + 3) // 4 * 4, len(data) - 3, 4):
                offset = struct.unpack_from('<I', data, at)[0] - delta
                if not 0 <= offset < len(data):
                    continue
                if offset not in strings:
                    end = data.find(b'\0', offset)
                    strings[offset] = data[offset:end] if 0 <= end - offset <= 16384 else None
                raw = strings[offset]
                if raw is not None:
                    result[raw].append((at, offset))
            self.indices[file] = result
        return self.indices[file]

    def selector(self, file, jp, pointers, local_id):
        pairs = self.fields(file).get(jp.encode('cp932'), [])
        positions = {at: index for index, (at, _) in enumerate(pairs)}
        if any(at not in positions for at in pointers):
            raise ValueError('Original pointer/text not found: ' + file + '/' + local_id)
        if local_id.startswith('MES_'):
            if file not in self.mes:
                rows, _ = messages(inside(ROOT / 'extracted/jp', self.lock[file]['path']))
                self.mes[file] = defaultdict(list)
                for row in rows:
                    self.mes[file][row['id']].append(row)
            matches = [r for r in self.mes[file][local_id] if r['text'] == jp]
            if len(matches) == 1 and [matches[0]['text_pointer_offset']] == pointers:
                return dict(kind='mes_id', id=local_id)
        # Explicit ordinal among real pointer fields for this exact JP byte string.
        # It is generated from reviewed pointers once, then guarded by source SHA.
        return dict(kind='jp_pointer_occurrences', occurrences=[positions[p] for p in pointers],
                    source_version_locked=True)

    def resolve(self, file, jp, selector):
        self.data(file)
        if selector['kind'] == 'mes_id':
            if file not in self.mes:
                rows, _ = messages(inside(ROOT / 'extracted/jp', self.lock[file]['path']))
                self.mes[file] = defaultdict(list)
                for row in rows:
                    self.mes[file][row['id']].append(row)
            rows = [r for r in self.mes[file][selector['id']] if r['text'] == jp]
            if len(rows) != 1:
                raise ValueError('Ambiguous/missing MES-ID: ' + selector['id'])
            return rows[0]['text_offset'], [rows[0]['text_pointer_offset']]
        if selector['kind'] != 'jp_pointer_occurrences':
            raise ValueError('Unknown selector')
        pairs = self.fields(file).get(jp.encode('cp932'), [])
        selected = [pairs[i] for i in selector['occurrences']]
        if not selected or len({offset for _, offset in selected}) != 1:
            raise ValueError('Ambiguous selected source string: ' + file)
        return selected[0][1], [at for at, _ in selected]


def source_lock():
    manifest = read(ROOT / 'manifests/jp.json')
    result = {row['path']: dict(path='disc/' + row['path'], sha256=row['sha256'])
              for row in manifest['disc'] if row['path'] == 'SLPS_256.06'}
    for row in manifest['archives']['ROOT']:
        if row['path'].endswith('.BIN'):
            name = Path(row['path']).name
            if name in result:
                raise ValueError('Ambiguous source filename: ' + name)
            result[name] = dict(path='archives/ROOT/' + row['path'], sha256=row['sha256'])
    return result


def stamp(index, profiles, catalog):
    units = {key: dict(jp=u['jp'], profile=u.get('profile'),
        limits=profiles[u['profile']] if u.get('profile') else None)
        for key, u in index['units'].items() if u['catalog'] == catalog}
    return sha(json.dumps(units, sort_keys=True, ensure_ascii=False).encode('utf-8'))


def generated_comment(key, unit, profiles):
    profile = profiles.get(unit.get('profile'), {})
    return '\n'.join([f'game-id: {key}', f"game-profile: {unit.get('profile') or 'unknown; integration requires research'}",
        f"game-budget: columns={profile.get('columns')}; rows={profile.get('rows')}; basis={profile.get('basis', 'unknown')}"])


def migrate(baseline_path):
    if CATALOGS.exists() or INDEX.exists() or RECIPE.exists():
        raise ValueError('Migration already exists; refusing to overwrite translator work')
    source_lock_data = source_lock()
    resolver = Resolver(source_lock_data)
    index = dict(schema_version=1, language='en', source_language='ja', sources={}, units={},
        source_lock=source_lock_data, unresolved_binding_units=[])
    catalogs, profiles = {}, {}
    matching = defaultdict(list)
    for name in source_files():
        card = read(ROOT / name)
        index['sources'][name] = sha((ROOT / name).read_bytes())
        for field in record_fields(card):
            if not field['pointers'] and field['file'] in source_lock_data and field['id'].startswith('MES_'):
                _, field['pointers'] = resolver.resolve(field['file'], field['jp'], dict(kind='mes_id', id=field['id']))
            if not field['pointers'] and field['file'] in source_lock_data and field['row'].get('offset') is not None:
                hint = field['row']['offset']
                hint = int(hint, 0) if isinstance(hint, str) else hint
                field['pointers'] = [at for at, offset in resolver.fields(field['file']).get(field['jp'].encode('cp932'), []) if offset == hint]
            key = name.removeprefix('translation/').removesuffix('.json') + '::' + field['id']
            if key in index['units']:
                raise ValueError('Duplicate translation key: ' + key)
            catalog = str(Path(name).relative_to('translation').with_suffix('.po')).replace('\\', '/')
            row, context = field['row'], field['context']
            unit = dict(source=name, path=field['path'], catalog=catalog, file=field['file'],
                local_id=field['id'], jp=field['jp'], original_target_sha256=sha(field['target'].encode('utf-8')),
                original_status=row.get('meaning_status', row.get('status', context.get('status', 'unspecified'))),
                runtime_verified=False)
            if field['file'] in source_lock_data and field['pointers']:
                unit['selector'] = resolver.selector(field['file'], field['jp'], field['pointers'], field['id'])
            else:
                index['unresolved_binding_units'].append(key)
            index['units'][key] = unit
            matching[field['file'], field['jp'], tuple(field['pointers'])].append((key, field['target']))
            notes = [f"Original source status: {unit['original_status']}; consult independent review/checkpoint separately.",
                'Catalog order is not proven execution order. Runtime not inferred from source review.']
            for obj in (context, row):
                for prop in ('context', 'context_note', 'speaker_status', 'source_en', 'reason', 'questions', 'open_checks'):
                    if obj.get(prop):
                        notes.append(prop + ': ' + json.dumps(obj[prop], ensure_ascii=False))
            po = catalogs.setdefault(catalog, polib.POFile(wrapwidth=100))
            po.append(polib.POEntry(msgctxt=key, msgid=field['jp'], msgstr=field['target'], comment='\n'.join(notes)))
    baseline = read(baseline_path)
    recipe = {k: copy.deepcopy(v) for k, v in baseline.items() if k not in ('entries', 'executable_entries')}
    recipe.update(entries=[], executable_entries=[])
    for section in ('entries', 'executable_entries'):
        for e in baseline[section]:
            match = matching[e['file'], e['expected_jp'], tuple(e['pointer_offsets'])]
            candidates = [(key, text) for key, text in match if normalized(text) == normalized(e['target_en'])]
            if candidates:
                key, text = sorted(candidates, key=lambda pair: (index['units'][pair[0]]['source'] not in e.get('translation_sources', []), pair[0]))[0]
            else:
                key = 'current_build::' + e['file'] + '/' + e['id']
                text = e['target_en']
                unit = dict(source=None, path=None, catalog='current_build.po', file=e['file'],
                    local_id=e['id'], jp=e['expected_jp'], original_target_sha256=sha(text.encode('utf-8')),
                    original_status='preserved_active_build', runtime_verified=False,
                    selector=resolver.selector(e['file'], e['expected_jp'], e['pointer_offsets'], e['id']))
                index['units'][key] = unit
                catalogs.setdefault('current_build.po', polib.POFile()).append(polib.POEntry(
                    msgctxt=key, msgid=e['expected_jp'], msgstr=text,
                    comment='Current-build wording retained; no matching manual target; explicit migration exception.'))
            unit = index['units'][key]
            profile_id = f"{e.get('kind', 'text')}_{e.get('max_line_length')}_{e.get('max_lines')}_{e['file'] == 'IMENU.BIN'}"
            profile = dict(columns=e.get('max_line_length'), rows=e.get('max_lines'),
                basis='existing_authoring_budget_not_proven_runtime_limit', imenu=e['file'] == 'IMENU.BIN')
            profiles[profile_id] = profile
            if unit.get('profile') not in (None, profile_id):
                raise ValueError('One source unit has incompatible active profiles: ' + key)
            unit['profile'] = profile_id
            entry = {k: copy.deepcopy(v) for k, v in e.items() if k not in ('target_en', 'offset', 'pointer_offsets', 'expected_jp')}
            # Store whitespace only, never a second editable copy of the target.
            entry.update(unit=key, selector=resolver.selector(e['file'], e['expected_jp'], e['pointer_offsets'], e['id']),
                initial_normalized_sha256=sha(normalized(e['target_en']).encode('utf-8')),
                initial_whitespace=re.findall(r'\s+', e['target_en']),
                leading_whitespace=bool(e['target_en'] and e['target_en'][0].isspace()),
                trailing_whitespace=bool(e['target_en'] and e['target_en'][-1].isspace()))
            recipe[section].append(entry)
    for name, po in catalogs.items():
        po.metadata = {'Project-Id-Version': 'ZZT2 English translation', 'Language': 'en',
            'Content-Type': 'text/plain; charset=UTF-8', 'Content-Transfer-Encoding': '8bit',
            'MIME-Version': '1.0', 'X-Source-Language': 'ja',
            'X-Game-Metadata-SHA256': stamp(index, profiles, name)}
        for row in po:
            unit = index['units'][row.msgctxt]
            row.comment = generated_comment(row.msgctxt, unit, profiles) + '\n' + row.comment
            profile = profiles.get(unit.get('profile'), {})
            if profile.get('rows'):
                row.flags.append('max-lines:' + str(profile['rows']))
            if profile.get('rows') == 1 and not COMMANDS.search(row.msgid):
                row.flags.append('max-length:' + str(profile['columns']))
    dump(INDEX, index)
    dump(PROFILES, profiles)
    dump(RECIPE, recipe)
    freeze_layouts(recipe, index, profiles, FROZEN)
    for name, po in catalogs.items():
        path = inside(CATALOGS, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        po.save(str(path))
    return dict(units=len(index['units']), catalogs=len(catalogs), source_cards=len(index['sources']),
        unresolved_bindings=len(index['unresolved_binding_units']), active_entries=len(recipe['entries'])+len(recipe['executable_entries']))


def load(catalogs=CATALOGS, verify_metadata=True):
    index, profiles = read(INDEX), read(PROFILES)
    expected = {u['catalog'] for u in index['units'].values()}
    actual = {str(p.relative_to(catalogs)).replace('\\', '/') for p in catalogs.rglob('*.po')}
    if actual != expected:
        raise ValueError('Catalog set differs: ' + str(actual ^ expected))
    result = {}
    for name in sorted(expected):
        po = polib.pofile(str(inside(catalogs, name)), encoding='utf-8')
        if po.metadata.get('Language') != 'en':
            raise ValueError('Wrong language: ' + name)
        if verify_metadata and po.metadata.get('X-Game-Metadata-SHA256') != stamp(index, profiles, name):
            raise ValueError('Stale metadata; run sync-metadata: ' + name)
        for row in po:
            key = row.msgctxt
            if key in result or key not in index['units'] or index['units'][key]['catalog'] != name:
                raise ValueError('Unknown/duplicate/moved ID: ' + str(key))
            if row.obsolete or row.msgid_plural or row.msgstr_plural:
                raise ValueError('Unsupported obsolete/plural unit: ' + key)
            if row.msgid != index['units'][key]['jp']:
                raise ValueError('JP original changed: ' + key)
            result[key] = row
    if set(result) != set(index['units']):
        raise ValueError('Missing translation units')
    return index, profiles, result


def validate(catalogs=CATALOGS, resolve=False):
    index, profiles, rows = load(catalogs)
    for name, expected in index['sources'].items():
        path = ROOT / name
        if path.exists() and sha(path.read_bytes()) != expected:
            raise ValueError('Legacy source evidence changed; edit PO or explicitly rebase: ' + name)
    changed, fuzzy, encoding, command_exceptions = [], [], [], []
    resolver = Resolver(index['source_lock']) if resolve else None
    for key, row in rows.items():
        unit = index['units'][key]
        modified = sha(row.msgstr.encode('utf-8')) != unit['original_target_sha256']
        if modified:
            changed.append(key)
        if 'fuzzy' in row.flags:
            fuzzy.append(key)
        if (not row.msgstr.strip() and row.msgid.strip()) or any(ord(c) < 32 and c != '\n' for c in row.msgstr) or '\x7f' in row.msgstr:
            raise ValueError('Empty/invalid control bytes: ' + key)
        if COMMANDS.findall(row.msgid) != COMMANDS.findall(row.msgstr):
            if modified:
                raise ValueError('Commands/placeholders changed: ' + key)
            command_exceptions.append(key)
        unsupported = set(c for c in row.msgstr if not c.isascii())
        if unsupported:
            if modified and not unsupported <= SOURCE_GLYPHS | EN_GLYPHS:
                raise ValueError('Unsupported target glyph: ' + key)
            if unsupported - EN_GLYPHS:
                encoding.append(key)
        if resolver and unit.get('selector'):
            resolver.resolve(unit['file'], unit['jp'], unit['selector'])
        if resolver and unit.get('graphics_binding'):
            validate_graphic_binding(unit)
    return dict(units=len(rows), catalogs=len({u['catalog'] for u in index['units'].values()}),
        changed=changed, fuzzy=fuzzy, encoding_blockers=encoding, historical_command_exceptions=command_exceptions,
        unresolved_bindings=index['unresolved_binding_units'], bindings_resolved=resolve,
        source_cards=len(index['sources']), graphic_units=sum(bool(u.get('graphics_binding')) for u in index['units'].values()),
        runtime_verified=False, iso_written=False)


def validate_graphic_binding(unit):
    """Image-transcribed JP is reviewed visually; source rasters are byte-locked."""
    from extract import archive_entries
    for binding in unit['graphics_binding']:
        path = inside(ROOT / 'extracted/jp/archives/ROOT', binding['archive'])
        raw = path.read_bytes()
        if sha(raw) != binding['archive_sha256']:
            raise ValueError('Graphic source archive changed')
        member = next(row for row in archive_entries(path, path) if row['path'] == binding['member'])
        data = raw[member['offset']:member['offset']+member['size']]
        if sha(data) != binding['member_sha256']:
            raise ValueError('Graphic source member changed')


def compile_current(catalogs=CATALOGS, recipe_path=None):
    index, profiles, rows = load(catalogs)
    resolver = Resolver(index['source_lock'])
    recipe = read(recipe_path or RECIPE)
    frozen = read(FROZEN)['units']
    result = {k: copy.deepcopy(v) for k, v in recipe.items() if k not in ('entries', 'executable_entries')}
    result.update(entries=[], executable_entries=[])
    changed, profiled = [], []
    active_keys = {entry['unit'] for section in ('entries', 'executable_entries') for entry in recipe[section]}
    for key in active_keys:
        profile = profiles.get(index['units'][key].get('profile'), {})
        if not set(profile.get('approved_targets_sha256', {})) <= active_keys:
            raise ValueError('Layout evidence requires the complete unit group: ' + key)
        for setting, expected in profile.get('required_recipe_settings', {}).items():
            if recipe.get(setting) != expected:
                raise ValueError('Layout evidence requires recipe setting ' + setting + ': ' + key)
    for section in ('entries', 'executable_entries'):
        for instruction in recipe[section]:
            key = instruction['unit']; row = rows[key]; unit = index['units'][key]
            if unit.get('graphics_binding'):
                raise ValueError('Graphic PO unit requires texture renderer, not text bank: ' + key)
            if instruction['file'] != unit['file'] or instruction['selector'] != unit['selector']:
                raise ValueError('Recipe locator differs from its catalog unit: ' + key)
            if 'fuzzy' in row.flags:
                raise ValueError('Active unit needs review: ' + key)
            text = row.msgstr
            encode_text(text)
            if any(text.count(glyph) > row.msgid.count(glyph) for glyph in set(text) & EN_GLYPHS):
                raise ValueError('EN glyph is not present in the original source: ' + key)
            if COMMANDS.findall(text) != COMMANDS.findall(row.msgid):
                raise ValueError('Commands/placeholders changed: ' + key)
            profile = profiles.get(unit.get('profile'))
            mode = instruction.get('layout_mode', 'frozen_baseline')
            if mode == 'playtest_unverified':
                if recipe.get('allow_unverified_layout') is not True:
                    raise ValueError('Experimental layout requires explicit recipe opt-in: ' + key)
                if key in frozen or profile is not None:
                    raise ValueError('Experimental mode cannot replace an existing strict layout: ' + key)
                from playtest_layout import format_text
                laid, assessment = format_text(text, instruction['playtest_layout'])
                offset, pointers = resolver.resolve(instruction['file'], row.msgid, instruction['selector'])
                entry = {k: copy.deepcopy(v) for k, v in instruction.items() if k not in
                         ('unit', 'selector', 'layout_mode', 'playtest_layout')}
                entry.update(offset=offset, pointer_offsets=pointers, expected_jp=row.msgid,
                             target_en=laid, layout_unverified=True, layout_assessment=assessment,
                             max_line_length=None, max_lines=None)
                result[section].append(entry)
                continue
            if profile is None:
                raise ValueError('Active unit has unknown window profile: ' + key)
            if mode not in ('frozen_baseline', 'profile'):
                raise ValueError('Unknown recipe layout mode: ' + key)
            guard = frozen.get(key)
            if mode == 'frozen_baseline' and (not guard or guard['instruction_sha256'] != instruction_sha(instruction)):
                raise ValueError('Unregistered or modified frozen recipe entry; use profile mode: ' + key)
            same = (mode == 'frozen_baseline' and guard['profile_sha256'] == profile_sha(unit, profiles)
                    and sha(normalized(text).encode('utf-8')) == instruction['initial_normalized_sha256'])
            if mode == 'frozen_baseline' and same:
                tokens = re.findall(r'\S+', text)
                spaces = iter(instruction['initial_whitespace'])
                laid = next(spaces) if instruction['leading_whitespace'] else ''
                for i, token in enumerate(tokens):
                    laid += token
                    if i < len(tokens)-1 or instruction['trailing_whitespace']:
                        laid += next(spaces)
            else:
                if not profile['rows'] or not profile['columns']:
                    raise ValueError('Active unit has unknown window profile: ' + key)
                if profile.get('epilogue_fragments'):
                    from epilogue_text import wrap as wrap_epilogue
                    laid = wrap_epilogue(text, profile['columns'], profile['rows'])
                else:
                    laid = wrap_imenu(text, rows=profile['rows']) if profile['imenu'] else wrap_bank(
                        text, profile['columns'], profile['rows'], paragraphs=instruction.get('kind') == 'documents')
                if mode == 'profile':
                    profiled.append(key)
                else:
                    changed.append(key)
            offset, pointers = resolver.resolve(instruction['file'], row.msgid, instruction['selector'])
            entry = {k: copy.deepcopy(v) for k, v in instruction.items() if k not in
                ('unit', 'selector', 'layout_mode', 'initial_normalized_sha256', 'initial_whitespace', 'leading_whitespace', 'trailing_whitespace')}
            if not same:
                entry.update(max_line_length=profile['columns'], max_lines=profile['rows'])
            if 'approved_targets_sha256' in profile:
                approved = profile['approved_targets_sha256'].get(key)
                if approved != sha(laid.encode('utf-8')):
                    raise ValueError('Layout evidence does not approve this exact target: ' + key)
            entry.update(offset=offset, pointer_offsets=pointers, expected_jp=row.msgid, target_en=laid)
            result[section].append(entry)
    compiled_targets = {entry['unit']: compiled['target_en']
        for section in ('entries', 'executable_entries')
        for entry, compiled in zip(recipe[section], result[section])}
    for profile_id in {index['units'][key].get('profile') for key in active_keys}:
        if profile_id is None:
            continue
        profile = profiles[profile_id]
        if 'native_ascii_grid' in profile:
            required = set(profile['required_units'])
            assigned = {key for key in active_keys if index['units'][key].get('profile') == profile_id}
            if assigned != required:
                raise ValueError('Automatic cue profile requires its exact cue set: ' + profile_id)
            geometry = profile['native_ascii_grid']
            for key in required:
                visible = compiled_targets[key]
                reservations = geometry.get('dynamic_name_reservations', {})
                if reservations:
                    def expand_name(match):
                        token = match.group()
                        if token not in reservations or not re.fullmatch(r'\[PI[LF],[1-5]\]', token):
                            raise ValueError('Unapproved automatic-cue dynamic token: ' + key)
                        if reservations[token] != 20:
                            raise ValueError('Automatic-cue name reservation must match wrap_bank')
                        return 'X' * reservations[token]
                    visible = COMMANDS.sub(expand_name, visible)
                lines = visible.split('\n')
                if len(lines) > geometry['rows'] or any(
                    not line or any(not 32 <= ord(c) < 127 for c in line)
                    or COMMANDS.search(line) or len(line) > geometry['visible_bytes']
                    or (len(line)-1)*(geometry['step_x']//2)+geometry['quad_width'] > geometry['viewport_width']
                    for line in lines
                ):
                    raise ValueError('Automatic cue exceeds native ASCII grid: ' + key)
        for key, expected in profile.get('approved_targets_sha256', {}).items():
            if sha(compiled_targets[key].encode('utf-8')) != expected:
                raise ValueError('Layout group evidence does not approve this exact target: ' + key)
        if 'plain_ascii_pixels' in profile:
            geometry = profile['plain_ascii_pixels']
            for key in profile['approved_targets_sha256']:
                text = compiled_targets[key]
                if not text or any(not 32 <= ord(c) < 127 for c in text) or '[' in text or '%' in text:
                    raise ValueError('Pixel profile requires plain single-row ASCII: ' + key)
                quad = geometry['quad_width']
                steps = [max(geometry['step_x']//2, (metric*quad+23)//24) for metric in advances(text)]
                if sum(steps[:-1])+quad > geometry['width_pixels']:
                    raise ValueError('Item name glyph quad exceeds panel: ' + key)
        if 'native_choice_plain24' in profile:
            geometry = profile['native_choice_plain24']
            targets = [compiled_targets[key] for key in profile['approved_targets_sha256']]
            if any(not text or any(not 32 <= ord(c) < 127 for c in text) or '[' in text or '%' in text for text in targets):
                raise ValueError('Native choice profile requires plain single-row ASCII')
            width = max(len(text)//2 + 2*(len(text)%2) for text in targets)*24
            if width > geometry['grid_byte_columns']*12 or len(targets) > geometry['grid_rows']:
                raise ValueError('Native choice group exceeds grid')
            for text in targets:
                right = max((len(text)-1)*12+24, sum(list(advances(text))[:-1])+24)
                if right > width:
                    raise ValueError('Native choice glyph quad exceeds dynamic viewport')
    return result, dict(active_entries=len(result['entries'])+len(result['executable_entries']),
        changed_active_units=changed, explicitly_profiled_units=profiled,
        unverified_playtest_units=[e['unit'] for section in ('entries', 'executable_entries')
                                  for e in recipe[section] if e.get('layout_mode') == 'playtest_unverified'],
        inactive_units_not_automatically_integrated=True, runtime_verified=False)


def sync_metadata(catalogs=CATALOGS):
    index, profiles, _ = load(catalogs, verify_metadata=False)
    for name in sorted({u['catalog'] for u in index['units'].values()}):
        path = inside(catalogs, name); po = polib.pofile(str(path), encoding='utf-8')
        for row in po:
            unit = index['units'][row.msgctxt]
            notes = [line for line in row.comment.splitlines() if not line.startswith(('game-id:', 'game-profile:', 'game-budget:'))]
            row.comment = generated_comment(row.msgctxt, unit, profiles) + '\n' + '\n'.join(notes)
            row.flags = [flag for flag in row.flags if not flag.startswith(('max-lines:', 'max-length:'))]
            profile = profiles.get(unit.get('profile'), {})
            if profile.get('rows'):
                row.flags.append('max-lines:' + str(profile['rows']))
            if profile.get('rows') == 1 and not COMMANDS.search(row.msgid):
                row.flags.append('max-length:' + str(profile['columns']))
        po.metadata['X-Game-Metadata-SHA256'] = stamp(index, profiles, name)
        temp = path.with_suffix('.po.tmp'); po.save(str(temp)); temp.replace(path)


def materialize(catalogs=CATALOGS):
    index, _, rows = load(catalogs)
    cards = {}
    for name, expected in index['sources'].items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Legacy evidence changed; explicit catalog rebase required: ' + name)
        cards[name] = read(ROOT / name)
    for key, unit in index['units'].items():
        if not unit['source']:
            continue
        target = cards[unit['source']]
        for part in unit['path'][:-1]:
            target = target[part]
        target[unit['path'][-1]] = rows[key].msgstr
    for name, card in cards.items():
        dump(inside(OUTPUT / 'materialized', name), card)
    return cards


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalogs', type=Path, default=CATALOGS)
    sub = parser.add_subparsers(dest='command', required=True)
    migrate_cmd = sub.add_parser('migrate')
    migrate_cmd.add_argument('--baseline', type=Path, required=True)
    check = sub.add_parser('check'); check.add_argument('--resolve', action='store_true')
    compile_cmd = sub.add_parser('compile')
    compile_cmd.add_argument('--recipe', type=Path)
    for name in ('sync-metadata', 'materialize'):
        sub.add_parser(name)
    args = parser.parse_args()
    if args.command == 'migrate':
        result = migrate(args.baseline)
    elif args.command == 'sync-metadata':
        sync_metadata(args.catalogs); result = dict(metadata_synchronized=True)
    elif args.command == 'materialize':
        result = dict(source_cards=len(materialize(args.catalogs)))
    else:
        result = validate(args.catalogs, resolve=args.command == 'check' and args.resolve)
        if args.command == 'compile':
            spec, compiled = compile_current(args.catalogs, args.recipe)
            from build_chapter1 import prepare
            prepared = prepare(spec)
            dump(OUTPUT / 'current_spec.json', spec)
            result.update(compiled, bank_bytes=len(prepared[1]), elf_sha256=sha(prepared[2]),
                          preflight_passed=True)
        dump(OUTPUT / (args.command + '_report.json'), result)
    print(json.dumps({key: len(value) if isinstance(value, list) else value for key, value in result.items()}, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, IndexError, KeyError) as error:
        raise SystemExit(str(error))
