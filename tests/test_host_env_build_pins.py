"""agent Dockerfile の取得元と build_images の失敗扱いを固定する。docker とネットワークは使わない。"""
import contextlib
import io
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from bench import host_env as host
from test_host_env_guards import DIGEST, GuardTestCase

NODE = 'https://nodejs.org/dist/v22.17.1/node-v22.17.1-linux-'
CODEX = 'https://github.com/openai/codex/releases/download/rust-v0.174.0/codex-package-'
NODE_PINS = {
    'amd64': (NODE + 'x64.tar.xz', 'ff04bc7c3ed7699ceb708dbaaf3580d899ff8bf67f17114f979e83aa74fc5a49'),
    'arm64': (NODE + 'arm64.tar.xz', 'a5bb879af2fe70e7b5dc5e0bbadecba88e87f45bd8e62c0c57b5c815a4cbbaa6'),
}
# agent: (arch ごとの (URL, checksum), npm で入れる package)
PINS = {
    'claude': (NODE_PINS, ['@anthropic-ai/claude-code@2.1.293']),
    'codex': ({
        'amd64': (CODEX + 'x86_64-unknown-linux-musl.tar.gz',
                  'c354d08714521549f1b7f68de00c1eceab1672ef621f421e803ba056a7a51013'),
        'arm64': (CODEX + 'aarch64-unknown-linux-musl.tar.gz',
                  '9f1bb312a958178ac3e08a1cadb39a9f1a7eaa8db49de69108e53c4500a5e90a'),
    }, []),
    'opencode': (NODE_PINS, ['@opencode/cli@2.5.1']),
}
# (TARGETARCH, uname -m, 期待する arch)
ARCHES = (('amd64', 'aarch64', 'amd64'), ('x86_64', 'aarch64', 'amd64'),
          ('arm64', 'x86_64', 'arm64'), ('aarch64', 'x86_64', 'arm64'),
          ('', 'x86_64', 'amd64'), ('', 'aarch64', 'arm64'))
STUB = r"""#!/bin/sh
name=${0##*/}
printf '%s %s\n' "$name" "$*" >>"$TRACE"
[ "$name" != uname ] || printf '%s\n' "$MACHINE"
if [ "$name" = sha256sum ]; then
    while IFS= read -r line; do printf 'stdin %s\n' "$line" >>"$TRACE"; done
fi
[ "$name" != "$FAIL" ]
"""


class DockerfileDownloadPinTests(unittest.TestCase):
    def run_instructions(self, agent, targetarch, machine, fail=''):
        """Dockerfile の RUN を順に実行し、(終了コード, 呼ばれたコマンド) を返す。"""
        text = (host.ROOT / f'cases/env/agent-{agent}/Dockerfile').read_text(encoding='utf-8')
        # Docker と同じくコメント行を捨ててから継続行を連結する。
        code = '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('#'))
        code = code.replace('\\\n', '')
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            # PATH は stub だけ。実物の curl・rm・mkdir などは起動しない。
            for name in ('curl', 'sha256sum', 'tar', 'npm', 'mkdir', 'rm', 'uname'):
                (root / name).write_text(STUB)
                (root / name).chmod(0o755)
            trace = root / 'trace'
            trace.touch()
            # 版は Dockerfile の ARG 既定値を使う。テスト側で与えると改変を隠す。
            env = dict(re.findall(r'^ARG (\w+)=(\S+)$', code, re.MULTILINE))
            env.update(PATH=temp, TRACE=str(trace), MACHINE=machine, FAIL=fail, TARGETARCH=targetarch)
            returncode = 0
            for script in re.findall(r'^RUN (.+)$', code, re.MULTILINE):
                returncode = subprocess.run(['/bin/sh', '-c', script], cwd=temp, env=env,
                                            capture_output=True, timeout=30).returncode
                if returncode:
                    break
            return returncode, [line.split() for line in trace.read_text().splitlines()]

    def test_downloads_verified_pinned_artifacts(self):
        for agent, (downloads, packages) in PINS.items():
            for targetarch, machine, arch in ARCHES:
                with self.subTest(agent=agent, targetarch=targetarch, machine=machine):
                    returncode, calls = self.run_instructions(agent, targetarch, machine)
                    self.assertEqual(returncode, 0)
                    url, checksum = downloads[arch]
                    steps = [c for c in calls if c[0] in ('curl', 'sha256sum', 'stdin', 'tar')]
                    self.assertEqual([c[0] for c in steps], ['curl', 'sha256sum', 'stdin', 'tar'])
                    curl, verify, stdin, unpack = steps
                    archive = curl[curl.index('-o') + 1]
                    self.assertEqual([word for word in curl if '://' in word], [url])
                    self.assertEqual(verify, ['sha256sum', '-c', '-'])
                    self.assertEqual(stdin, ['stdin', checksum, archive])
                    self.assertIn(archive, unpack)
                    self.assertEqual([word for c in calls if c[0] == 'npm'
                                      for word in c if word.startswith('@')], packages)

    def test_checksum_failure_stops_before_unpacking(self):
        for agent in PINS:
            for targetarch in ('amd64', 'arm64'):
                with self.subTest(agent=agent, targetarch=targetarch):
                    returncode, calls = self.run_instructions(agent, targetarch, 'x86_64', 'sha256sum')
                    self.assertNotEqual(returncode, 0)
                    names = [c[0] for c in calls]
                    self.assertIn('sha256sum', names)
                    self.assertNotIn('tar', names)
                    self.assertNotIn('npm', names)


class BuildImagesFailureTests(GuardTestCase):
    def test_nonzero_docker_build_is_a_failure(self):
        run = subprocess.run
        # 1 回目は採点 image、2 回目は agent image の build。
        for failing in (1, 2):
            calls = []

            def docker(command, **kwargs):
                # docker は起動せず、同じ引数で別プロセスを動かして check の扱いを再現する。
                calls.append(command[1])
                code = int(command[1] == 'build' and len(calls) == failing)
                script = f'print("{DIGEST} linux/amd64"); raise SystemExit({code})'
                return run([sys.executable, '-c', script],
                           **{'capture_output': True, 'text': True, **kwargs})

            with self.subTest(failing=failing), patch.object(host.subprocess, 'run', docker), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = host.main(['build-images', '--catalog', str(self.catalog),
                                  '--base-image', 'ros@' + DIGEST, '--tag', 'native',
                                  '--case', 'ALG-001', '--case', 'ALG-002', '--agent', 'codex',
                                  '--write-catalog', str(self.output)])
                self.assertEqual(code, 2)
                self.assertEqual(calls, ['build'] * failing)
                self.assertFalse(self.output.exists())


class BuildImagesContextTests(GuardTestCase):
    def test_each_case_uses_its_own_dockerfile(self):
        environments = {'ALG-001': 'ros-humble-cpp', 'ALG-002': 'alg-002', 'FEAT-001': 'feat-001'}
        for identifier, directory in environments.items():
            with self.subTest(case=identifier), contextlib.redirect_stdout(io.StringIO()) as stdout:
                host.build_images(self.catalog, 'ros@' + DIGEST, 'native', [identifier],
                                  dry_run=True, runner=self.runner)
                context = shlex.split(stdout.getvalue())[-1]
                self.assertEqual(context, str(host.ROOT / 'cases/env' / directory))


if __name__ == '__main__':
    unittest.main()
