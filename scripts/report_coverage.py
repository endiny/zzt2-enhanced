"""Report current build coverage without treating untranslated categories as completed."""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = json.loads((ROOT / 'analysis/text/jp_messages.json').read_text(encoding='utf-8'))
    spec = json.loads((ROOT / 'translation/dialogue/intro_probe.json').read_text(encoding='utf-8'))
    originals = {(r['file'], r['id']) for r in source}
    selected = {(e['file'], e['id']) for e in spec['entries']}
    totals = Counter(r['file'] for r in source)
    included = Counter(file for file, ident in originals & selected)
    build = json.loads((ROOT / 'build/build_report.json').read_text(encoding='utf-8'))
    report = dict(source_mes_records=len(source), included_mes_records=len(originals & selected),
                  included_memory_card_positions=sum(e['kind'] == 'memory_card_message' for e in spec['entries']),
                  included_executable_records=len(spec.get('executable_entries', [])),
                  total_build_records=build['entries'], runtime_verified=False,
                  overlays={file: dict(source_mes_records=count, included_mes_records=included[file])
                            for file, count in sorted(totals.items())},
                  limitations=['MES count does not cover all game text.',
                               'Memory-card positions 28/29 remain JP pending UI-context verification.',
                               'The current ISO does not yet include the prepared, user-approved Okutomi Water line.',
                               'Haneshiro River is a proposed reading supported by internal asset names.',
                               'Current relocated build still requires runtime verification.'])
    (ROOT / 'analysis/text/coverage.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key not in ('overlays', 'limitations')}))


if __name__ == '__main__':
    main()
