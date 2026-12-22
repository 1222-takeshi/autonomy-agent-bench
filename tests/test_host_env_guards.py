"""host_env の拒否分岐を固定する。docker とネットワークは使わない。"""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

from bench import host_env as host
from bench.workspace import sha256_file

DIGEST = 'sha256:' + 'a' * 64


class GuardTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.doc = host.load_catalog(host.ROOT / 'cases/catalog.json')
        self.cache = self.root / 'cache'
        self.bundle = self.cache / 'bundles/ALG-001-v1.tar'
        self.bundle.parent.mkdir(parents=True)
        self.bundle.write_bytes(b'bundle')
        self.doc['cases'][0]['artifacts']['bundle_sha256'] = sha256_file(self.bundle)
        self.hidden = self.cache / 'private/ALG-001/hidden_tests'
        self.hidden.mkdir(parents=True)
        (self.hidden / 'test.cpp').write_text('fixture')
        self.catalog = self.root / 'catalog.json'
        self.catalog.write_text(json.dumps(self.doc))
        self.output = self.root / 'local.json'
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, DIGEST + ' linux/arm64\n'))

    def check(self):
        return host.check_cache(self.doc, self.cache, ['ALG-001'])[0]

    def export(self, cache=None, **destination):
        host.export_cache(self.doc, cache or self.cache, ['ALG-001'], **destination)

    def chdir(self, path):
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(path)


class CacheGuardTests(GuardTestCase):
    def test_tree_files_requires_existing_directory(self):
        for path in (self.root / 'absent', self.catalog):
            with self.subTest(path=path.name), self.assertRaisesRegex(ValueError, 'directory is missing'):
                host.tree_files(path)

    def test_symlinked_directory_inside_hidden_tests(self):
        outside = self.root / 'outside'
        outside.mkdir()
        (outside / 'data').write_text('outside the cache')
        (self.hidden / 'linked').symlink_to(outside, target_is_directory=True)
        self.assertFalse(self.check()['ok'])
        with self.assertRaises(ValueError):
            self.export(dest=self.root / 'export')
        self.assertFalse((self.root / 'export').exists())

    def test_hidden_tests_with_only_directories(self):
        (self.hidden / 'test.cpp').rename(self.root / 'moved')
        (self.hidden / 'empty').mkdir()
        self.assertEqual(self.check()['errors'], ['hidden_tests has no regular files'])

    def test_bundle_not_a_regular_file(self):
        self.bundle.rename(self.root / 'moved')
        for kind in ('missing', 'directory'):
            with self.subTest(kind=kind):
                if kind == 'directory':
                    self.bundle.mkdir()
                self.assertEqual(self.check()['errors'], ['bundle missing or checksum mismatch'])

    def test_bundle_read_error_is_reported(self):
        with patch.object(host, 'sha256_file', side_effect=PermissionError):
            self.assertEqual(self.check()['errors'], ['bundle unavailable or symlinked'])


class ExportGuardTests(GuardTestCase):
    def test_requires_exactly_one_destination(self):
        dest, tar = self.root / 'export', self.root / 'cache.tar'
        for destination in ({}, {'dest': dest, 'tar': tar}):
            with self.subTest(destination=sorted(destination)):
                with self.assertRaisesRegex(ValueError, 'choose dest or tar'):
                    self.export(**destination)
                self.assertFalse(dest.exists() or tar.exists())

    def test_symlinked_destination(self):
        real = self.root / 'real'
        real.mkdir()
        link = self.root / 'link'
        link.symlink_to(real, target_is_directory=True)
        for destination in ({'dest': link}, {'dest': link / 'sub'}, {'tar': link / 'cache.tar'}):
            with self.subTest(destination=destination):
                with self.assertRaisesRegex(ValueError, 'symlinked path'):
                    self.export(**destination)
                self.assertEqual(list(real.iterdir()), [])

    def test_destination_is_a_file(self):
        dest = self.root / 'file'
        dest.write_text('keep')
        with self.assertRaisesRegex(ValueError, 'destination must be empty'):
            self.export(dest=dest)
        self.assertEqual(dest.read_text(), 'keep')

    def test_relative_destination_inside_source(self):
        self.chdir(self.root)
        with self.assertRaisesRegex(ValueError, 'must not overlap'):
            self.export(dest=Path('cache/export'))
        self.assertFalse((self.cache / 'export').exists())

    def test_relative_source_containing_destination(self):
        self.chdir(self.root)
        with self.assertRaisesRegex(ValueError, 'must not overlap'):
            self.export(cache=Path('cache'), dest=self.cache / 'export')
        self.assertFalse((self.cache / 'export').exists())


