"""独立ホスト用CLIの正常・境界・異常・回帰検証。"""
import contextlib
import copy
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


class HostEnvTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.doc = host.load_catalog(host.ROOT / 'cases/catalog.json')
        self.cache = self.root / 'cache'
        for case in self.doc['cases']:
            identifier = case['id']
            bundle = self.cache / 'bundles' / f'{identifier}-v1.tar'
            bundle.parent.mkdir(parents=True, exist_ok=True)
            bundle.write_bytes(identifier.encode())
            case['artifacts']['bundle_sha256'] = sha256_file(bundle)
            hidden = self.cache / 'private' / identifier / 'hidden_tests'
            hidden.mkdir(parents=True)
            (hidden / 'test.cpp').write_text('test fixture')
            (hidden.parent / 'reference.patch').write_text('must not export')
        self.catalog = self.root / 'catalog.json'
        self.catalog.write_text(json.dumps(self.doc))
        self.output = self.root / 'local.json'
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, 'sha256:' + 'a'*64 + ' linux/arm64\n'))

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()):
            code = host.main(list(args))
        return code, output.getvalue()

    def test_cache_all_and_json(self):
        self.assertTrue(all(item['ok'] for item in host.check_cache(self.doc, self.cache)))
        code, output = self.cli('check-cache', '--catalog', str(self.catalog), '--cache-dir', str(self.cache), '--json')
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(output)), 4)

    def test_selection_unknown_draft_duplicate(self):
        self.assertEqual(len(host.select_cases(self.doc, ['ALG-001', 'ALG-001'])), 1)
        for identifier in ('UNKNOWN', 'ALG-001'):
            doc = copy.deepcopy(self.doc)
            doc['cases'][0]['status'] = 'draft'
            with self.assertRaises(ValueError):
                host.select_cases(doc, [identifier])
        self.assertEqual(self.cli('check-cache', '--catalog', str(self.catalog), '--cache-dir', str(self.cache), '--case', 'UNKNOWN')[0], 2)

    def test_cache_missing_corrupt_and_empty(self):
        bundle = self.cache / 'bundles/ALG-001-v1.tar'
        bundle.write_text('corrupt')
        self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-001'])[0]['ok'])
        self.assertEqual(self.cli('check-cache', '--catalog', str(self.catalog), '--cache-dir', str(self.cache))[0], 1)
        self.assertFalse(host.check_cache(self.doc, self.root / 'absent')[0]['ok'])
        (self.cache / 'private/ALG-002/hidden_tests/test.cpp').rename(self.root / 'saved')
        self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-002'])[0]['ok'])

    def test_cache_symlinks_and_special_files(self):
        for relative in ('bundles/ALG-001-v1.tar', 'private/ALG-001/hidden_tests', 'private/ALG-001'):
            with self.subTest(relative=relative):
                path = self.cache / relative
                saved = path.with_name(path.name + '-saved')
                path.rename(saved)
                path.symlink_to(saved, target_is_directory=saved.is_dir())
                self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-001'])[0]['ok'])
                path.unlink()
                saved.rename(path)
        hidden = self.cache / 'private/ALG-001/hidden_tests'
        (hidden / 'nested').mkdir()
        (hidden / 'nested/link').symlink_to(self.root / 'missing')
        self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-001'])[0]['ok'])
        with self.assertRaises(ValueError):
            host.export_cache(self.doc, self.cache, dest=self.root / 'export')

    def test_export_directory_minimal_permissions_and_roundtrip(self):
        dest = self.root / 'export'
        host.export_cache(self.doc, self.cache, ['ALG-001'], dest=dest)
        self.assertTrue(host.check_cache(self.doc, dest, ['ALG-001'])[0]['ok'])
        self.assertEqual(len(list(dest.rglob('*.patch'))), 0)
        self.assertFalse((dest / 'bundles/ALG-002-v1.tar').exists())
        for entry in (dest / 'private', *(dest / 'private').rglob('*')):
            self.assertEqual(entry.stat().st_mode & 0o777, 0o700 if entry.is_dir() else 0o600)
        with self.assertRaises(ValueError):
            host.export_cache(self.doc, self.cache, dest=dest)

    def test_unreadable_hidden_child_rejects_cache(self):
        hidden = self.cache / 'private/ALG-001/hidden_tests'
        child = hidden / 'unreadable'
        child.mkdir()
        (child / 'test.cpp').write_text('nested fixture')
        self.addCleanup(child.chmod, 0o700)
        child.chmod(0)
        if os.access(child, os.R_OK | os.X_OK):
            self.skipTest('directory permissions are bypassed by this user')
        with self.assertRaises(PermissionError):
            host.tree_files(hidden)
        self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-001'])[0]['ok'])
        with self.assertRaises(ValueError):
            host.export_cache(self.doc, self.cache, ['ALG-001'], dest=self.root / 'export')
        with self.assertRaises(PermissionError):
            host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['INT-001'],
                              autoware_specs_dir=hidden, runner=self.runner)
        self.runner.assert_not_called()

    def test_export_tar_minimal_and_no_overwrite(self):
        output = self.root / 'cache.tar'
        host.export_cache(self.doc, self.cache, ['ALG-001'], tar=output)
        with tarfile.open(output) as archive:
            members = archive.getmembers()
            self.assertEqual(set(archive.getnames()), {'bundles/ALG-001-v1.tar', 'private', 'private/ALG-001', 'private/ALG-001/hidden_tests', 'private/ALG-001/hidden_tests/test.cpp'})
            for member in members:
                self.assertEqual(member.mode, 0o700 if member.isdir() else 0o600)
                self.assertEqual((member.uname, member.gname), ('', ''))
        with self.assertRaises(ValueError):
            host.export_cache(self.doc, self.cache, tar=output)
        with self.assertRaises(ValueError):
            host.export_cache(self.doc, self.cache, dest=self.cache / 'export')

    def test_render_only_runtime_changes(self):
        result = host.render_catalog(self.catalog, self.output, ['ALG-001=grader:local'], 'linux/arm64', self.runner)
        expected = copy.deepcopy(self.doc)
        expected['cases'][0]['runtime'].update(image='aab/ros-humble-cpp@sha256:'+'a'*64, platform='linux/arm64')
        self.assertEqual(result, expected)
        self.assertEqual(json.loads(self.output.read_text()), expected)
        self.assertEqual(json.loads(self.catalog.read_text()), self.doc)
        self.assertIn('{{.Id}} {{.Os}}/{{.Architecture}}', self.runner.call_args.args[0])

    def test_render_invalid_output_never_written(self):
        for response in ('bad linux/arm64', 'sha256:'+'a'*64+' linux/riscv64', 'sha256:'+'a'*64+' linux/amd64', ''):
            self.runner.return_value.stdout = response
            with self.assertRaises(ValueError):
                host.render_catalog(self.catalog, self.output, ['ALG-001=tag'], 'linux/arm64', self.runner)
            self.assertFalse(self.output.exists())
        for mappings in ([], ['bad'], ['UNKNOWN=tag'], ['ALG-001='], ['ALG-001=-bad'], ['ALG-001=a', 'ALG-001=b']):
            with self.assertRaises(ValueError):
                host.render_catalog(self.catalog, self.output, mappings, runner=self.runner)
        with self.assertRaises(ValueError):
            host.render_catalog(self.catalog, self.catalog, ['ALG-001=tag'], runner=self.runner)
        alias = self.root / 'alias.json'
        alias.symlink_to(self.catalog)
        with self.assertRaises(ValueError):
            host.render_catalog(self.catalog, alias, ['ALG-001=tag'], runner=self.runner)

    def test_build_commands_and_write_catalog(self):
        host.build_images(self.catalog, 'ros:humble@sha256:'+'b'*64, 'native', ['ALG-001'], ['claude', 'codex', 'opencode'], write_catalog=self.output, runner=self.runner)
        calls = [call.args[0] for call in self.runner.call_args_list]
        self.assertEqual(len(calls), 5)
        self.assertIn('aab/ros-humble-cpp:native', calls[0])
        self.assertIn('BASE_IMAGE=aab/ros-humble-cpp:native', calls[1])
        self.assertIn('aab/agent-opencode:alg-001-native', calls[3])
        self.assertEqual(json.loads(self.output.read_text())['cases'][0]['runtime']['platform'], 'linux/arm64')

    def test_build_and_render_tagged_and_registry_port_images(self):
        for ref, repository in (
            ('aab/ros-humble-cpp:previous', 'aab/ros-humble-cpp'),
            ('localhost:5000/aab/ros-humble-cpp:v1', 'localhost:5000/aab/ros-humble-cpp'),
            ('localhost:5000/aab/ros-humble-cpp', 'localhost:5000/aab/ros-humble-cpp'),
        ):
            with self.subTest(ref=ref):
                self.doc['cases'][0]['runtime']['image'] = ref + '@sha256:' + 'b'*64
                self.catalog.write_text(json.dumps(self.doc))
                self.runner.reset_mock()
                host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['ALG-001'],
                                  write_catalog=self.output, runner=self.runner)
                command = self.runner.call_args_list[0].args[0]
                self.assertEqual(command[command.index('-t') + 1], repository + ':native')
                rendered = json.loads(self.output.read_text())
                self.assertEqual(rendered['cases'][0]['runtime']['image'],
                                 repository + '@sha256:' + 'a'*64)

    def test_build_int_staging(self):
        specs = self.root / 'specs'
        specs.mkdir()
        (specs / 'package.xml').write_text('fixture')
        original = set((host.ROOT / 'cases/env/int-001').iterdir())
        def inspect_stage(command, **kwargs):
            stage = Path(command[-1])
            self.assertTrue((stage / 'Dockerfile').is_file())
            self.assertEqual((stage / 'autoware_component_interface_specs/package.xml').read_text(), 'fixture')
        host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['INT-001'], autoware_specs_dir=specs, runner=inspect_stage)
        self.assertEqual(set((host.ROOT / 'cases/env/int-001').iterdir()), original)
        (specs / 'link').symlink_to(self.root / 'missing')
        with self.assertRaises(ValueError):
            host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['INT-001'], autoware_specs_dir=specs, runner=self.runner)
        self.runner.assert_not_called()

    def test_build_dry_run_and_invalid(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['ALG-002', 'FEAT-001'], ['codex'], write_catalog=self.output, dry_run=True, runner=self.runner)
        self.assertEqual(output.getvalue().count('docker build'), 4)
        self.runner.assert_not_called()
        self.assertFalse(self.output.exists())
        for base, tag, cases in [('ros:humble', 'ok', ['ALG-001']), ('ros@sha256:'+'b'*64, '-bad', ['ALG-001']), ('ros@sha256:'+'b'*64, 'ok', ['INT-001'])]:
            with self.assertRaises(ValueError):
                host.build_images(self.catalog, base, tag, cases, runner=self.runner)

    def test_cli_export_render_build_routes(self):
        args = ['--catalog', str(self.catalog)]
        self.assertEqual(self.cli('export-cache', *args, '--cache-dir', str(self.cache), '--dest', str(self.root / 'cli-export'), '--case', 'ALG-001')[0], 0)
        with patch.object(host.subprocess, 'run', self.runner):
            self.assertEqual(self.cli('render-catalog', *args, '--output', str(self.output), '--image', 'ALG-001=tag')[0], 0)
            self.assertEqual(self.cli('build-images', *args, '--base-image', 'ros@sha256:'+'b'*64, '--tag', 'native', '--case', 'ALG-001', '--agent', 'codex', '--dry-run')[0], 0)
        self.assertEqual(self.runner.call_count, 1)

    def test_invalid_catalog_special_files_and_empty_destination(self):
        import os
        os.mkfifo(self.cache / 'private/ALG-001/hidden_tests/fifo')
        self.assertFalse(host.check_cache(self.doc, self.cache, ['ALG-001'])[0]['ok'])
        dest = self.root / 'empty'
        dest.mkdir(mode=0o755)
        host.export_cache(self.doc, self.cache, ['ALG-002'], dest=dest)
        self.assertEqual(dest.stat().st_mode & 0o777, 0o700)
        self.assertTrue(host.check_cache(self.doc, dest, ['ALG-002'])[0]['ok'])
        self.catalog.write_text('invalid json')
        with self.assertRaises(ValueError):
            host.load_catalog(self.catalog)
        draft = copy.deepcopy(self.doc)
        for case in draft['cases']:
            case['status'] = 'draft'
        with self.assertRaises(ValueError):
            host.select_cases(draft)

    def test_build_failure_does_not_render(self):
        self.runner.side_effect = subprocess.CalledProcessError(1, ['docker'])
        with self.assertRaises(subprocess.CalledProcessError):
            host.build_images(self.catalog, 'ros@sha256:'+'b'*64, 'native', ['ALG-001'], write_catalog=self.output, runner=self.runner)
        self.assertFalse(self.output.exists())
        self.runner.assert_called_once()

    def test_cli_catalog_and_docker_errors(self):
        self.catalog.write_text('{}')
        self.assertEqual(self.cli('check-cache', '--catalog', str(self.catalog), '--cache-dir', str(self.cache))[0], 2)
        self.catalog.write_text(json.dumps(self.doc))
        with patch.object(host.subprocess, 'run', side_effect=subprocess.CalledProcessError(1, ['docker'])):
            self.assertEqual(self.cli('render-catalog', '--catalog', str(self.catalog), '--output', str(self.output), '--image', 'ALG-001=tag')[0], 2)


