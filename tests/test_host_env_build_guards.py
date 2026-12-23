"""build_images の拒否分岐と INT-001 の dry-run を固定する。docker とネットワークは使わない。"""
import contextlib
import copy
import io
import json
from pathlib import Path
import shlex
import unittest
from unittest.mock import patch

from bench import host_env as host
from test_host_env_guards import DIGEST, GuardTestCase

BASE = 'ros@' + DIGEST


class BuildImagesTestCase(GuardTestCase):
    """runner は後段まで成功する応答を返す。拒否が無ければ例外なしで通る。"""

    def build(self, identifiers=('ALG-001',), *, base=BASE, tag='native', catalog=None, **kwargs):
        kwargs.setdefault('write_catalog', self.output)
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            host.build_images(catalog or self.catalog, base, tag, list(identifiers),
                              runner=self.runner, **kwargs)
        return stdout.getvalue()

    def assert_rejected(self, message, **kwargs):
        original = self.catalog.read_bytes()
        for dry_run in (False, True):
            with self.subTest(dry_run=dry_run):
                self.runner.reset_mock()
                with contextlib.redirect_stdout(io.StringIO()) as stdout:
                    with self.assertRaisesRegex(ValueError, message):
                        self.build(dry_run=dry_run, **kwargs)
                self.runner.assert_not_called()
                self.assertEqual(stdout.getvalue(), '')
                self.assertFalse(self.output.exists())
                self.assertEqual(self.catalog.read_bytes(), original)


class BuildImagesGuardTests(BuildImagesTestCase):
    def test_base_image_must_end_with_full_digest(self):
        for base in ('ros:humble', BASE[:-1], BASE + 'a', BASE + ' --pull', BASE + '\n'):
            with self.subTest(base=base):
                self.assert_rejected('base image must be digest-pinned', base=base)

    def test_invalid_tag(self):
        for tag in ('', '-bad', '.bad', 'a b', 'a/b', 'a:b', 'native\n', 'a' * 129):
            with self.subTest(tag=tag):
                self.assert_rejected('invalid tag', tag=tag)

    def test_longest_tag_is_accepted(self):
        self.build(tag='a' * 128)
        self.assertIn('aab/ros-humble-cpp:' + 'a' * 128, self.runner.call_args_list[0].args[0])

    def test_unsupported_agent(self):
        for agents in (['other'], [''], ['codex', 'other']):
            with self.subTest(agents=agents):
                self.assert_rejected('unsupported agent', agents=agents)

    def test_case_without_build_environment(self):
        extra = copy.deepcopy(self.doc['cases'][0])
        extra['id'] = 'ALG-003'
        self.doc['cases'].append(extra)
        self.catalog.write_text(json.dumps(self.doc))
        for identifiers in (['ALG-003'], ['ALG-001', 'ALG-003']):
            with self.subTest(identifiers=identifiers):
                self.assert_rejected('no build environment for case', identifiers=identifiers)

    def test_source_catalog_is_not_overwritten(self):
        # build より前に拒否する。後段の render_catalog の同じ拒否では不足。
        alias = self.root / 'alias.json'
        alias.symlink_to(self.catalog)
        self.chdir(self.root)
        for source, output in ((self.catalog, self.catalog), (self.catalog, alias),
                               (alias, self.catalog), (self.catalog, 'catalog.json'),
                               (Path('catalog.json'), self.catalog)):
            with self.subTest(source=str(source), output=str(output)):
                self.assert_rejected('cannot overwrite source catalog', catalog=source, write_catalog=output)

    def test_int_001_requires_specs_directory(self):
        for identifiers in (['INT-001'], ['ALG-001', 'INT-001']):
            with self.subTest(identifiers=identifiers):
                self.assert_rejected('INT-001 requires autoware specs directory', identifiers=identifiers)


class BuildImagesDryRunTests(BuildImagesTestCase):
    def test_int_001_uses_placeholder_context_without_staging(self):
        specs = self.root / 'specs'
        specs.mkdir()
        (specs / 'package.xml').write_text('fixture')
        with patch.object(host.tempfile, 'TemporaryDirectory', side_effect=AssertionError('staged')), \
                patch.object(host.shutil, 'copytree', side_effect=AssertionError('copied')):
            lines = self.build(['ALG-001', 'INT-001'], agents=['codex'], autoware_specs_dir=specs,
                               dry_run=True).splitlines()
        self.runner.assert_not_called()
        self.assertFalse(self.output.exists())
        note = '# INT-001: stage Dockerfile + autoware_component_interface_specs in temporary context'
        self.assertEqual(lines.count(note), 1)
        # 注記は INT-001 の build の直前に出る。
        self.assertEqual(lines.index(note), 2)
        commands = [shlex.split(line) for line in lines if line != note]
        env = host.ROOT / 'cases/env'
        self.assertEqual([command[-1] for command in commands],
                         [str(env / 'ros-humble-cpp'), str(env / 'agent-codex'),
                          '<temporary-int-001-context>', str(env / 'agent-codex')])
        self.assertEqual(commands[2], ['docker', 'build', '--build-arg', 'BASE_IMAGE=' + BASE,
                                       '-t', 'aab/int-001:native', '<temporary-int-001-context>'])


if __name__ == '__main__':
    unittest.main()