class RenderGuardTests(GuardTestCase):
    """docker 応答が正常でも拒否されることを確認する。"""

    def render(self, images=('ALG-001=tag',), output=None, platform=None):
        return host.render_catalog(self.catalog, output or self.output, list(images), platform, self.runner)

    def assert_rejected_before_inspect(self, message, **kwargs):
        with self.assertRaisesRegex(ValueError, message):
            self.render(**kwargs)
        self.runner.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_source_catalog_is_not_overwritten(self):
        alias = self.root / 'alias.json'
        alias.symlink_to(self.catalog)
        original = self.catalog.read_bytes()
        for output in (self.catalog, alias):
            with self.subTest(output=output.name):
                self.assert_rejected_before_inspect('cannot overwrite source catalog', output=output)
                self.assertEqual(self.catalog.read_bytes(), original)
        self.assertTrue(alias.is_symlink())

    def test_unsupported_platform_argument(self):
        self.assert_rejected_before_inspect('unsupported platform', platform='linux/riscv64')

    def test_invalid_mappings(self):
        for images in (['ALG-001='], ['ALG-001=-bad'], ['ALG-001=a', 'ALG-001=b']):
            with self.subTest(images=images):
                self.assert_rejected_before_inspect('expected unique CASE=REF', images=images)

    def test_extra_inspect_field(self):
        self.runner.return_value.stdout = DIGEST + ' linux/arm64 extra\n'
        with self.assertRaisesRegex(ValueError, 'invalid docker image identity'):
            self.render()
        self.assertFalse(self.output.exists())

    def test_invalid_rendered_catalog_is_not_written(self):
        with patch.object(host.catalog, 'validate', side_effect=[[], ['rendered invalid']]):
            with self.assertRaisesRegex(ValueError, 'rendered invalid'):
                self.render()
        self.assertFalse(self.output.exists())

    def test_temporary_file_removed_when_replace_fails(self):
        self.output.mkdir()
        with self.assertRaises(OSError):
            self.render()
        self.assertEqual(list(self.root.glob('.catalog-*')), [])


class MainGuardTests(GuardTestCase):
    def test_argument_errors_exit_with_usage(self):
        catalog = ['--catalog', str(self.catalog)]
        cache = ['--cache-dir', str(self.cache)]
        dest = ['--dest', str(self.root / 'export')]
        tar = ['--tar', str(self.root / 'cache.tar')]
        output = ['--output', str(self.output)]
        image = ['--image', 'ALG-001=tag']
        base = ['--base-image', 'ros@' + DIGEST]
        tag = ['--tag', 'native']
        invalid = {
            'no command': [],
            'no catalog': ['check-cache', *cache],
            'no cache dir': ['check-cache', *catalog],
            'no destination': ['export-cache', *catalog, *cache],
            'two destinations': ['export-cache', *catalog, *cache, *dest, *tar],
            'no output': ['render-catalog', *catalog, *image],
            'no image': ['render-catalog', *catalog, *output],
            'bad platform': ['render-catalog', *catalog, *output, *image, '--platform', 'linux/riscv64'],
            'no base image': ['build-images', *catalog, *tag],
            'no tag': ['build-images', *catalog, *base],
            'bad agent': ['build-images', *catalog, *base, *tag, '--agent', 'other'],
        }
        for label, argv in invalid.items():
            with self.subTest(label), patch.object(host.subprocess, 'run', self.runner):
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    with self.assertRaises(SystemExit) as raised:
                        host.main(argv)
                self.assertEqual(raised.exception.code, 2)
                self.assertIn('usage:', stderr.getvalue())
                self.runner.assert_not_called()

    def run_main(self, *argv):
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            return host.main(list(argv)), stderr.getvalue()

    def test_missing_catalog_does_not_print_path(self):
        code, stderr = self.run_main('check-cache', '--catalog', str(self.root / 'absent.json'),
                                     '--cache-dir', str(self.cache))
        self.assertEqual(code, 2)
        self.assertEqual(stderr, 'host-env: FileNotFoundError: operation failed (check-cache)\n')

    def test_tar_error_is_handled(self):
        with patch.object(host.tarfile, 'open', side_effect=tarfile.TarError):
            code, stderr = self.run_main('export-cache', '--catalog', str(self.catalog), '--case', 'ALG-001',
                                         '--cache-dir', str(self.cache), '--tar', str(self.root / 'cache.tar'))
        self.assertEqual(code, 2)
        self.assertEqual(stderr, 'host-env: TarError: operation failed (export-cache)\n')


if __name__ == '__main__':
    unittest.main()
