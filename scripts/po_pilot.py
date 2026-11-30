"""Isolated EN banquet PO pilot. Never edits canonical sources or writes an ISO."""
import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/python'))
try:
    import polib
except ImportError:
    raise SystemExit('Install: python -m pip install -r requirements-translation.txt')

from compile_chapter1_bank import measured, wrap_bank

PACKAGE = ROOT / 'translation/pilot/en/banquet'
OUTPUT = ROOT / 'build/po_pilot'
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def ident(entry):
    return entry['file'] + '/' + entry['id']


def all_entries(spec):
    return spec['entries'] + spec['executable_entries']


def sources(entry):
    result = list(entry.get('translation_sources', []))
    name = entry.get('review_source')
    if isinstance(name, str) and name.endswith('.json'):
        result.append(name)
    return list(dict.fromkeys(result))


def safe_child(base, relative):
    path = (base / relative).resolve()
    if not path.is_relative_to(base.resolve()) or path == base.resolve():
        raise ValueError('Unsafe relative path: ' + relative)
    return path


def allowed_output(path):
    path = path.resolve()
    base = (ROOT / 'build/po_pilot').resolve()
    if not path.is_relative_to(base) or path == base:
        raise ValueError('Pilot outputs must be inside build/po_pilot/')
    return path


def source_context(spec):
    result = {}
    for entry in all_entries(spec):
        for name in sources(entry):
            if name in result or not (ROOT / name).is_file():
                continue
            data = read(ROOT / name)
            rows = {}
            for group in [dict(entries=data.get('entries', [])), *data.get('groups', [])]:
                for row in group.get('entries', []):
                    rows[row.get('id', row.get('key'))] = dict(row, pilot_group=group.get('key'),
                        pilot_context=group.get('context', data.get('context', data.get('scope', ''))),
                        pilot_speaker=group.get('speaker_status', data.get('speaker_status', 'unknown')))
            for item in data.get('items', []):
                for field in ('name', 'description'):
                    rows[item['key'] + '.' + field] = dict(item, jp=item['jp'][field],
                        source_en=item.get('source_en', {}).get(field),
                        pilot_context=data.get('scope', ''))
            for kind in ('documents', 'inventory_ui'):
                for row in data.get(kind, []):
                    rows[row['key']] = dict(row, pilot_context=data.get('scope', ''))
            result[name] = rows
    return result


def component(entry, source_names=None):
    file, kind = entry['file'], entry.get('kind')
    if file == 'M1_00_00.BIN':
        return 'opening'
    if file == 'M1_01_00.BIN':
        for name in sources(entry) if source_names is None else source_names:
            if name.startswith('translation/scenes/'):
                return Path(name).stem
        return 'banquet_choices_examine'
    if file == 'AREA01.BIN':
        return 'area01_related'
    if file == 'SLPS_256.06':
        return {'item_name': 'items_shared', 'item_description': 'items_shared',
                'inventory_ui': 'inventory_shared', 'documents': 'documents_shared'}.get(kind)
    return None


def metadata_stamp(bindings, profiles, catalog):
    units = {key: dict(profile=value['profile'], limits=profiles[value['profile']])
             for key, value in bindings['units'].items() if value['catalog'] == catalog}
    payload = dict(baseline=bindings['baseline_sha256'], units=units)
    return sha(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode('utf-8'))


def layout_comments(key, profile_id, profile):
    if profile['columns'] is None or profile['rows'] is None:
        budget = 'Width: UNKNOWN; edits locked pending window-profile research.'
    else:
        budget = f"Width: {profile['columns']} columns per line; rows: {profile['rows']}; encoding: ASCII."
    return [f'ID: {key}', f'Profile: {profile_id}; conservative budget, runtime not verified.', budget]


def layout_flags(profile, jp):
    flags = [f"max-lines:{profile['rows']}"] if profile['rows'] is not None else []
    if profile['rows'] == 1 and not COMMANDS.search(jp):
        flags.append(f"max-length:{profile['columns']}")
    return flags


