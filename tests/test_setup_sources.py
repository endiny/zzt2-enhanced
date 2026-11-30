"""Reject mismatched user images before any extraction or config writes."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import setup_sources as setup


class SourceSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name); (self.root / 'manifests').mkdir()
        self.paths = {}
        self.versions = {}
        for name in ('jp', 'undub'):
            path = self.root / (name + '.iso'); path.write_bytes(name.encode())
            self.paths[name] = path
            self.versions[name] = dict(bytes=path.stat().st_size, sha256=setup.digest_file(path), boot=name)
        self.save()
        ctx = patch.object(setup, 'ROOT', self.root); ctx.start(); self.addCleanup(ctx.stop)

    def save(self):
        (self.root / 'manifests/source_versions.json').write_text(json.dumps(self.versions), encoding='utf-8')

    def test_check_only_writes_nothing(self):
        with patch.object(setup, 'run') as extract:
            result = setup.prepare(self.paths, check_only=True)
        self.assertFalse(result['wrote_files'])
        extract.assert_not_called()
        self.assertFalse((self.root / 'project.local.json').exists())

    def test_second_image_mismatch_blocks_all_extraction(self):
        self.versions['undub']['sha256'] = '0' * 64; self.save()
        with patch.object(setup, 'run') as extract:
            with self.assertRaisesRegex(ValueError, 'Unsupported source image'):
                setup.prepare(self.paths)
        extract.assert_not_called()
        self.assertFalse((self.root / 'project.local.json').exists())

    def test_existing_extraction_is_reused_without_writing_game_resources(self):
        for edition in self.paths:
            (self.root / f'manifests/{edition}.json').write_text(json.dumps(dict(
                source_sha256=self.versions[edition]['sha256'], source='old-path')), encoding='utf-8')
        with patch.object(setup, 'run') as extract:
            setup.prepare(self.paths)
        extract.assert_not_called()
        config = json.loads((self.root / 'project.local.json').read_text(encoding='utf-8'))
        self.assertEqual(config['sources']['jp']['path'], str(self.paths['jp'].resolve()))


if __name__ == '__main__':
    unittest.main()
