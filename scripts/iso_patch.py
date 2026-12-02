"""Create and verify an xdelta patch against the supported original JP ISO."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISO_NAME = 'ZZT2_JP_English_Intro_Probe.iso'
PATCH_NAME = 'ZZT2_JP_English.xdelta'
CHUNK = 4 * 1024 * 1024


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def environment():
    # Personal xdelta options must not affect reproducibility or verification.
    return {k: v for k, v in os.environ.items() if k.upper() != 'XDELTA'}


def find_xdelta(explicit=None):
    if explicit:
        executable = shutil.which(str(explicit))
    else:
        local = ROOT / 'tools/bin/xdelta3.exe'
        executable = str(local) if local.is_file() else shutil.which('xdelta3')
    if not executable:
        raise ValueError('xdelta3 not found: install it in tools/bin/xdelta3.exe, '
                         'add it to PATH, or pass --xdelta PATH (see docs/iso-patch.md)')
    executable = str(Path(executable).resolve())
    version = subprocess.run([executable, '-V'], env=environment(), check=True,
                             capture_output=True, text=True)
    text = (version.stdout + version.stderr).strip()
    if not re.search(r'Xdelta version 3\.', text):
        raise ValueError(f'Expected xdelta3, got: {text}')
    return executable, text.splitlines()[0]


def validate_inputs():
    manifest = json.loads((ROOT / 'manifests/jp.json').read_text(encoding='utf-8'))
    supported = json.loads((ROOT / 'manifests/source_versions.json').read_text(encoding='utf-8'))['jp']
    source = Path(manifest['source'])
    if not source.is_absolute():
        source = ROOT / source
    if (manifest['source_sha256'], manifest['source_size']) != (supported['sha256'], supported['bytes']):
        raise ValueError('JP manifest differs from supported source version')
    if source.stat().st_size != supported['bytes'] or digest(source) != supported['sha256']:
        raise ValueError('Original JP ISO SHA256/size differs from supported source version')
    return source, supported


def validate_target(source, supported):
    target = ROOT / 'build' / ISO_NAME
    report = json.loads((ROOT / 'build/build_report.json').read_text(encoding='utf-8'))
    if source.resolve() == target.resolve():
        raise ValueError('Original and translated ISO must differ')
    if report['source_sha256'] != supported['sha256']:
        raise ValueError('Build report uses a different source ISO')
    if target.stat().st_size != report['iso_bytes'] or digest(target) != report['output_sha256']:
        raise ValueError('Translated ISO SHA256/size differs from build report; rebuild the ISO')
    return target, report


def verify_patch(executable, source, patch, target):
    """Decode to a pipe and compare every byte, without creating another ISO."""
    with subprocess.Popen([executable, '-d', '-c', '-D', '-R', '-s', str(source), str(patch)],
                          stdout=subprocess.PIPE, env=environment()) as process:
        try:
            with target.open('rb') as expected:
                while block := process.stdout.read(CHUNK):
                    if block != expected.read(len(block)):
                        raise ValueError('Decoded patch differs from translated ISO')
                if expected.read(1):
                    raise ValueError('Decoded patch is shorter than translated ISO')
            if process.wait() != 0:
                raise ValueError('xdelta3 failed to decode the patch')
        except BaseException:
            if process.poll() is None:
                process.kill()
            process.wait()
            raise


def create_patch(executable, version, source, supported):
    target, build_report = validate_target(source, supported)
    output = ROOT / 'build'
    patch = output / PATCH_NAME
    report_path = output / 'en_patch_report.json'
    # Keep the last verified patch intact if encoding or verification fails.
    with tempfile.TemporaryDirectory(prefix='.xdelta-', dir=output) as directory:
        pending = Path(directory) / PATCH_NAME
        options = ['-e', '-9', '-S', 'none', '-D', '-A=']
        major, minor = map(int, re.search(r'version (\d+)\.(\d+)', version).groups())
        if (major, minor) >= (3, 2):
            options.append('-a')  # Legacy VCDIFF, usable by older xdelta3 patchers.
        print('Encoding xdelta patch...', flush=True)
        subprocess.run([executable, *options, '-s', str(source), str(target), str(pending)],
                       env=environment(), check=True)
        print('Decoding patch and comparing every byte...', flush=True)
        verify_patch(executable, source, pending, target)
        report = dict(format='VCDIFF', tool=version, encode_options=options,
                      source_boot=supported['boot'], source_bytes=supported['bytes'],
                      source_sha256=supported['sha256'], target_iso=target.name,
                      target_bytes=build_report['iso_bytes'], target_sha256=build_report['output_sha256'],
                      build_spec_sha256=build_report['spec_sha256'], patch=patch.name,
                      patch_bytes=pending.stat().st_size, patch_sha256=digest(pending),
                      verification='Decoded to stdout and compared byte-for-byte with the entire translated ISO',
                      runtime_verified=False)
        pending_report = Path(directory) / report_path.name
        pending_report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        pending.replace(patch)
        pending_report.replace(report_path)
    print(f'Built {patch}: {report["patch_bytes"]} bytes; round trip verified.', flush=True)
    return report