class DockerfileTests(unittest.TestCase):
    def test_architecture_branches_execute(self):
        for agent in ('claude', 'codex', 'opencode'):
            dockerfile = (host.ROOT / f'cases/env/agent-{agent}/Dockerfile').read_text()
            self.assertIn('ARG TARGETARCH', dockerfile)
            self.assertIn('USER bench\nWORKDIR /work', dockerfile)
            script = dockerfile.split('RUN set -eu; ', 1)[1].split('    curl', 1)[0].replace('\\\n', '\n')
            for arch in ('amd64', 'x86_64', 'arm64', 'aarch64', 'invalid', ''):
                command = script + ' printf "%s %s" "$target" "$checksum"'
                result = subprocess.run(['sh', '-c', command], env={'TARGETARCH': arch, 'PATH': '/usr/bin:/bin'}, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, arch != 'invalid')
                if arch in ('arm64', 'aarch64'):
                    checksum = '9f1bb312a958178ac3e08a1cadb39a9f1a7eaa8db49de69108e53c4500a5e90a' if agent == 'codex' else 'a5bb879af2fe70e7b5dc5e0bbadecba88e87f45bd8e62c0c57b5c815a4cbbaa6'
                    self.assertIn(checksum, result.stdout)
            for fallback in ('x86_64', 'aarch64', 'unsupported'):
                command = 'uname() { printf "' + fallback + '"; }; ' + script + ' printf "%s" "$target"'
                result = subprocess.run(['sh', '-c', command], env={'TARGETARCH': ''}, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, fallback != 'unsupported')
                if fallback == 'aarch64':
                    self.assertEqual(result.stdout, 'aarch64' if agent == 'codex' else 'arm64')
            if agent == 'codex':
                self.assertIn('COPY --from=download /opt/codex /opt/codex', dockerfile)
                self.assertIn('ENV PATH=', dockerfile)
