"""Patch packaging guards and real xdelta round trips on synthetic inputs."""
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import build
import iso_patch

LOCAL_TOOL = iso_patch.ROOT / 'tools/bin/xdelta3.exe'
TOOL = str(LOCAL_TOOL) if LOCAL_TOOL.is_file() else shutil.which('xdelta3')


class PatchTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        context = patch.object(iso_patch, 'ROOT', self.root)
        context.start()
        self.addCleanup(context.stop)
        (self.root / 'manifests').mkdir()
        (self.root / 'build').mkdir()
        self.source = self.root / 'original.iso'
        original = bytes(range(256)) * 1024
        self.source.write_bytes(original)
        self.target = self.root / 'build' / iso_patch.ISO_NAME
        self.target.write_bytes(original[:4000] + b'English' + original[4007:] + b'appended ELF')
        self.supported = dict(sha256=iso_patch.digest(self.source), bytes=len(original), boot='SLPS_256.06')
        self.write_json('manifests/source_versions.json', dict(jp=self.supported))
        self.write_json('manifests/jp.json', dict(source=str(self.source), source_size=len(original),
                                               source_sha256=self.supported['sha256']))
        self.write_json('build/build_report.json', dict(source_sha256=self.supported['sha256'],
                       iso_bytes=self.target.stat().st_size, output_sha256=iso_patch.digest(self.target),
                       spec_sha256='synthetic-spec'))

    def write_json(self, name, value):
        (self.root / name).write_text(json.dumps(value), encoding='utf-8')

    def test_wrong_original_same_size_rejected(self):
        self.source.write_bytes(b'x' * self.supported['bytes'])
        with self.assertRaisesRegex(ValueError, 'Original JP ISO SHA256/size'):
            iso_patch.validate_inputs()

    def test_manifest_cannot_override_supported_version(self):
        self.write_json('manifests/jp.json', dict(source=str(self.source), source_size=1, source_sha256='wrong'))
        with self.assertRaisesRegex(ValueError, 'manifest differs'):
            iso_patch.validate_inputs()

    def test_stale_target_report_rejected(self):
        self.target.write_bytes(b'wrong ISO')
        with self.assertRaisesRegex(ValueError, 'Translated ISO SHA256/size'):
            iso_patch.validate_target(self.source, self.supported)

    def test_missing_tool_has_installation_hint(self):
        with self.assertRaisesRegex(ValueError, 'xdelta3 not found'):
            iso_patch.find_xdelta(self.root / 'absent.exe')

    def test_failed_encoder_preserves_previous_patch(self):
        path = self.root / 'build' / iso_patch.PATCH_NAME
        path.write_bytes(b'previous verified patch')
        with patch.object(iso_patch.subprocess, 'run', side_effect=OSError('encoder failed')):
            with self.assertRaises(OSError):
                iso_patch.create_patch('missing', 'Xdelta version 3.1.0', self.source, self.supported)
        self.assertEqual(path.read_bytes(), b'previous verified patch')
        self.assertFalse(list((self.root / 'build').glob('.xdelta-*')))

    @unittest.skipUnless(TOOL, 'Install xdelta3 for the real encoder/decoder integration test')
    def test_real_round_trip_and_corrupt_patch_rejected(self):
        executable, version = iso_patch.find_xdelta(TOOL)
        report = iso_patch.create_patch(executable, version, self.source, self.supported)
        delta = self.root / 'build' / iso_patch.PATCH_NAME
        self.assertEqual(delta.read_bytes()[:3], b'\xd6\xc3\xc4')
        self.assertEqual(report['patch_sha256'], hashlib.sha256(delta.read_bytes()).hexdigest())
        self.assertEqual(report['target_sha256'], iso_patch.digest(self.target))
        self.assertFalse(report['runtime_verified'])
        self.assertEqual(len(list(self.root.rglob('*.iso'))), 2)
        delta.write_bytes(delta.read_bytes()[:12])
        with self.assertRaises(ValueError):
            iso_patch.verify_patch(executable, self.source, delta, self.target)

    def test_reuse_preflight_never_builds_or_encodes(self):
        with patch.object(sys, 'argv', ['build.py', '--target', 'patch', '--reuse-iso', '--preflight']), \
                patch.object(iso_patch, 'find_xdelta', return_value=('tool', 'Xdelta version 3.1.0')), \
                patch.object(build.subprocess, 'run') as run, \
                patch.object(iso_patch, 'create_patch') as create:
            build.main()
        run.assert_not_called()
        create.assert_not_called()

    def test_patch_build_runs_compile_and_iso_before_packaging(self):
        events = []
        with patch.object(sys, 'argv', ['build.py', '--target', 'patch']), \
                patch.object(iso_patch, 'find_xdelta', return_value=('tool', 'Xdelta version 3.1.0')), \
                patch.object(build.subprocess, 'run', side_effect=lambda *a, **k: events.append(a[0])), \
                patch.object(iso_patch, 'create_patch', side_effect=lambda *a: events.append('patch')):
            build.main()
        self.assertEqual(len(events), 3)
        self.assertTrue(events[0][3].endswith('en_catalog.py'))
        self.assertTrue(events[1][3].endswith('build_chapter1.py'))
        self.assertEqual(events[2], 'patch')


if __name__ == '__main__':
    unittest.main()
