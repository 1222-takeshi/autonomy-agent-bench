"""Bounded re-verification of teardown when Docker removes resources late (Issue #131)."""
import json
import signal
import subprocess
import time
import unittest
from unittest import mock

import bench.sandbox as sandbox
from tests.test_sandbox import NAMES, TEARDOWN, RunSandboxCase, result

# (何番目の撤去コマンドか, 残存確認の種類, 対象の名前)
RESOURCES = ((0, "container", NAMES["egress"]), (1, "container", NAMES["agent"]),
             (2, "network", NAMES["network"]))
LS_ERRORS = (OSError("no docker"), subprocess.TimeoutExpired(["docker"], 5),
             UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte"))


class LingeringDocker:
    """``rm`` of a lingering resource fails and ``ls`` answers from that resource's queue.

    A queue entry is ``True`` (still listed), ``False`` (gone), an exit status or an
    exception; the last entry repeats.
    """

    def __init__(self, **queues):
        self.queues = {NAMES[key]: list(queue) for key, queue in queues.items()}
        self.events = []

    def __call__(self, argv, **kwargs):
        if argv[2:3] == ["ls"]:
            name = argv[argv.index("--filter") + 1][len("name="):]
            self.events.append(("ls", name))
            queue = self.queues[name]
            state = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(state, BaseException):
                raise state
            if state is True or state is False:
                return subprocess.CompletedProcess(argv, 0, name + "\n" if state else "", "")
            return subprocess.CompletedProcess(argv, state, "", "")
        self.events.append(("rm", argv[-1]))
        return subprocess.CompletedProcess(argv, 1 if argv[-1] in self.queues else 0, "", "")

    def sleep(self, seconds):
        self.events.append(("sleep", seconds))

    def count(self, kind, name=None):
        return sum(1 for event, value in self.events if event == kind and name in (None, value))

    def slept(self):
        return sum(value for event, value in self.events if event == "sleep")

    def waits(self):
        """Seconds slept before each repeated listing."""
        waits, pending = [], 0
        for event, value in self.events:
            if event == "sleep":
                pending += value
            elif event == "ls" and pending:
                waits.append(pending)
                pending = 0
        return waits


class CleanupRecheckTests(unittest.TestCase):
    def cleanup(self, docker, **kwargs):
        with mock.patch.object(time, "sleep", docker.sleep):
            return sandbox.cleanup(docker, NAMES, **kwargs)

    def test_the_wait_bound_is_pinned(self):
        self.assertEqual(sandbox.CLEANUP_RECHECK_DELAYS, (1, 2, 4, 8, 16, 16, 16, 16, 16, 16))
        self.assertEqual(sum(sandbox.CLEANUP_RECHECK_DELAYS), 111)

    def test_a_resource_that_disappears_on_a_later_check_is_confirmed_removed(self):
        for _, _, name in RESOURCES:
            key = next(key for key, value in NAMES.items() if value == name)
            with self.subTest(key):
                docker = LingeringDocker(**{key: [True, True, True, False]})
                self.assertIs(self.cleanup(docker), True)
                self.assertEqual(docker.count("ls", name), 4)
                self.assertEqual(docker.waits(), [1, 2, 4])

    def test_a_resource_that_never_disappears_fails_after_the_bounded_wait(self):
        for index, _, name in RESOURCES:
            key = next(key for key, value in NAMES.items() if value == name)
            with self.subTest(key):
                docker = LingeringDocker(**{key: [True]})
                self.assertIs(self.cleanup(docker), False)
                self.assertEqual(docker.waits(), list(sandbox.CLEANUP_RECHECK_DELAYS))
                self.assertEqual(docker.slept(), 111)
                self.assertEqual(docker.count("ls", name), 1 + len(sandbox.CLEANUP_RECHECK_DELAYS))
                self.assertEqual(docker.count("rm", name), 2)
                later = [command[-1] for command in TEARDOWN[index + 1:]]
                removals = [value for event, value in docker.events if event == "rm"]
                self.assertEqual(removals[removals.index(name) + 2:], later)

    def test_one_call_shares_the_wait_bound_between_all_resources(self):
        docker = LingeringDocker(egress=[True], agent=[True], network=[True])
        self.assertIs(self.cleanup(docker), False)
        self.assertEqual(docker.slept(), 111)
        self.assertEqual([docker.count("ls", name) for _, _, name in RESOURCES], [11, 1, 1])

    def test_later_resources_use_the_wait_left_by_earlier_ones(self):
        docker = LingeringDocker(egress=[True, False], agent=[True, False], network=[True, False])
        self.assertIs(self.cleanup(docker), True)
        self.assertEqual(docker.waits(), [1, 2, 4])

    def test_the_egress_is_confirmed_before_anything_else_is_removed(self):
        docker = LingeringDocker(egress=[True, True, False])
        self.assertIs(self.cleanup(docker), True)
        kinds = [(event, value) for event, value in docker.events if event != "sleep"]
        self.assertEqual(kinds, [("rm", NAMES["egress"])] * 2 + [("ls", NAMES["egress"])] * 3
                         + [("rm", NAMES["agent"]), ("rm", NAMES["network"])])

    def test_a_failed_listing_is_never_taken_as_removal(self):
        for failure in (1,) + LS_ERRORS:
            for key in ("egress", "agent", "network"):
                for queue, listings in (([failure, False], 1), ([True, failure, False], 2)):
                    with self.subTest(failure=type(failure).__name__, key=key, listings=listings):
                        docker = LingeringDocker(**{key: queue})
                        self.assertIs(self.cleanup(docker), False)
                        self.assertEqual(docker.count("ls"), listings)
                        self.assertEqual(docker.slept(), listings - 1)

    def test_a_similar_name_alone_needs_no_wait(self):
        def docker(argv, **kwargs):
            if argv[2:3] == ["ls"]:
                return subprocess.CompletedProcess(argv, 0, NAMES["egress"] + "-copy\n", "")
            return subprocess.CompletedProcess(argv, 1 if argv[-1] == NAMES["egress"] else 0, "", "")

        with mock.patch.object(time, "sleep") as sleep:
            self.assertIs(sandbox.cleanup(docker, NAMES), True)
        sleep.assert_not_called()

    def test_a_cancelled_run_does_not_wait(self):
        docker = LingeringDocker(egress=[True, False])
        self.assertIs(self.cleanup(docker, cancelled=lambda: True), False)
        self.assertEqual((docker.count("ls"), docker.slept()), (1, 0))

    def test_cancelling_during_a_wait_stops_within_one_second(self):
        docker = LingeringDocker(egress=[True])
        self.assertIs(self.cleanup(docker, cancelled=lambda: docker.slept() >= 5), False)
        self.assertEqual(docker.slept(), 5)
        self.assertEqual({value for event, value in docker.events if event == "sleep"}, {1})


class RunSandboxRecheckTests(RunSandboxCase):
    def run_with_late_egress_removal(self, listings, hook=None):
        manifest = self.usage.with_name("sandbox.json")
        self.env["BENCH_SANDBOX_FILE"] = str(manifest)
        self.docker_failures = {tuple(TEARDOWN[0]): 1}
        original, states = self.docker, list(listings)

        def docker(argv, **kwargs):
            done = original(argv, **kwargs)
            if argv[:3] == ["docker", "container", "ls"]:
                done.stdout = NAMES["egress"] + "\n" if states.pop(0) else ""
            return done

        self.docker = docker
        with mock.patch.object(sandbox, "_inspect_image", return_value={"id": "image"}), \
                mock.patch.object(sandbox, "_client_version", return_value="1"), \
                mock.patch.object(sandbox, "_snapshot_sources", return_value={}):
            code = self.run_it([result()], hook=hook)
        return code, json.loads(manifest.read_text())["sandbox_cleanup_verified"]

    def test_a_late_removal_keeps_the_agent_exit_code(self):
        self.assertEqual(self.run_with_late_egress_removal([True, False]), (0, True))

    def test_a_signalled_run_reports_the_lingering_resource_without_waiting(self):
        def hook():
            signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)

        self.assertEqual(self.run_with_late_egress_removal([True, False], hook), (3, False))
        self.assertEqual(sum(argv[:3] == ["docker", "container", "ls"] for argv in self.docker_calls()), 1)

    def test_a_signal_during_a_wait_ends_the_wait(self):
        time.sleep.side_effect = lambda _: signal.getsignal(signal.SIGTERM)(signal.SIGTERM, None)
        self.assertEqual(self.run_with_late_egress_removal([True, True, False]), (3, False))
        self.assertEqual(time.sleep.call_count, 1)


if __name__ == "__main__":
    unittest.main()
