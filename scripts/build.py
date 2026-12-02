"""Build the current English ISO or xdelta patch from authoritative PO catalogs."""
import argparse
import subprocess
import sys
from pathlib import Path

import iso_patch

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lang', choices=['en'], default='en')
    parser.add_argument('--target', choices=['iso', 'patch'], default='iso')
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--recipe', type=Path, help='Explicit candidate recipe; defaults to translation/recipes/en_current.json')
    parser.add_argument('--reuse-iso', action='store_true', help='Package the existing verified EN ISO without rebuilding (patch target only)')
    parser.add_argument('--xdelta', type=Path, help='Path to xdelta3 executable (patch target only)')
    args = parser.parse_args()
    if args.target != 'patch' and (args.reuse_iso or args.xdelta):
        parser.error('--reuse-iso and --xdelta require --target patch')
    if args.reuse_iso and args.recipe:
        parser.error('--reuse-iso cannot be combined with --recipe')
    if args.target == 'patch':
        # Fail before rebuilding if the tool or original image is missing/wrong.
        executable, version = iso_patch.find_xdelta(args.xdelta)
        source, supported = iso_patch.validate_inputs()
        if args.reuse_iso:
            if args.preflight:
                iso_patch.validate_target(source, supported)
                print('Patch preflight passed; existing ISO validated; no patch written.')
            else:
                iso_patch.create_patch(executable, version, source, supported)
            return
    compile_command = [sys.executable, '-X', 'utf8', str(ROOT / 'scripts/en_catalog.py'), 'compile']
    if args.recipe:
        compile_command += ['--recipe', str(args.recipe)]
    subprocess.run(compile_command, cwd=ROOT, check=True)
    command = [sys.executable, '-X', 'utf8', str(ROOT / 'scripts/build_chapter1.py'),
               '--spec', 'build/en_catalog/current_spec.json']
    if args.preflight:
        command.append('--preflight')
    subprocess.run(command, cwd=ROOT, check=True)
    if args.target == 'patch' and not args.preflight:
        iso_patch.create_patch(executable, version, source, supported)


if __name__ == '__main__':
    main()
