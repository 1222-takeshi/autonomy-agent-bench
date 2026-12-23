"""export が途中で失敗しても部分出力を残さず、読取りエラーを失敗にすることを固定する。

失敗は mock で注入するので、root でも同じ結果になる。
"""
import builtins
import contextlib
import errno
import io
import os
from pathlib import Path
import tarfile
import unittest
from unittest.mock import patch

from bench import host_env as host
from test_host_env_guards import GuardTestCase

# 出力先の 3 通り: 未作成の dest、既存の空 dest、tar。
OUTPUTS = ('new dest', 'empty dest', 'tar')


def names(root):
    return sorted(path.relative_to(root).as_posix() for path in root.rglob('*'))


class PartialExportTestCase(GuardTestCase):
    def setUp(self):
        super().setUp()
        (self.hidden / 'test_b.cpp').write_text('second')
        (self.hidden / 'sub').mkdir()
        (self.hidden / 'sub/test_c.cpp').write_text('nested')
        self.out = self.root / 'out'
        self.out.mkdir()

    def destination(self, output):
        """subTest ごとに別の出力先を作る。"""
        parent = self.out / output.replace(' ', '-')
        parent.mkdir()
        if output == 'tar':
            return {'tar': parent / 'cache.tar'}
        if output == 'empty dest':
            (parent / 'dest').mkdir()
        return {'dest': parent / 'dest'}

    def assert_fails_without_residue(self, expected, injection, outputs=OUTPUTS):
        for output in outputs:
            with self.subTest(output=output):
                destination = self.destination(output)
                before = names(self.root)
                with injection(), self.assertRaises(expected):
                    self.export(**destination)
                self.assertEqual(names(self.root), before)


class MidwayFailureTests(PartialExportTestCase):
    """コピー・tar 書込みの途中失敗 (P6)。"""

    def fail_on_second_file(self, error):
        real_copy, real_add = host.shutil.copyfileobj, tarfile.TarFile.addfile

        def copy(source, output, *args):
            if source.name.endswith('test_b.cpp'):
                raise error
            return real_copy(source, output, *args)

        def add(archive, info, *args):
            if info.name.endswith('test_b.cpp'):
                raise error
            return real_add(archive, info, *args)

        @contextlib.contextmanager
        def injection():
            with patch.object(host.shutil, 'copyfileobj', copy), patch.object(tarfile.TarFile, 'addfile', add):
                yield
        return injection

    def test_no_space_leaves_no_output(self):
        self.assert_fails_without_residue(OSError, self.fail_on_second_file(OSError(errno.ENOSPC, 'full')))

    def test_interrupt_leaves_no_output(self):
        self.assert_fails_without_residue(KeyboardInterrupt, self.fail_on_second_file(KeyboardInterrupt()))

    def test_new_destination_parents_may_remain_but_not_the_destination(self):
        dest = self.out / 'a/b/dest'
        with self.fail_on_second_file(OSError(errno.ENOSPC, 'full'))(), self.assertRaises(OSError):
            self.export(dest=dest)
        self.assertFalse(dest.exists())
        self.assertEqual([path for path in self.out.rglob('*') if not path.is_dir()], [])


class UnreadableSourceTests(PartialExportTestCase):
    def fail_open(self, fail_read=False):
        real_open = builtins.open

        def opener(path, *args, **kwargs):
            if str(path).endswith('sub/test_c.cpp'):
                if not fail_read:
                    raise PermissionError(errno.EACCES, 'denied')
                stream = real_open(path, *args, **kwargs)

                def read(*unused):
                    raise OSError(errno.EIO, 'io error')
                stream.read = read
                return stream
            return real_open(path, *args, **kwargs)

        return lambda: patch.object(builtins, 'open', opener)

    def test_unreadable_file_fails_check_and_export(self):
        """P11 / P12: 開けない、または読み切れないファイルがある cache。"""
        for fail_read in (False, True):
            with self.subTest(fail_read=fail_read), self.fail_open(fail_read)():
                self.assertEqual(self.check()['errors'], ['hidden_tests unavailable or unsafe'])
        self.assert_fails_without_residue(ValueError, self.fail_open())

    def fail_scandir_after_check(self):
        """検査の後で sub/ が列挙できなくなる (P7)。"""
        real_scandir, real_check = os.scandir, host.check_cache
        locked = self.hidden / 'sub'

        def scandir(path='.'):
            if Path(path) == locked:
                raise PermissionError(errno.EACCES, 'denied')
            return real_scandir(path)

        @contextlib.contextmanager
        def injection():
            with patch.object(host.os, 'scandir', real_scandir):
                def check(*args, **kwargs):
                    results = real_check(*args, **kwargs)
                    host.os.scandir = scandir  # 外側の patch が元に戻す
                    return results
                with patch.object(host, 'check_cache', check):
                    yield
        return injection

    def test_enumeration_error_after_check_fails(self):
        self.assert_fails_without_residue(PermissionError, self.fail_scandir_after_check())

    def test_cli_reports_failure(self):
        dest = self.out / 'dest'
        with self.fail_open()(), contextlib.redirect_stderr(io.StringIO()) as stderr:
            code = host.main(['export-cache', '--catalog', str(self.catalog), '--case', 'ALG-001',
                              '--cache-dir', str(self.cache), '--dest', str(dest)])
        self.assertEqual(code, 2)
        self.assertEqual(stderr.getvalue(), 'host-env: ValueError: operation failed (export-cache)\n')
        self.assertFalse(dest.exists())


