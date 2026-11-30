"""Snapshot bilingual sources and validate separately maintained Russian text.

prepare creates the frozen source catalogue once; check never changes it.
Manual Russian strings live in translation/ru/text/*.txt (id|text; literal \n is LF).
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / 'translation/ru'
COMMANDS = re.compile(r'\[[^\[\]\r\n]+\]|<(?:mc|mn)>|%(?:\d+\$)?[-+ #0]*\d*(?:\.\d+)?[diuoxXfFeEgGcs%]')


def validate_text(jp, text):
    if not isinstance(text, str) or not text.strip() or '\0' in text:
        raise ValueError('Empty/invalid translation')
    if COMMANDS.findall(jp) != COMMANDS.findall(text):
        raise ValueError(f'Command mismatch: {COMMANDS.findall(jp)} / {COMMANDS.findall(text)}')
    encoded = text.encode('cp932')
    if encoded.decode('cp932') != text:
        raise ValueError('CP932 roundtrip mismatch')
    return encoded


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def prepare():
    target = DEST / 'chapter1_sources.json'
    if target.exists():
        raise ValueError('Frozen source catalogue already exists; do not overwrite manual translation IDs.')
    m = load(ROOT / 'translation/chapter1/manifest.json')
    paths = m['scene_sources'] + m['unmarked_sources']
    paths += [m[k] for k in ('item_source', 'item_events_source', 'inventory_messages_source')]
    paths += m['additional_item_sources']
    paths += ['translation/dialogue/intro_probe.json', 'translation/scenes/news_bulletins.json',
              'translation/scenes/memory_card_messages.json']
    records, lookup, files = [], {}, {}

    def walk(value, source, pointer='', context=(), inherited_jp=None):
        if isinstance(value, dict):
            context = context + tuple(str(value[k]) for k in ('scene_id', 'key', 'context', 'scope_note', 'speaker_status') if k in value)
            jp = value.get('jp', value.get('expected_jp', value.get('original_ja')))
            en = value.get('target_en')
            # proposed_translated_title duplicates an item's name, not a game field.
            if pointer.endswith('/proposed_translated_title'):
                return
            fields = [(None, jp, en)] if isinstance(en, str) and isinstance(jp, str) else []
            if isinstance(en, dict) and isinstance(jp, dict):
                fields = [(k, jp[k], t) for k, t in en.items() if isinstance(t, str) and isinstance(jp.get(k), str)]
            for field, original, english in fields:
                pair = (original, english)
                if pair not in lookup:
                    record = {'id': len(records) + 1, 'pair_sha256': hashlib.sha256((original + '\0' + english).encode()).hexdigest(),
                              'jp': original, 'target_en': english, 'references': []}
                    records.append(record)
                    lookup[pair] = record
                ref = {'source': source, 'json_pointer': pointer + '/target_en' + ('/' + field if field else ''),
                       'key': value.get('id', value.get('key')), 'context': list(context),
                       'source_meaning_status': value.get('meaning_status', value.get('status')),
                       'questions': value.get('questions', []), 'reason_en': value.get('reason')}
                lookup[pair]['references'].append(ref)
            for key, item in value.items():
                walk(item, source, pointer + '/' + key, context, jp)
        elif isinstance(value, list):
            for i, item in enumerate(value):
                walk(item, source, pointer + '/' + str(i), context)

    for source in paths:
        path = ROOT / source
        files[source] = hashlib.sha256(path.read_bytes()).hexdigest()
        walk(load(path), source)
    dump(target, {'schema_version': 1, 'language': 'ru', 'source_language': 'ja',
                  'scope': 'Russian companion to the prepared English chapter-one candidate package; includes shared UI and uncertain-phase candidates, not proof of chapter availability.',
                  'source_files_sha256': files, 'records': records})
    print('Frozen pairs:', len(records), 'references:', sum(len(r['references']) for r in records))


def check():
    catalogue = load(DEST / 'chapter1_sources.json')
    texts = {}
    for path in sorted((DEST / 'text').glob('*.txt')):
        for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line or line.startswith('#'):
                continue
            ident, text = line.split('|', 1)
            ident, text = int(ident), text.replace('\\n', '\n')
            if ident in texts:
                raise ValueError(f'Duplicate id {ident}: {path}:{number}')
            if not isinstance(text, str) or not text.strip() or '\0' in text:
                raise ValueError(f'Invalid text {ident}')
            texts[ident] = text
    records = catalogue['records']
    ids = {r['id'] for r in records}
    if set(texts) - ids:
        raise ValueError('Unknown translation ids')
    changed = [p for p, sha in catalogue['source_files_sha256'].items() if hashlib.sha256((ROOT / p).read_bytes()).hexdigest() != sha]
    source_cache = {}
    changed_texts = []
    for r in records:
        expected_hash = hashlib.sha256((r['jp'] + '\0' + r['target_en']).encode()).hexdigest()
        if expected_hash != r['pair_sha256']:
            raise ValueError(f'Snapshot pair hash mismatch {r["id"]}')
        for ref in r['references']:
            source = ref['source']
            if source not in source_cache:
                source_cache[source] = load(ROOT / source)
            parts = ref['json_pointer'].strip('/').split('/')
            at = parts.index('target_en')
            node = source_cache[source]
            for part in parts[:at]:
                node = node[int(part)] if isinstance(node, list) else node[part]
            en = node['target_en']
            jp = node.get('jp', node.get('expected_jp', node.get('original_ja')))
            if len(parts) > at + 1:
                en, jp = en[parts[-1]], jp[parts[-1]]
            if jp != r['jp']:
                changed_texts.append({'id': r['id'], 'reference': ref})
    if changed_texts:
        raise ValueError(f'JP source texts changed: {changed_texts}')
    prepared = []
    review = load(DEST / 'review_notes.json')
    review_by_id = {}
    for note in review['review_queue']:
        for ident in note['ids']:
            review_by_id.setdefault(ident, []).append(note['issue'])
    for r in records:
        if r['id'] not in texts:
            continue
        text = texts[r['id']]
        try:
            encoded = validate_text(r['jp'], text)
        except (ValueError, UnicodeError) as error:
            raise ValueError(f'Invalid translation id {r["id"]}: {error}') from error
        prepared.append({**r, 'target_ru': text, 'ru_status': 'draft_jp_compared',
                         'ru_review_notes': review_by_id.get(r['id'], []),
                         'layout_status': 'not_checked', 'build_status': 'not_integrated',
                         'runtime_verified': False, 'cp932_bytes': len(encoded)})
    missing = sorted(ids - set(texts))
    report = {'source_pairs': len(records), 'translated_pairs': len(prepared),
              'source_references': sum(len(r['references']) for r in records),
              'missing_ids': missing, 'changed_english_source_files': changed,
              'runtime_verified': False, 'font_support': 'Accepted font probe exists; this report validates text sources only',
              'status': 'draft; frozen EN reference may differ from active EN; chapter layout/build/runtime tracked separately'}
    from collections import Counter
    report['references_by_source'] = dict(Counter(ref['source'] for r in records for ref in r['references']))
    report['ru_cp932_bytes'] = sum(r['cp932_bytes'] for r in prepared)
    report['longer_than_jp_pairs'] = sum(r['cp932_bytes'] > len(r['jp'].encode('cp932')) for r in prepared)
    report['longer_than_en_pairs'] = sum(r['cp932_bytes'] > len(r['target_en'].encode('cp932')) for r in prepared)
    report['review_queue_ids'] = sorted(review_by_id)
    dump(ROOT / 'analysis/ru/chapter1_prepared.json', {'report': report, 'records': prepared})
    dump(ROOT / 'analysis/ru/coverage.json', report)
    print(json.dumps(report, ensure_ascii=False))
    if missing:
        raise ValueError(f'Missing Russian ids: {missing}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'check'))
    action = parser.parse_args().action
    prepare() if action == 'prepare' else check()
