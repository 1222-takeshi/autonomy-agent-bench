"""Teardown commands that answer slowly under parallel load still count (Issue #131)."""
import subprocess
import unittest

import bench.sandbox as sandbox
from tests.test_sandbox import NAMES, TEARDOWN, RunSandboxCase, assistant, result, TOOL

# #131 で観測した egress の停止時間の上限(秒)。
OBSERVED = 15
STOP = ["docker", "stop", "--time", "2", NAMES["egress"]]
KILL = ["docker", "kill", NAMES["egress"]]
LOGS = ["docker", "logs", NAMES["egress"]]
ATTEMPTS = ("messages metrics started\nmessages tool observed\n"
            "messages metrics 1 0 70 120 claude-served\negress attempts 1\n")


def slow(docker, seconds, matches):
    """Time out matching commands unless the caller waits at least ``seconds``."""
    def run(argv, **kwargs):
        done = docker(argv, **kwargs)
        if matches(argv) and kwargs["timeout"] < seconds:
            raise subprocess.TimeoutExpired(argv, kwargs["timeout"])
        return done

    return run


class SlowEgressTeardownTests(RunSandboxCase):
    def usage_with_slow(self, seconds, *commands):
        self.logs = ["ready 18888\n", ATTEMPTS]
        # ready 待ちの logs は撤去ではないため、agent の起動後だけを遅くする。
        original, started = self.docker, []
        delayed = slow(original, seconds, lambda argv: bool(started) and argv in commands)
        self.docker = delayed
        self.assertEqual(self.run_it([assistant(TOOL), result()], hook=lambda: started.append(True)), 0)
        self.assert_torn_down()
        return self.usage_doc()

    def test_a_slow_stop_is_not_replaced_by_a_kill(self):
        usage = self.usage_with_slow(OBSERVED, STOP)
        self.assertNotIn(KILL, self.docker_calls())
        self.assertEqual((usage["tool_calls"], usage["output_tokens"]), (1, 70))

    def test_slow_stop_and_logs_keep_the_metrics(self):
        usage = self.usage_with_slow(OBSERVED, STOP, KILL, LOGS)
        self.assertEqual((usage["tool_calls"], usage["output_tokens"]), (1, 70))

    def test_commands_beyond_the_bound_stay_incomplete(self):
        for commands in ((STOP, KILL), (LOGS,)):
            with self.subTest(commands=commands):
                self.reset()
                usage = self.usage_with_slow(sandbox.TEARDOWN_TIMEOUT + 1, *commands)
                self.assertEqual(usage["egress_responses"], [])
                self.assertIsNone(usage["output_tokens"])


class SlowCleanupTests(unittest.TestCase):
    def cleanup(self, seconds, matches):
        def docker(argv, **kwargs):
            listing = argv[2:3] == ["ls"]
            # egress の rm は失敗させ、残存確認まで進める。
            return subprocess.CompletedProcess(argv, int(argv == TEARDOWN[0]), "" if listing else "id", "")

        return sandbox.cleanup(slow(docker, seconds, matches), NAMES)

    def test_slow_removal_and_listing_are_confirmed(self):
        for label, matches in (("rm", lambda argv: argv in TEARDOWN),
                               ("ls", lambda argv: argv[2:3] == ["ls"])):
            with self.subTest(label):
                self.assertIs(self.cleanup(OBSERVED, matches), True)

    def test_a_listing_beyond_the_bound_is_not_taken_as_removal(self):
        self.assertIs(self.cleanup(sandbox.TEARDOWN_TIMEOUT + 1, lambda argv: argv[2:3] == ["ls"]), False)


if __name__ == "__main__":
    unittest.main()
