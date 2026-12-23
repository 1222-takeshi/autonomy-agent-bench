"""Pins that truncated or unverifiable measurements stay incomplete, and are not graded.

Each test fails when its guard is removed from the source. Docker, the upstream
and the client socket are fakes, and every value is synthetic.
"""
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bench import egress, run, sandbox
from test_run import RunnerCase

FAILED_TEXT = b"private upstream detail"


def sse(*events):
    """Frame each event as SSE data; ``bytes`` are passed through undecoded."""
    return b"".join(b"data: " + (event if isinstance(event, bytes) else json.dumps(event).encode())
                    + b"\n\n" for event in events)


def read_logs(prefix, lines, returncode=0):
    docker = mock.Mock(return_value=SimpleNamespace(returncode=returncode, stdout="", stderr=lines))
    return sandbox._egress_metrics(docker, "egress", prefix)


def stream(kind, *events):
    """Feed ``events`` to a decoder; return its final log line and the completeness."""
    with mock.patch.object(egress, "_write_log") as log:
        metrics = kind()
        metrics.feed(sse(*events))
        metrics.close()
    lines = [entry.args[0] for entry in log.call_args_list]
    logs = kind.prefix + " metrics started\n" + "".join(lines) + "egress attempts 1\n"
    return lines[-1], read_logs(kind.prefix, logs)[1]


class LogReconciliationTest(unittest.TestCase):
    GENERATION = "responses metrics 1 0 5 20 served-model\n"

    def complete(self, *, started=1, observed=1, total=1, returncode=0):
        logs = ("responses metrics started\n" * started + "responses tool observed\n" * observed
                + self.GENERATION + "egress attempts %d\n" % total)
        return read_logs("responses", logs, returncode)[1]

    def test_consistent_log_is_complete(self):
        self.assertTrue(self.complete())

    def test_failed_docker_logs_is_incomplete(self):
        self.assertFalse(self.complete(returncode=1))

    def test_tool_count_that_disagrees_with_observations_is_incomplete(self):
        for observed in (0, 2):
            with self.subTest(observed=observed):
                self.assertFalse(self.complete(observed=observed))

    def test_attempt_without_a_metrics_line_is_incomplete(self):
        self.assertFalse(self.complete(started=2, total=2))

    def test_log_with_no_attempt_is_incomplete(self):
        self.assertFalse(read_logs("responses", "egress attempts 0\n")[1])


