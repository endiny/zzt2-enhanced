"""Read-only EN item-name audit; panel budgets are scenarios, not runtime proof."""
import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

from catalog_items import export_catalog
from imenu_text_layout import advances

ROOT = Path(__file__).resolve().parents[1]


def measure(text):
    if '[' in text:
        return None  # Dynamic names must be expanded by their actual consumer.
    widths = list(advances(text))
    return {str(size): sum(max(size // 2, math.ceil(w * size / 24)) for w in widths)
            for size in (16, 20, 24)}


def proposal_table(rows):
    lines = ['| ID | В андабе | Было → кандидат | Ширина 24 | Условие / причина |',
             '| --- | --- | --- | ---: | --- |']
    for row in rows:
        proposal = row['proposal']
        if not proposal:
            continue
        old, new = measure(proposal['current_en']), row['proposal_widths']
        width = (str(old['24']) if old else 'dynamic') + ' → ' + (str(new['24']) if new else '—')
        values = [row['key'], row['us'],
                  proposal['current_en'] + ' → ' + (proposal['proposed_en'] or 'решить размещение'),
                  width, proposal['reason_ru']]
        lines.append('| ' + ' | '.join(v.replace('|', '\\|').replace('\n', ' / ') for v in values) + ' |')
    return '\n'.join(lines) + '\n'


def main(update_doc_table=False):
    catalog = export_catalog()  # Checks both original ELF hashes and item identities.
    sources, manual = {}, {}
    paths = sorted([*ROOT.glob('translation/chapter1/*.json'),
                    *ROOT.glob('translation/segments/*/items.json')])
    for path in paths:
        data = json.loads(path.read_text(encoding='utf-8'))
        for item in data.get('items', []):
            if not isinstance(item, dict) or not isinstance(item.get('jp'), dict):
                continue
            if 'target_en' not in item:
                continue
            key = item['key']
            name = item['target_en']['name']
            if key in manual and manual[key]['name'] != name:
                raise ValueError(f'Conflicting prepared name: {key}')
            source = next(r for r in catalog['items'] if r['key'] == key)
            if item['jp']['name'] != source['jp']['name']['text']:
                raise ValueError(f'JP name mismatch: {key}')
            manual.setdefault(key, dict(name=name, sources=[]))['sources'].append(
                path.relative_to(ROOT).as_posix())
            sources[path.relative_to(ROOT).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    spec_path = ROOT / 'build/build_spec.json'
    spec = json.loads(spec_path.read_text(encoding='utf-8'))
    active = {e['id'].removesuffix('.name'): e['target_en']
              for k in ('entries', 'executable_entries') for e in spec.get(k, [])
              if e.get('kind') == 'item_name'}
    plan_path = ROOT / 'translation/ui/item_name_panel_proposals.json'
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    proposals = {r['key']: r for r in plan['proposals']}
    if len(proposals) != len(plan['proposals']):
        raise ValueError('Duplicate proposal')
    rows = []
    for item in catalog['items']:
        key = item['key']
        prepared = manual.get(key)
        name = prepared['name'] if prepared else None
        proposal = proposals.get(key)
        expected_name = (proposal['proposed_en'] if proposal and proposal.get('status') == 'applied_to_sources'
                         else proposal['current_en'] if proposal else None)
        if proposal and (expected_name != name or proposal['jp'] != item['jp']['name']['text']):
            raise ValueError(f'Stale proposal: {key}')
        row = dict(key=key, item_id=item['item_id'], category=item['jp']['category'],
                   jp=item['jp']['name']['text'], jp_description=item['jp']['description']['text'],
                   us=item['source_en']['name']['text'], prepared_en=name,
                   prepared_sources=prepared['sources'] if prepared else [],
                   active_spec_en=active.get(key), pointer_offset=item['jp']['name']['pointer_offset'],
                   prepared_widths=measure(name) if name else None,
                   us_reference_widths=measure(item['source_en']['name']['text']),
                   active_widths=measure(active[key]) if key in active else None,
                   proposal=proposal,
                   proposal_widths=measure(proposal['proposed_en']) if proposal and proposal.get('proposed_en') else None)
        # Same physical width is used ONLY for sensitivity analysis of both panels.
        # No window binding is inferred from a name, category, or table membership.
        for panel in ('craft', 'inventory'):
            row[panel + '_scenarios'] = {
                f'draw{size}_width160_margin8': (
                    'unknown_dynamic_or_untranslated' if row['prepared_widths'] is None else
                    'within_scenario' if row['prepared_widths'][str(size)] <= 152 else 'over_scenario')
                for size in (16, 20, 24)}
        rows.append(row)
    if set(proposals) - {r['key'] for r in rows}:
        raise ValueError('Unknown proposal item')
    counts = dict(global_items=len(rows), prepared_names=len(manual), active_spec_names=len(active),
                  untranslated_names=sum(r['prepared_en'] is None for r in rows),
                  dynamic_prepared=sum(r['prepared_en'] is not None and r['prepared_widths'] is None for r in rows),
                  proposals=len(proposals), decisions=dict(Counter(r['decision'] for r in plan['proposals'])),
                  proposal_statuses=dict(Counter(r['status'] for r in plan['proposals'])))
    counts['prepared_over_240_native24'] = sum(bool(r['prepared_widths']) and r['prepared_widths']['24'] > 240 for r in rows)
    counts['active_over_240_native24'] = sum(bool(r['active_widths']) and r['active_widths']['24'] > 240 for r in rows)
    report = dict(schema_version=1, counts=counts, source_sha256=sources,
                  build_spec_sha256=hashlib.sha256(spec_path.read_bytes()).hexdigest(),
                  proposals_sha256=hashlib.sha256(plan_path.read_bytes()).hexdigest(),
                  metric='scaled_v2 ASCII advance; drawWidth=stepX=16/20/24; no color commands',
                  caveat='160 width / 8 margin is a sensitivity scenario, NOT an established panel profile. Craft and inventory consumers unbound; active spec is not a readback of the ISO or RAM.',
                  runtime_verified=False, items=rows)
    out = ROOT / 'analysis/items/item_name_panel_audit.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    lines = ['# Аудит названий предметов', '',
             'Генерируется `scripts/audit_item_name_panels.py`. Все 392 ID; US без prepared EN — только справка.',
             'Ширины — font-units при размере/шаге 24; это НЕ подтверждённый лимит панелей.',
             'Статусы применения: ' + json.dumps(counts['proposal_statuses'], ensure_ascii=False) + '. ISO этим аудитом не меняется.',
             'Полные метрики 16/20/24, JP-описания, источники и активная spec — в JSON.', '',
             '«В андабе» — точный текст name из extracted/undub/disc/SLUS_215.01, включая исходные пробелы; не вывод об иных релизах.', '',
             '| ID | JP | В андабе | Подготовлено EN | Ширина 24 (EN, иначе андаб) | Предложение | Решение |',
             '| --- | --- | --- | --- | ---: | --- | --- |']
    for r in rows:
        p = r['proposal'] or {}
        widths = r['prepared_widths'] if r['prepared_en'] else r['us_reference_widths']
        values = [r['key'], r['jp'], r['us'], r['prepared_en'] or '—',
                  str(widths['24']) if widths else 'dynamic', p.get('proposed_en') or '—', p.get('decision', '—')]
        lines.append('| ' + ' | '.join(v.replace('|', '\\|').replace('\n', ' / ') for v in values) + ' |')
    out.with_suffix('.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    if update_doc_table:
        path = ROOT / 'docs/research/item-name-panels.md'
        doc = path.read_text(encoding='utf-8')
        marker = '| ID |'
        section = doc.index('## Предложения по отдельным предметам')
        start = doc.index(marker, section)
        path.write_text(doc[:start] + proposal_table(rows), encoding='utf-8')
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--update-doc-table', action='store_true',
                        help='Refresh only the final proposal table in docs/research/item-name-panels.md')
    main(update_doc_table=parser.parse_args().update_doc_table)
