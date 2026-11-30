"""Build the current English ISO from authoritative PO catalogs."""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lang', choices=['en'], default='en')
    parser.add_argument('--target', choices=['iso'], default='iso')
    parser.add_argument('--preflight', action='store_true')
    parser.add_argument('--recipe', type=Path, help='Explicit candidate recipe; defaults to translation/recipes/en_current.json')
    args = parser.parse_args()
    compile_command = [sys.executable, '-X', 'utf8', str(ROOT / 'scripts/en_catalog.py'), 'compile']
    if args.recipe:
        compile_command += ['--recipe', str(args.recipe)]
    subprocess.run(compile_command, cwd=ROOT, check=True)
    command = [sys.executable, '-X', 'utf8', str(ROOT / 'scripts/build_chapter1.py'),
               '--spec', 'build/en_catalog/current_spec.json']
    if args.preflight:
        command.append('--preflight')
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