def initialize(baseline_path, package=PACKAGE):
    # Fail before touching an existing translator workspace.
    if package.exists():
        raise ValueError('Package exists; refusing to overwrite PO work')
    baseline_bytes = baseline_path.read_bytes()
    spec = json.loads(baseline_bytes)
    contexts = source_context(spec)
    units, profiles, catalogs, source_hashes = {}, {}, {}, {}
    for entry in all_entries(spec):
        source_names = sources(entry)
        if not source_names:
            source_names = [name for name, rows_by_id in contexts.items()
                if name.startswith('translation/scenes/') and entry['id'] in rows_by_id
                and rows_by_id[entry['id']].get('jp') == entry['expected_jp']]
        part = component(entry, source_names)
        if part is None:
            continue
        key = ident(entry)
        if key in units:
            raise ValueError('Duplicate baseline ID: ' + key)
        width, rows = entry.get('max_line_length'), entry.get('max_lines')
        profile_id = f"legacy_{entry.get('kind', 'text')}_{width}x{rows}"
        profiles[profile_id] = dict(columns=width, rows=rows, encoding='ascii',
            basis='existing_compiler_authoring_budget_not_proven_engine_limit',
            timing='unknown', runtime_verified=False)
        notes = ['source_en: ' + json.dumps(entry['source_en'], ensure_ascii=False)] if entry.get('source_en') else []
        source_status = []
        for name in source_names:
            if (ROOT / name).is_file():
                source_hashes[name] = sha((ROOT / name).read_bytes())
            row = contexts.get(name, {}).get(entry['id'], {})
            source_status.append(dict(source=name, meaning_status=row.get('meaning_status', 'unspecified'),
                target_matches_source=row.get('target_en') == entry['target_en']))
            for field in ('pilot_group', 'pilot_context', 'pilot_speaker', 'source_en', 'reason', 'questions'):
                if row.get(field):
                    notes.append(field + ': ' + json.dumps(row[field], ensure_ascii=False))
        catalog = part + '.po'
        units[key] = dict(catalog=catalog, profile=profile_id, source_status=source_status)
        po = catalogs.setdefault(catalog, polib.POFile(wrapwidth=100))
        comments = [*layout_comments(key, profile_id, profiles[profile_id]),
            'Order is source/catalog order, not proven execution order.', *notes]
        flags = layout_flags(profiles[profile_id], entry['expected_jp'])
        po.append(polib.POEntry(msgctxt=key, msgid=entry['expected_jp'], msgstr=entry['target_en'],
            comment='\n'.join(comments), flags=flags))
    if not units:
        raise ValueError('Empty pilot')
    package.mkdir(parents=True)
    (package / 'baseline_spec.json').write_bytes(baseline_bytes)
    bindings = dict(schema_version=1, language='en', source_language='ja',
        baseline_sha256=sha(baseline_bytes), source_hashes=source_hashes, units=units,
        scope='Opening + all prepared M1_01_00 + AREA01 related candidates + shared items/inventory/documents; not proof of runtime availability.')
    dump(package / 'bindings.json', bindings)
    dump(package / 'profiles.json', profiles)
    for name, po in catalogs.items():
        po.metadata = {'Project-Id-Version': 'ZZT2 EN banquet pilot', 'Language': 'en',
            'MIME-Version': '1.0', 'Content-Type': 'text/plain; charset=UTF-8',
            'Content-Transfer-Encoding': '8bit', 'X-Source-Language': 'ja',
            'X-Game-Metadata-SHA256': metadata_stamp(bindings, profiles, name)}
        po.save(str(package / name))
    return dict(units=len(units), catalogs={k: len(v) for k, v in catalogs.items()})


def catalog_entries(path):
    po = polib.pofile(str(path), encoding='utf-8', check_for_duplicates=False)
    if po.metadata.get('Language') != 'en':
        raise ValueError(f'{path.name}: expected Language: en')
    result = {}
    for row in po:
        if row.obsolete:
            raise ValueError(f'{path.name}: obsolete unit: {row.msgctxt}')
        if not row.msgctxt or row.msgctxt in result:
            raise ValueError(f'{path.name}: missing/duplicate context: {row.msgctxt}')
        if row.msgid_plural or row.msgstr_plural:
            raise ValueError('Plural forms are not supported by this game adapter')
        result[row.msgctxt] = row
    return result


