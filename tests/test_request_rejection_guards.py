"""Pins the egress gateway's rejection of requests that could reach beyond the sandbox.

The candidate has no network, so a server-side tool, a referenced URL or an
unknown request field forwarded upstream would give it one. Accepted cases are
the controls. Invalid list entries follow a valid one, so checking only the first
entry is not enough. Clients and upstreams are fakes: nothing listens on or connects to a
socket, and every credential is a synthetic value.
"""
import json
import unittest
from unittest.mock import Mock, patch

from bench import egress

FAKE_KEY = "unit-test-not-a-key"
URL = "http://example.test/outside"


def client_for(path, document):
    body = json.dumps(document).encode()
    client = Mock()
    client.recv.return_value = (
        b"POST %s HTTP/1.1\r\nContent-Length: %d\r\n\r\n" % (path.encode(), len(body)) + body)
    client.getsockname.return_value = ("egress", 18888)
    return client


class GatewayCase(unittest.TestCase):
    """An accepted request connects upstream (and fails there); a rejected one does not."""

    def setUp(self):
        log = patch.object(egress, "_write_log")
        log.start()
        self.addCleanup(log.stop)

    def assert_forwarded(self, connect, client):
        connect.assert_called_once()
        client.sendall.assert_called_once_with(egress.BAD_GATEWAY)

    def assert_refused(self, connect, client):
        connect.assert_not_called()
        client.sendall.assert_called_once_with(egress.BAD_REQUEST)


class MessagesRejectionTest(GatewayCase):
    def send(self, **overrides):
        document = {"model": "model", "messages": [{"role": "user", "content": "hi"}]}
        document.update(overrides)
        connect = Mock(side_effect=OSError("no upstream in this test"))
        handler = egress._messages_handler(
            ("example.test", 443), FAKE_KEY, 10, 65536, connect, "bearer", 443,
            egress._AttemptBudget(1), model="model")
        client = client_for("/v1/messages", document)
        handler(client)
        return connect, client

    def test_system_prompt_is_limited_to_text(self):
        for system in ("be brief", [{"type": "text", "text": "be brief"}]):
            with self.subTest(accepted=system):
                self.assert_forwarded(*self.send(system=system))
        for system in (
                [{"type": "document", "source": {"type": "url", "url": URL}}],
                [{"type": "image", "source": {"type": "url", "url": URL}}],
                [{"type": "text", "text": "hi"}, {"type": "document", "source": {"type": "file", "file_id": "f"}}],
                [{"type": "tool_result", "content": "x"}],
                {"type": "text", "text": "hi"}):
            with self.subTest(rejected=system):
                self.assert_refused(*self.send(system=system))

    def test_only_client_defined_tools_are_forwarded(self):
        local = {"name": "Bash", "input_schema": {"type": "object"}}
        for tool in (local, dict(local, type="custom")):
            with self.subTest(accepted=tool):
                self.assert_forwarded(*self.send(tools=[tool]))
        # 許可された名前を使っても、サーバー側ツールの型や schema のない定義は通さない。
        for tool in (dict(local, type="web_search_20250305"), dict(local, type="bash_20250124"),
                     {"name": "Bash"}, {"name": "Bash", "input_schema": "object"}):
            with self.subTest(rejected=tool):
                self.assert_refused(*self.send(tools=[local, tool]))


class ChatRejectionTest(GatewayCase):
    def send(self, *, message=None, **overrides):
        messages = [{"role": "user", "content": "hi"}]
        if message:
            messages.append(message)
        document = {"model": "model", "messages": messages}
        document.update(overrides)
        connect = Mock(side_effect=OSError("no upstream in this test"))
        handler = egress._messages_handler(
            ("example.test", 443), FAKE_KEY, 10, 65536, connect, "bearer", 443,
            egress._AttemptBudget(1), model="model", chat_path=b"/v1/chat/completions")
        client = client_for("/v1/chat/completions", document)
        handler(client)
        return connect, client

    def test_message_content_is_limited_to_text_parts(self):
        self.assert_forwarded(*self.send(message={
            "role": "user", "content": [{"type": "text", "text": "hi"}]}))
        for part in ({"type": "image_url", "image_url": {"url": URL}},
                     {"type": "image_url", "image_url": {"url": URL}, "text": "caption"},
                     {"type": "file", "file": {"file_id": "f"}, "text": "caption"},
                     {"type": "input_audio", "input_audio": {"data": "x"}, "text": "caption"},
                     {"type": "text", "text": {"url": URL}}):
            for role in ("user", "assistant"):
                with self.subTest(part=part, role=role):
                    self.assert_refused(*self.send(message={
                        "role": role, "content": [{"type": "text", "text": "hi"}, part]}))

    def test_unknown_request_and_message_fields_are_rejected(self):
        self.assert_forwarded(*self.send(temperature=0, reasoning_effort="high"))
        for field, value in (("web_search_options", {}), ("plugins", [{"id": "web"}]),
                             ("models", ["other"])):
            with self.subTest(field=field):
                self.assert_refused(*self.send(**{field: value}))
        for field in ("audio", "annotations"):
            for role in ("user", "assistant"):
                with self.subTest(message_field=field, role=role):
                    self.assert_refused(*self.send(message={"role": role, "content": "hi", field: {}}))

    def test_only_function_tools_are_forwarded(self):
        local = {"type": "function", "function": {"name": "read"}}
        self.assert_forwarded(*self.send(tools=[local]))
        for tool in ({"type": "web_search", "function": {"name": "read"}},
                     {"function": {"name": "read"}}):
            with self.subTest(tool=tool):
                self.assert_refused(*self.send(tools=[local, tool]))
        self.assert_refused(*self.send(tools={}))


class ResponsesRejectionTest(unittest.TestCase):
    def forwarded(self, **overrides):
        document = {"model": "model", "stream": True, "input": [], "reasoning": {"effort": "high"}}
        document.update(overrides)
        client = client_for("/v1/responses", document)
        client.recv.return_value = client.recv.return_value.replace(
            b"\r\n", b"\r\n" + egress.RESPONSES_LITE_HEADER.encode() + b": true\r\n", 1)
        body, _ = egress._responses_body(client, "model", 65536, "high")
        return json.loads(body)

    def test_additional_tools_are_limited_to_client_side_tools(self):
        local = {"type": "custom", "name": "exec"}
        function = {"type": "function", "name": "read"}
        namespace = {"type": "namespace", "tools": [local, function]}
        message = {"type": "message", "role": "user", "content": "hi"}

        def additional(*tools):
            return [message, {"type": "additional_tools", "tools": list(tools)}]

        accepted = additional(local, function, namespace)
        self.assertEqual(self.forwarded(input=accepted)["input"], accepted)
        for tool in ({"type": "web_search"}, {"type": "file_search"}, {"type": "mcp", "server_url": URL},
                     {"type": "namespace", "tools": [local, {"type": "web_search"}]}):
            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, "additional Responses tools"):
                self.forwarded(input=additional(local, tool))

    def test_client_metadata_is_not_sent_upstream(self):
        body = self.forwarded(client_metadata={"workspace": "fixture-workspace"}, prompt_cache_key="k")
        self.assertNotIn("client_metadata", body)
        self.assertEqual(body["prompt_cache_key"], "k")


if __name__ == "__main__":
    unittest.main()