class TruncatedStreamTest(unittest.TestCase):
    START = {"type": "message_start", "message": {
        "model": "claude-served", "content": [], "usage": {"output_tokens": 1, "input_tokens": 15}}}
    STOP = {"type": "message_stop"}

    def delta(self, output=9):
        return {"type": "message_delta", "usage": {"output_tokens": output}}

    def messages(self, *events):
        return stream(egress._MessagesMetrics, self.START, *events, self.STOP)

    def test_normal_messages_stream_is_complete(self):
        self.assertEqual(self.messages(self.delta()),
                         ("messages metrics 0 missing 9 15 claude-served\n", True))

    def test_stop_without_final_usage_is_partial(self):
        for events in ((), ({"type": "message_delta"},)):
            with self.subTest(events=events):
                self.assertEqual(self.messages(*events),
                                 ("messages metrics partial 0 missing 1 15 claude-served\n", False))

    def test_compaction_or_fallback_block_is_partial(self):
        for kind in ("compaction", "fallback"):
            block = {"type": "content_block_start", "content_block": {"type": kind}}
            with self.subTest(kind=kind):
                self.assertEqual(self.messages(block, self.delta()),
                                 ("messages metrics partial 0 missing 1 15 claude-served\n", False))

    def test_shrinking_output_token_count_is_partial(self):
        self.assertEqual(self.messages(self.delta(9), self.delta(1)),
                         ("messages metrics partial 0 missing 9 15 claude-served\n", False))

    def test_out_of_order_or_prefilled_messages_stream_is_partial(self):
        prefilled = {"type": "message_start", "message": {
            "content": [{"type": "text", "text": "x"}], "usage": {"output_tokens": 1}}}
        unread = "messages metrics partial 0 missing missing missing -\n"
        for name, events, line in (
                ("duplicate start", (self.START, self.START, self.delta()),
                 "messages metrics partial 0 missing 1 15 claude-served\n"),
                ("prefilled content", (prefilled, self.delta()), unread),
                ("delta before start", (self.delta(), self.START, self.delta()), unread),
                ("block before start",
                 ({"type": "content_block_start", "content_block": {"type": "text"}},
                  self.START, self.delta()), unread)):
            with self.subTest(name):
                self.assertEqual(stream(egress._MessagesMetrics, *events, self.STOP), (line, False))

    def test_error_after_final_usage_is_partial(self):
        events = (self.START, self.delta(), {"type": "error"})
        self.assertEqual(stream(egress._MessagesMetrics, *events),
                         ("messages metrics partial 0 missing 9 15 claude-served\n", False))

    def test_unreadable_data_frame_is_partial(self):
        for frame in (b"{broken", b"[]"):
            with self.subTest(frame=frame):
                self.assertEqual(self.messages(frame, self.delta()),
                                 ("messages metrics partial 0 missing 1 15 claude-served\n", False))

    def test_json_message_without_output_tokens_is_partial(self):
        with mock.patch.object(egress, "_write_log") as log:
            egress._MessagesMetrics().message(
                {"type": "message", "content": [], "usage": {"input_tokens": 15}})
        line = log.call_args.args[0]
        self.assertEqual(line, "messages metrics partial 0 missing missing 15 -\n")
        logs = "messages metrics started\n" + line + "egress attempts 1\n"
        self.assertFalse(read_logs("messages", logs)[1])

    def test_responses_tool_without_call_id_is_unavailable(self):
        completed = {"type": "response.completed", "response": {
            "usage": {"input_tokens": 20, "output_tokens": 5}}}
        for call_id in ({}, {"call_id": ""}):
            tool = {"type": "response.output_item.done", "item": {"type": "function_call", **call_id}}
            with self.subTest(call_id=call_id):
                self.assertEqual(stream(egress._ResponsesMetrics, tool, completed),
                                 ("responses metrics unavailable 0\n", False))

    def test_response_incomplete_is_partial_even_with_usage(self):
        usage = {"input_tokens": 20, "output_tokens": 5}
        for kind, marker, complete in (("response.completed", "", True),
                                       ("response.incomplete", " partial", False)):
            with self.subTest(kind=kind):
                event = {"type": kind, "response": {"usage": usage}}
                self.assertEqual(stream(egress._ResponsesMetrics, event),
                                 (f"responses metrics{marker} 0 missing 5 20 -\n", complete))

    def test_bool_is_logged_as_a_missing_token_count(self):
        event = {"type": "response.completed", "response": {"usage": {
            "input_tokens": 20, "output_tokens": True, "input_tokens_details": {"cached_tokens": False}}}}
        self.assertEqual(stream(egress._ResponsesMetrics, event)[0],
                         "responses metrics 0 missing missing 20 -\n")