def load_package(package=PACKAGE, catalogs=None, check_sources=True, check_metadata=True):
    bindings = read(package / 'bindings.json')
    if bindings['language'] != 'en' or bindings['schema_version'] != 1:
        raise ValueError('Unsupported package')
    baseline_bytes = (package / 'baseline_spec.json').read_bytes()
    if sha(baseline_bytes) != bindings['baseline_sha256']:
        raise ValueError('Frozen baseline changed; rebase the pilot explicitly')
    if check_sources:
        for name, expected in bindings['source_hashes'].items():
            if sha(safe_child(ROOT, name).read_bytes()) != expected:
                raise ValueError('Canonical source changed; rebase required: ' + name)
    actual = {}
    profiles = read(package / 'profiles.json')
    catalog_root = catalogs or package
    expected_catalogs = {u['catalog'] for u in bindings['units'].values()}
    if {p.name for p in catalog_root.glob('*.po')} != expected_catalogs:
        raise ValueError('Catalog file set changed; explicit rebase required')
    for name in sorted(expected_catalogs):
        path = safe_child(catalog_root, name)
        if check_metadata:
            header = polib.pofile(str(path), encoding='utf-8').metadata
            if header.get('X-Game-Metadata-SHA256') != metadata_stamp(bindings, profiles, name):
                raise ValueError('Stale catalog metadata; run sync-metadata: ' + name)
        for key, row in catalog_entries(path).items():
            if key in actual:
                raise ValueError('Duplicate context across catalogs: ' + key)
            if key not in bindings['units'] or bindings['units'][key]['catalog'] != name:
                raise ValueError('Unknown or moved unit: ' + key)
            actual[key] = row
    if set(actual) != set(bindings['units']):
        raise ValueError('Missing units: ' + ', '.join(sorted(set(bindings['units']) - set(actual))))
    return json.loads(baseline_bytes), bindings, profiles, actual


def sync_metadata(package=PACKAGE, catalogs=None, check_sources=True):
    spec, bindings, profiles, actual = load_package(package, catalogs, check_sources, check_metadata=False)
    baseline = {ident(entry): entry for entry in all_entries(spec)}
    # Validate the entire catalog set before writing anything. Translation text,
    # reviewer flags and translator comments are never regenerated.
    for key, row in actual.items():
        if row.msgid != baseline[key]['expected_jp']:
            raise ValueError('JP original changed; explicit rebase required: ' + key)
    catalog_root = catalogs or package
    for name in sorted({u['catalog'] for u in bindings['units'].values()}):
        path = safe_child(catalog_root, name)
        po = polib.pofile(str(path), encoding='utf-8')
        for row in po:
            profile_id = bindings['units'][row.msgctxt]['profile']
            profile = profiles[profile_id]
            notes = [line for line in row.comment.splitlines()
                     if not line.startswith(('ID: ', 'Profile: ', 'Width: '))]
            row.comment = '\n'.join([*layout_comments(row.msgctxt, profile_id, profile), *notes])
            row.flags = [flag for flag in row.flags if not flag.startswith(('max-lines:', 'max-length:'))]
            row.flags.extend(layout_flags(profile, row.msgid))
        po.metadata['X-Game-Metadata-SHA256'] = metadata_stamp(bindings, profiles, name)
        temporary = path.with_suffix('.po.tmp')
        po.save(str(temporary))
        temporary.replace(path)
    return dict(units=len(actual), translations_changed=0, metadata_synchronized=True)


def compile_catalogs(package=PACKAGE, catalogs=None, check_sources=True):
    spec, bindings, profiles, actual = load_package(package, catalogs, check_sources)
    changed, warnings = [], []
    for entry in all_entries(spec):
        key = ident(entry)
        if key not in actual:
            continue
        row = actual[key]
        try:
            if row.msgid != entry['expected_jp']:
                raise ValueError('JP original changed')
            if 'fuzzy' in row.flags:
                raise ValueError('fuzzy: translation needs review')
            text = row.msgstr
            if not text.strip():
                raise ValueError('Empty translation')
            text.encode('ascii')
            if any(ord(c) < 32 and c != '\n' for c in text) or '\x7f' in text:
                raise ValueError('Unsupported control character')
            if COMMANDS.findall(text) != COMMANDS.findall(entry['expected_jp']):
                raise ValueError('Commands/placeholders changed')
            profile = profiles[bindings['units'][key]['profile']]
            for field in ('rows', 'columns'):
                value = profile[field]
                if value is not None and (type(value) is not int or value <= 0):
                    raise ValueError('Invalid layout profile: ' + field)
            # No-edit migration preserves exact physical layout; validate but do not
            # silently fix historical exceptions. Changed strings are wrapped afresh.
            if text == entry['target_en']:
                if profile['rows'] is None or profile['columns'] is None:
                    warnings.append(dict(id=key, reason='unknown_layout_profile_preserved_only'))
                elif len(text.split('\n')) > profile['rows'] or any(
                        measured(line) > profile['columns'] for line in text.split('\n')):
                    warnings.append(dict(id=key, reason='baseline_exceeds_legacy_budget'))
            else:
                if profile['rows'] is None or profile['columns'] is None:
                    raise ValueError('Window profile not established; edit blocked pending layout research')
                paragraphs = entry.get('kind') == 'documents'
                target = wrap_bank(text, profile['columns'], profile['rows'], paragraphs=paragraphs)
                changed.append(dict(id=key, before=entry['target_en'], submitted=text, after=target,
                    review_status='needs_JP_and_editorial_review', runtime_verified=False,
                    timing_status='unknown_requires_check'))
                entry['target_en'] = target
        except (ValueError, UnicodeError) as error:
            raise ValueError(f'{key}: {error}') from error
    pointers = {}
    for entry in all_entries(spec):
        for pointer in entry['pointer_offsets']:
            at = entry['file'], pointer
            if at in pointers and pointers[at] != entry['target_en']:
                raise ValueError('Conflicting translations for shared pointer: ' + ident(entry))
            pointers[at] = entry['target_en']
    return spec, dict(units=len(actual), changed=changed, warnings=warnings,
        iso_written=False, canonical_sources_written=False, runtime_verified=False)


