"""Verify user-supplied source images and extract missing local resources."""
import argparse
import json
from pathlib import Path

from extract import ROOT, digest_file, run


def prepare(paths, check_only=False):
    versions = json.loads((ROOT / 'manifests/source_versions.json').read_text(encoding='utf-8'))
    configs = {}
    # Check both images before creating any output.
    for edition, path in paths.items():
        path = path.resolve()
        version = versions[edition]
        if path.stat().st_size != version['bytes'] or digest_file(path) != version['sha256']:
            raise ValueError('Unsupported source image (size/SHA-256): ' + edition)
        configs[edition] = dict(path=str(path), boot=version['boot'])
    if check_only:
        return dict(verified=list(configs), wrote_files=False)
    for edition, config in configs.items():
        manifest_path = ROOT / f'manifests/{edition}.json'
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
            if manifest['source_sha256'] != versions[edition]['sha256']:
                raise ValueError('Existing extraction has a different source: ' + edition)
            # No extraction or replacement of original resources. Only fix the
            # generated manifest's machine-specific input path.
            manifest['source'] = config['path']
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        else:
            run(edition, config)
    (ROOT / 'project.local.json').write_text(json.dumps(dict(sources=configs), indent=2)+'\n', encoding='utf-8')
    return dict(verified=list(configs), wrote_local_configuration=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jp', type=Path, required=True)
    parser.add_argument('--undub', type=Path, required=True)
    parser.add_argument('--check-only', action='store_true')
    args = parser.parse_args()
    print(json.dumps(prepare(dict(jp=args.jp, undub=args.undub), args.check_only)))


if __name__ == '__main__':
    main()
