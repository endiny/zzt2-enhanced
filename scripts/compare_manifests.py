"""Compare extracted resources by archive path and SHA-256."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    versions = {
        version: json.loads((ROOT / 'manifests' / f'{version}.json').read_text(encoding='utf-8'))
        for version in ('jp', 'undub')
    }
    result = {}
    for archive in ('ROOT', 'STR'):
        jp, undub = (
            {item['path']: item for item in versions[version]['archives'][archive]}
            for version in ('jp', 'undub')
        )
        common = jp.keys() & undub.keys()
        same = sorted(path for path in common if jp[path]['sha256'] == undub[path]['sha256'])
        changed = sorted(common - set(same))
        result[archive] = {
            'jp_files': len(jp), 'undub_files': len(undub),
            'identical': same, 'different': changed,
            'jp_only': sorted(jp.keys() - undub.keys()),
            'undub_only': sorted(undub.keys() - jp.keys()),
        }
        print(f'{archive}: JP={len(jp)}, undub={len(undub)}, identical={len(same)}, '
              f'different={len(changed)}, JP-only={len(result[archive]["jp_only"])}, '
              f'undub-only={len(result[archive]["undub_only"])}')
    (ROOT / 'manifests' / 'comparison.json').write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