def merge_catalogs(base_path, ours_path, theirs_path):
    paths = [base_path, ours_path, theirs_path]
    base, ours, theirs = [catalog_entries(path) for path in paths]
    if set(base) != set(ours) or set(base) != set(theirs):
        raise ValueError('Catalog membership changed; explicit rebase required')
    merged = polib.pofile(str(ours_path), encoding='utf-8')
    def state(row):
        return row.msgstr, tuple(sorted(row.flags)), row.tcomment
    for row in merged:
        key = row.msgctxt
        b, o, t = base[key], ours[key], theirs[key]
        if b.msgid != o.msgid or b.msgid != t.msgid:
            raise ValueError('JP original changed: ' + key)
        if state(o) == state(t) or state(t) == state(b):
            continue
        if state(o) != state(b):
            raise ValueError('Concurrent translation conflict: ' + key)
        row.msgstr, row.flags, row.tcomment = t.msgstr, t.flags[:], t.tcomment
    return merged


def verify_resources(spec, baseline):
    from build_chapter1 import prepare
    left, right = prepare(baseline), prepare(spec)
    names = ['manifest', 'bank', 'elf', 'overlays', 'patches', 'report']
    equal = {name: a == b for name, a, b in zip(names, left, right)}
    if not all(equal.values()):
        raise ValueError('Resource round trip differs: ' + json.dumps(equal))
    return dict(equal=equal, bank_sha256=sha(right[1]), elf_sha256=sha(right[2]),
        overlays={k: sha(v) for k, v in right[3].items()}, patch_count=len(right[4]),
        entries=right[5]['entries'], iso_written=False, runtime_verified=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=PACKAGE)
    sub = parser.add_subparsers(dest='command', required=True)
    init = sub.add_parser('init')
    init.add_argument('--baseline', type=Path, required=True)
    for name in ('check', 'compile', 'verify', 'sync-metadata'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--catalogs', type=Path)
    merge = sub.add_parser('merge')
    for name in ('base', 'ours', 'theirs', 'output'):
        merge.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'init':
        result = initialize(args.baseline, args.package)
    elif args.command == 'sync-metadata':
        result = sync_metadata(args.package, args.catalogs)
    elif args.command == 'merge':
        path = allowed_output(args.output)
        po = merge_catalogs(args.base, args.ours, args.theirs)
        path.parent.mkdir(parents=True, exist_ok=True)
        po.save(str(path))
        result = dict(merged=str(path))
    else:
        spec, result = compile_catalogs(args.package, args.catalogs)
        if args.command == 'compile':
            from build_chapter1 import prepare
            prepared = prepare(spec)
            result['preflight'] = dict(entries=prepared[5]['entries'], bank_bytes=len(prepared[1]),
                elf_sha256=sha(prepared[2]), patch_count=len(prepared[4]))
            dump(OUTPUT / 'candidate_spec.json', spec)
        if args.command == 'verify':
            baseline = read(args.package / 'baseline_spec.json')
            if spec != baseline:
                raise ValueError('verify requires unchanged PO catalogs; use compile for edited catalogs')
            result['resources'] = verify_resources(spec, baseline)
        dump(OUTPUT / (args.command + '_report.json'), result)
        # Detailed reports may contain story text; console output stays compact.
        result = dict(units=result['units'], changed=len(result['changed']), warnings=len(result['warnings']),
                      iso_written=False, runtime_verified=False, resources_verified='resources' in result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError) as error:
        raise SystemExit(str(error))
