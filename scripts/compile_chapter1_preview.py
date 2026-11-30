"""Compile a conservative, partial chapter preview; never write an ISO.

The existing probe is authoritative for its 96 entries/pools/layouts. New
strings must fit the original CP932 text plus NUL, without taking padding.
Run build_intro_probe.py --spec translation/dialogue/chapter1_preview.json
--preflight before any separately authorized ISO build.
"""
import copy
import hashlib
import json
import re
import struct
import textwrap
from collections import Counter, defaultdict
from pathlib import Path

from build_intro_probe import elf_address, elf_interior_aliases
from imenu_text_layout import wrap_imenu

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = 'translation/dialogue/chapter1_preview.json'
PLAN = 'analysis/chapter1/preview_plan.json'
COMMANDS = re.compile(r'\[[^\]]+\]|<(?:mc|mn)>')


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def normalized(text):
    return ' '.join(text.split())


def entries(spec):
    yield from spec.get('entries', [])
    for group in spec.get('groups', []):
        yield from group['entries']


def wrap(text, width, rows):
    # Protect spaces within commands, count their full raw length conservatively.
    text = normalized(text)
    protected = COMMANDS.sub(lambda m: m[0].replace(' ', '\u00a0'), text)
    lines = textwrap.wrap(protected, width=width, break_long_words=False,
                          break_on_hyphens=False, replace_whitespace=False)
    if not lines or len(lines) > rows or any(len(line) > width for line in lines):
        raise ValueError('window_profile_exceeded')
    result = '\n'.join(lines).replace('\u00a0', ' ')
    if COMMANDS.findall(text) != COMMANDS.findall(result):
        raise ValueError('command_would_be_split')
    return result


def candidates(manifest):
    """Only authoritative manual sources, never generated prepared exports."""
    jp_mes = {(r['file'], r['id']): r for r in read('analysis/text/jp_messages.json')}
    for path in manifest['scene_sources']:
        spec = read(path)
        for row in entries(spec):
            rec = row.get('jp_record', jp_mes[spec['source_file'], row['id']])
            if rec['text'] != row['jp']:
                raise ValueError(f'Manual JP differs from MES source: {path}/{row["id"]}')
            yield dict(row, file=rec['file'], id=rec['id'], offset=rec['text_offset'],
                       pointer_offsets=[rec['text_pointer_offset']], source=path, category='message')
    paths = list(manifest.get('unmarked_sources', []))
    for field in ('item_events_source', 'inventory_messages_source'):
        if field in manifest:
            paths.append(manifest[field])
    # AREA01 sources may be carried separately from the four-overlay queue.
    for field in ('area01_unmarked_source', 'area01_unmarked_shared_source'):
        if field in manifest:
            paths.append(manifest[field])
    for path in dict.fromkeys(paths):
        spec = read(path)
        for row in entries(spec):
            file = row.get('source_file', row.get('file', spec.get('source_file')))
            if file is None:
                file = Path(row['source_path']).name
            yield dict(row, file=file, id=row.get('key', row.get('id')), source=path,
                       category='inventory_ui' if file == 'SLPS_256.06' else 'unmarked')
    paths = [manifest['item_source'], *manifest.get('additional_item_sources', [])]
    for path in dict.fromkeys(paths):
        spec = read(path)
        for item in spec.get('items', []):
            for field in ('name', 'description'):
                record = item['fields'][field]
                status = item.get('field_meaning_status', {}).get(field, item['meaning_status'])
                yield dict(file=Path(item['source_path']).name, id=f'{item["key"]}.{field}',
                           jp=item['jp'][field], target_en=item['target_en'][field], offset=record['offset'],
                           pointer_offsets=[record['pointer_offset']], source=path,
                           meaning_status=status, category='item_' + field)
        for category in ('documents', 'inventory_ui'):
            for row in spec.get(category, []):
                yield dict(row, file=Path(row['source_path']).name, id=row['key'], source=path, category=category)