class PublishTests(PartialExportTestCase):
    """成功時の公開と、公開時に他者の出力を壊さないこと。"""

    def test_success_leaves_only_the_output(self):
        for output in OUTPUTS:
            with self.subTest(output=output):
                destination = self.destination(output)
                target = destination.get('tar') or destination['dest']
                inode = target.stat().st_ino if output == 'empty dest' else None
                self.export(**destination)
                self.assertEqual(os.listdir(target.parent), [target.name])
                if output == 'tar':
                    self.assertEqual(target.stat().st_mode & 0o777, 0o600)
                    continue
                self.assertEqual(sorted(os.listdir(target)), ['bundles', 'private'])
                self.assertEqual(target.stat().st_mode & 0o777, 0o700)
                self.assertTrue(host.check_cache(self.doc, target, ['ALG-001'])[0]['ok'])
                if inode is not None:
                    # mount point でも使えるよう、既存の dest は置き換えない。
                    self.assertEqual(target.stat().st_ino, inode)

    def test_tar_created_during_export_is_kept(self):
        tar = self.out / 'cache.tar'
        real_add = tarfile.TarFile.addfile

        def add(archive, info, *args):
            tar.write_text('other')
            return real_add(archive, info, *args)

        with patch.object(tarfile.TarFile, 'addfile', add), self.assertRaises(FileExistsError):
            self.export(tar=tar)
        self.assertEqual(tar.read_text(), 'other')
        self.assertEqual(os.listdir(self.out), ['cache.tar'])

    def test_tar_publish_failure_leaves_nothing(self):
        with patch.object(host.os, 'replace', side_effect=OSError(errno.EIO, 'io error')):
            with self.assertRaises(OSError):
                self.export(tar=self.out / 'cache.tar')
        self.assertEqual(os.listdir(self.out), [])

    def test_second_rename_failure_rolls_back_the_first(self):
        real_rename = os.rename

        def rename(source, target):
            if Path(target).name == 'private':
                raise OSError(errno.EIO, 'io error')
            return real_rename(source, target)

        self.assert_fails_without_residue(OSError, lambda: patch.object(host.os, 'rename', rename),
                                          outputs=('new dest', 'empty dest'))

    def test_interrupt_right_after_a_rename_rolls_it_back(self):
        real_rename = os.rename

        for top in ('bundles', 'private'):
            def rename(source, target):
                real_rename(source, target)
                if Path(target).name == top and Path(source).parent.name.startswith('.export-'):
                    raise KeyboardInterrupt

            with self.subTest(top=top):
                dest = self.out / top
                with patch.object(host.os, 'rename', rename), self.assertRaises(KeyboardInterrupt):
                    self.export(dest=dest)
                self.assertFalse(dest.exists())

    def test_interrupt_while_publishing_tar_leaves_nothing(self):
        with patch.object(host.os, 'replace', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.export(tar=self.out / 'cache.tar')
        self.assertEqual(os.listdir(self.out), [])

    def test_tar_is_staged_next_to_the_output(self):
        """別の filesystem への --tar が EXDEV にならない。"""
        real_replace, sources = os.replace, []

        def replace(source, target):
            sources.append(Path(source))
            return real_replace(source, target)

        with patch.object(host.os, 'replace', replace):
            self.export(tar=self.out / 'cache.tar')
        self.assertEqual([source.parent.parent for source in sources], [self.out])

    def test_file_created_at_destination_during_export_is_not_touched(self):
        dest = self.out / 'dest'
        real_entries = host.tree_entries

        def entries(path):
            if not dest.exists():
                dest.write_text('other')
                dest.chmod(0o644)
            return real_entries(path)

        with patch.object(host, 'tree_entries', entries), patch.object(host, 'check_cache', return_value=[]):
            with self.assertRaises(FileExistsError):
                self.export(dest=dest)
        self.assertEqual((dest.read_text(), dest.stat().st_mode & 0o777), ('other', 0o644))

    def test_content_added_to_destination_during_export_is_kept(self):
        dest = self.out / 'dest'
        real_copy = host.shutil.copyfileobj

        def copy(source, output, *args):
            (dest / 'private').mkdir(exist_ok=True)
            (dest / 'private/other').write_text('other')
            return real_copy(source, output, *args)

        with patch.object(host.shutil, 'copyfileobj', copy), self.assertRaisesRegex(ValueError, 'must be empty'):
            self.export(dest=dest)
        self.assertEqual(names(dest), ['private', 'private/other'])


if __name__ == '__main__':
    unittest.main()
