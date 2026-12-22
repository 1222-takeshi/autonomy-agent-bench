"""export_cache の出力先に '..' などがあっても、重なりと symlink の拒否が効くことを固定する。"""
from pathlib import Path
import tarfile
import unittest

from bench import host_env as host
from test_host_env_guards import GuardTestCase

KINDS = ('dest', 'tar')
BASE = 'ros@sha256:' + 'b' * 64


def snapshot(root):
    return {path.relative_to(root).as_posix(): (path.lstat().st_mode,
                                                path.read_bytes() if path.is_file() else None)
            for path in sorted(root.rglob('*'))}


class ExportPathTests(GuardTestCase):
    def setUp(self):
        super().setUp()
        (self.root / 'other').mkdir()
        self.before = snapshot(self.cache)

    def assert_rejected(self, message, kind, path):
        with self.subTest(kind=kind, path=str(path)):
            # 直前に取り直し、他の subTest の失敗を持ち越さない。
            before = snapshot(self.cache)
            with self.assertRaisesRegex(ValueError, message):
                self.export(**{kind: path})
            self.assertEqual(snapshot(self.cache), before)

    def assert_exported(self, kind, path, written):
        self.export(**{kind: path})
        if kind == 'dest':
            names = set(snapshot(written))
        else:
            with tarfile.open(written) as archive:
                names = set(archive.getnames())
        self.assertIn('private/ALG-001/hidden_tests/test.cpp', names)
        self.assertEqual(snapshot(self.cache), self.before)

    def test_dotdot_into_cache_is_rejected(self):
        for kind in KINDS:
            for middle in ('other', 'missing'):
                if middle == 'missing':
                    middle = f'missing-{kind}'
                self.assert_rejected('must not overlap', kind, self.root / middle / f'../cache/out-{kind}-{middle}')
        self.assertEqual(list(self.root.glob('missing*')), [])

    def test_relative_dotdot_into_cache_is_rejected(self):
        self.chdir(self.root / 'other')
        for kind in KINDS:
            self.assert_rejected('must not overlap', kind, '../cache/out')

    def test_double_slash_into_cache_is_rejected(self):
        for kind in KINDS:
            self.assert_rejected('must not overlap', kind, f'/{self.cache}/out')

    def test_symlink_before_or_after_dotdot_is_rejected(self):
        elsewhere = self.root / 'elsewhere'
        elsewhere.mkdir()
        (self.root / 'into_cache').symlink_to(self.cache, target_is_directory=True)
        (self.root / 'into_elsewhere').symlink_to(elsewhere, target_is_directory=True)
        for kind in KINDS:
            for link in ('into_cache', 'into_elsewhere'):
                # '..' より前の symlink は、字句的に消してはならない。
                name = f'out-{kind}-{link}'
                self.assert_rejected('symlinked path', kind, self.root / link / '..' / name)
                # 存在しない要素を挟むと、解決前のパスでは後ろの symlink が見えない。
                self.assert_rejected('symlinked path', kind,
                                     self.root / f'missing-{kind}-{link}' / '..' / link / name)
        self.assertEqual(list(elsewhere.iterdir()), [])
        self.assertEqual(list(self.root.glob('missing*')) + list(self.root.glob('out*')), [])

    def test_dotdot_outside_cache_is_accepted(self):
        for kind in KINDS:
            for index, middle in enumerate(('other', 'cache', 'missing')):
                name = f'{kind}-{index}'
                with self.subTest(kind=kind, middle=middle):
                    self.assert_exported(kind, self.root / middle / '..' / name, self.root / name)
        self.assertFalse((self.root / 'missing').exists())

    def test_relative_outputs_are_accepted(self):
        for cwd, prefix in ((self.root, ''), (self.root / 'other', '../'), (self.cache, '../')):
            self.chdir(cwd)
            for kind in KINDS:
                name = f'{kind}-from-{cwd.name}'
                with self.subTest(kind=kind, cwd=cwd.name):
                    self.assert_exported(kind, prefix + name, self.root / name)

    def test_cache_dir_with_missing_component_reads_the_exported_source(self):
        # '..' の解決は検査と export の source (resolve) で一致する。
        cache = self.root / 'missing' / '..' / 'cache'
        self.assertTrue(host.check_cache(self.doc, cache, ['ALG-001'])[0]['ok'])
        self.export(cache, dest=self.root / 'export')
        self.assertTrue((self.root / 'export/private/ALG-001/hidden_tests/test.cpp').is_file())
        with self.assertRaisesRegex(ValueError, 'must not overlap'):
            self.export(cache, dest=self.cache / 'out')
        self.assertEqual(snapshot(self.cache), self.before)

    def test_render_catalog_cannot_overwrite_source_through_dotdot(self):
        original = self.catalog.read_bytes()
        for output in (self.root / 'other/../catalog.json', self.root / 'missing/../catalog.json',
                       f'/{self.catalog}'):
            with self.subTest(output=str(output)):
                with self.assertRaisesRegex(ValueError, 'cannot overwrite source catalog'):
                    host.render_catalog(self.catalog, output, ['ALG-001=a'], runner=self.runner)
                self.assertEqual(self.catalog.read_bytes(), original)
            with self.subTest(write_catalog=str(output)):
                with self.assertRaisesRegex(ValueError, 'cannot overwrite source catalog'):
                    host.build_images(self.catalog, BASE, 'native', ['ALG-001'],
                                      write_catalog=output, runner=self.runner)
                self.runner.assert_not_called()

    def make_specs(self):
        specs = self.root / 'specs'
        specs.mkdir()
        (specs / 'package.xml').write_text('fixture')
        (self.root / 'file').write_text('not a directory')
        return specs

    def test_build_copies_the_specs_directory_it_checked(self):
        self.make_specs()
        for middle in ('other', 'missing', 'file'):
            with self.subTest(middle=middle):
                staged = []

                def runner(command, **kwargs):
                    stage = Path(command[-1]) / 'autoware_component_interface_specs'
                    staged.append((stage / 'package.xml').read_text())

                host.build_images(self.catalog, BASE, 'native', ['INT-001'],
                                  autoware_specs_dir=self.root / middle / '../specs', runner=runner)
                self.assertEqual(staged, ['fixture'])

    def test_build_rejects_symlinked_specs_behind_dotdot_before_building(self):
        (self.root / 'linked').symlink_to(self.make_specs(), target_is_directory=True)
        for path in ('linked/../specs', 'missing/../linked'):
            with self.subTest(path=path):
                with self.assertRaisesRegex(ValueError, 'symlinked path'):
                    host.build_images(self.catalog, BASE, 'native', ['ALG-001', 'INT-001'],
                                      autoware_specs_dir=self.root / path, runner=self.runner)
                self.runner.assert_not_called()


if __name__ == '__main__':
    unittest.main()