def choice_offsets():
    result = set()
    audit = read('analysis/chapter1/choice_menus.json')
    for file in audit['files']:
        for menu in file['resolved']:
            result.update((file['file'], option['text_offset']) for option in menu['options'])
    # Source-linked AREA01 initial menus are separate from the main 61 calls.
    area = ROOT / 'translation/chapter1/area01_unmarked.json'
    if area.exists():
        for menu in read(str(area)).get('menus', []):
            result.update(('AREA01.BIN', option['text_offset']) for option in menu['options'])
    scope = ROOT / 'translation/chapter1/area01_unmarked_scope.json'
    if scope.exists():
        # Includes the five non-initial menus when their entries pass meaning
        # review. Tutorial records remain outside the manifest's source queue.
        for menu in read(str(scope))['choice_audit']['resolved']:
            result.update(('AREA01.BIN', option['text_offset']) for option in menu['options'])
    return result


def compile_preview():
    manifest = read('translation/chapter1/manifest.json')
    baseline = read('translation/dialogue/intro_probe.json')
    spec = copy.deepcopy(baseline)
    spec['name'] = 'chapter1_conservative_partial_preview'
    spec['preview_note'] = 'Partial storage/layout-safe candidate preview, not the full chapter; new window profiles need playtesting.'
    source_manifest = read('manifests/jp.json')
    archive_hashes = {Path(x['path']).name: x['sha256'] for x in source_manifest['archives']['ROOT']}
    disc_hashes = {x['path']: x['sha256'] for x in source_manifest['disc']}
    sources = {}

    def data(file):
        if file not in sources:
            disc = file in disc_hashes
            path = ROOT / ('extracted/jp/disc' if disc else 'extracted/jp/archives/ROOT/OVERLAY/DISC') / file
            raw = path.read_bytes()
            expected = (disc_hashes if disc else archive_hashes)[file]
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError(f'Original source SHA differs: {file}')
            sources[file] = raw
        return sources[file]

    all_mes = defaultdict(list)
    for row in read('analysis/text/jp_messages.json'):
        all_mes[row['file'], row['text_offset']].append(row)
    grouped = defaultdict(list)
    for row in candidates(manifest):
        grouped[row['file'], row['offset']].append(row)
    base_groups = defaultdict(list)
    for e in [*spec['entries'], *spec.get('executable_entries', [])]:
        base_groups[e['file'], e['offset']].append(e)
    choices = choice_offsets()
    included, skipped = [], []
    for (file, offset), rows in sorted(grouped.items()):
        approved = [r for r in rows if r.get('meaning_status', '').startswith('meaning_checked')]
        info = dict(file=file, offset=offset, ids=[r['id'] for r in rows], sources=sorted({r['source'] for r in rows}))
        if (file, offset) in base_groups:
            skipped.append(dict(info, reason='existing_probe_preserved', baseline_ids=[r['id'] for r in base_groups[file, offset]]))
            continue
        reason = None
        if not approved:
            reason = 'meaning_not_checked'
        elif len({normalized(r['target_en']) for r in approved}) != 1:
            reason = 'shared_string_contextual_variants'
        elif len({r['jp'] for r in approved}) != 1:
            raise ValueError(f'Conflicting original strings: {file}/{offset:#x}')
        aliases = all_mes[file, offset]
        approved_ids = {r['id'] for r in approved}
        missing = [r['id'] for r in aliases if r['id'] not in approved_ids]
        if missing and not reason:
            reason = 'unapproved_or_missing_MES_aliases'
            info['missing_mes_ids'] = missing
        if reason:
            skipped.append(dict(info, reason=reason))
            continue
        row = approved[0]
        original, target = row['jp'], normalized(row['target_en'])
        if not target or not target.isascii() or any(ord(c) < 32 for c in target):
            skipped.append(dict(info, reason='unsupported_target_encoding_or_control'))
            continue
        commands = COMMANDS.findall(original)
        if commands != COMMANDS.findall(target):
            raise ValueError(f'Changed JP commands: {file}/{offset:#x}')
        if any(not re.fullmatch(r'\[C,\d+\]', cmd) for cmd in commands) or '%' in target:
            skipped.append(dict(info, reason='dynamic_or_unmeasured_commands'))
            continue
        categories = {r['category'] for r in approved}
        choice = (file, offset) in choices or any(r.get('kind') == 'choice_option' or r.get('choice_call_offsets') for r in approved)
        # Choice requires actual call membership, not merely a heuristic label.
        if choice and (file, offset) not in choices:
            skipped.append(dict(info, reason='choice_without_selected_call_proof'))
            continue
        width, lines = (39, 1) if choice else (24, 1) if 'item_name' in categories else (32, 2) if categories & {'item_description', 'inventory_ui', 'documents'} else (39, 2)
        try:
            laid_out = (wrap_imenu(target, rows=lines)
                        if file == 'IMENU.BIN' and spec.get('imenu_spacing_patch') == 'native24_v1'
                        else wrap(target, width, lines))
        except ValueError as error:
            skipped.append(dict(info, reason=str(error), profile=dict(columns=width, rows=lines)))
            continue
        old = original.encode('cp932')
        if len(laid_out.encode('ascii')) > len(old):
            skipped.append(dict(info, reason='original_JP_string_capacity_exceeded', original_bytes=len(old), target_bytes=len(laid_out)))
            continue
        raw = data(file)
        if raw[offset:offset + len(old) + 1] != old + b'\0':
            raise ValueError(f'Original JP bytes differ: {file}/{offset:#x}')
        refs = sorted({p for r in approved for p in r['pointer_offsets']})
        address = elf_address(raw, offset, len(old) + 1) if raw[:4] == b'\x7fELF' else struct.unpack_from('<I', raw, 8)[0] + offset
        if any(struct.unpack_from('<I', raw, ref)[0] != address for ref in refs):
            raise ValueError(f'Original JP pointer differs: {file}/{offset:#x}')
        # Emit one record per MES alias for builder's coverage guard, and one
        # representative non-MES record containing all validated references.
        emitted = []
        representatives = {r['id']: r for r in approved}
        mes_ids = {r['id'] for r in aliases}
        picked = [representatives[mid] for mid in sorted(mes_ids)]
        nonmes = [r for r in approved if r['id'] not in mes_ids]
        if nonmes:
            picked.append(nonmes[0])
        for representative in picked:
            entry = dict(file=file, id=representative['id'], offset=offset, pointer_offsets=refs,
                         expected_jp=original, target_en=laid_out,
                         kind='choice' if choice else representative['category'],
                         strict_original_capacity=True, max_line_length=width, max_lines=lines,
                         translation_sources=info['sources'])
            if raw[:4] == b'\x7fELF':
                entry['elf_va'] = address
                spec.setdefault('executable_entries', []).append(entry)
            else:
                spec['entries'].append(entry)
            emitted.append(entry['id'])
        included.append(dict(info, emitted_ids=emitted, target_en=laid_out,
                             original_bytes=len(old), target_bytes=len(laid_out),
                             profile=dict(columns=width, rows=lines), choice_call_proven=choice))
    # One whole-file address index per executable, shared across all additions.
    # A false positive is a conservative skip, never an overwrite of an alias.
    for file in {e['file'] for e in spec.get('executable_entries', [])}:
        additions = [e for e in spec['executable_entries'] if e['file'] == file and (file, e['offset']) not in base_groups]
        blocked = elf_interior_aliases(data(file), additions)
        if blocked:
            spec['executable_entries'] = [e for e in spec['executable_entries'] if e['file'] != file or e['offset'] not in blocked]
            rejected = [r for r in included if r['file'] == file and r['offset'] in blocked]
            included = [r for r in included if r not in rejected]
            skipped.extend(dict(r, reason='ELF_interior_address_reference_candidate') for r in rejected)
    plan = dict(scope=spec['preview_note'], base_entries=len(baseline['entries']) + len(baseline.get('executable_entries', [])),
                new_physical_strings=len(included), new_entries=sum(len(r['emitted_ids']) for r in included),
                total_entries=len(spec['entries']) + len(spec.get('executable_entries', [])),
                skipped_physical_groups=len(skipped), skip_reasons=dict(Counter(r['reason'] for r in skipped)),
                source_sha256={f:hashlib.sha256(v).hexdigest() for f,v in sorted(sources.items())},
                runtime_verified=False, iso_written=False, included=included, skipped=skipped)
    (ROOT / OUTPUT).write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ROOT / PLAN).parent.mkdir(parents=True, exist_ok=True)
    (ROOT / PLAN).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return plan


if __name__ == '__main__':
    result = compile_preview()
    print(json.dumps({k:v for k,v in result.items() if k not in ('included', 'skipped', 'source_sha256')}, ensure_ascii=False))