class UpstreamFailureTest(unittest.TestCase):
    COMPLETED = sse({"type": "response.completed", "response": {
        "model": "served-model", "usage": {"input_tokens": 20, "output_tokens": 5}}})

    def test_non_success_reply_is_not_relayed_or_measured(self):
        body = json.dumps({"model": "model", "stream": True, "input": [],
                           "reasoning": {"effort": "xhigh"}}).encode()
        request = (b"POST /v1/responses HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % len(body)) + body
        for status, content_type, expected in ((500, "text/event-stream", b"500"),
                                               (302, "text/event-stream", b"502"),
                                               (200, "text/html", b"502")):
            with self.subTest(status=status, content_type=content_type), \
                    mock.patch.object(egress, "read_key", return_value="mock-bearer"), \
                    mock.patch.object(egress.http.client, "HTTPSConnection") as connect, \
                    mock.patch.object(egress, "_write_log") as log:
                reply = connect.return_value.getresponse.return_value
                reply.status = status
                reply.headers.get_content_type.return_value = content_type
                reply.headers.get_all.return_value = ()
                reply.read1.side_effect = [self.COMPLETED, b""]
                client = mock.Mock()
                client.recv.return_value = request
                client.getsockname.return_value = ("egress", 18888)
                egress._responses_handler("model", "unused", 1, 10, 65536,
                                          reasoning_effort="xhigh")(client)
                client.sendall.assert_called_once()
                self.assertTrue(client.sendall.call_args.args[0].startswith(
                    b"HTTP/1.1 " + expected + b" Upstream error\r\n"))
                reply.read1.assert_not_called()
                self.assertNotIn("served-model", str(log.call_args_list))

    def test_failure_named_only_by_the_sse_event_line_is_replaced(self):
        for name in (b"error", b"response.failed"):
            frame = b"event: " + name + b'\ndata: {"message":"' + FAILED_TEXT + b'"}\n\n'
            with self.subTest(name=name):
                response, client = mock.Mock(), mock.Mock()
                response.read1.side_effect = [frame, b""]
                with mock.patch.object(egress, "_write_log"):
                    egress._relay_responses(response, client, egress._ResponsesMetrics())
                client.sendall.assert_called_once_with(egress.RESPONSES_FAILURE)

    def test_closed_budget_admits_no_further_attempt(self):
        budget = egress._AttemptBudget(2)
        self.assertTrue(budget.admit())
        self.assertEqual(budget.close(), 1)
        self.assertFalse(budget.admit())
        self.assertEqual(budget.close(), 1)


class RunnerEvidenceTest(RunnerCase):
    def run_with_evidence(self, *, output_tokens=1, tool_calls=1, cleanup_verified=True):
        agent = self.tmp / "sandbox.json"
        agent.write_text(json.dumps({"name": "sandbox", "argv": [sys.executable, "-um", "bench.sandbox"]}))

        def candidate(argv, cwd, env, *args):
            with open(env["BENCH_SANDBOX_FILE"], "w", encoding="utf-8") as file:
                json.dump({"sandbox_id": env["BENCH_SANDBOX_ID"], "candidate_started": True,
                           "sandbox_cleanup_verified": cleanup_verified, "client": "codex"}, file)
            with open(env["BENCH_USAGE_FILE"], "w", encoding="utf-8") as file:
                json.dump({"schema_version": sandbox.SCHEMA_VERSION, "source": "transcript+egress",
                           "tool_calls": tool_calls, "output_tokens": output_tokens}, file)
            with Path(env["BENCH_WORKSPACE"], "src/pkg/src/a.cpp").open("a", encoding="utf-8") as file:
                file.write("// FIXED\n")
            return {"started": True, "timed_out": False, "exit_code": 0}

        with mock.patch.object(run, "run_agent", side_effect=candidate), \
                mock.patch.object(sandbox, "cleanup", return_value=True):
            self.cli(agent=agent)
        return self.record()

    def test_negative_or_bool_usage_counts_are_missing_budget_metrics(self):
        for index, counts in enumerate(({"output_tokens": -1}, {"tool_calls": -1},
                                        {"output_tokens": True}, {"tool_calls": False})):
            with self.subTest(counts=counts):
                self.runs = self.tmp / str(index)
                record = self.run_with_evidence(**counts)
                self.assertEqual((record["status"], record["status_reason"], record["graded"]),
                                 ("infra_error", "budget_metrics_missing", False))

    def test_workspace_is_not_read_while_cleanup_is_unverified(self):
        for verified, changed in ((True, True), (False, False)):
            with self.subTest(cleanup_verified=verified):
                self.runs = self.tmp / str(verified)
                record = self.run_with_evidence(cleanup_verified=verified)
                self.assertEqual("a.cpp" in json.dumps(record["changes"]), changed)


if __name__ == "__main__":
    unittest.main()
