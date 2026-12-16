"""Pins the one-line log that ``handle_http`` writes for a request it rejects.

A rejected request (400), a failed upstream connect (502), a failed upstream send
and a head that dies half-way each leave exactly one ``<prefix> <port> REJECT
<reason>`` line on stderr. The line never carries the head, request line, path,
query, ``Host`` value or key: a rejected input is unvalidated and may hold control
bytes. A peer that sent no byte at all is a port probe and is not logged.

Only 127.0.0.1 / socketpair sockets are used; the keys are the synthetic values
``test-key-not-real`` and ``client-dummy-not-real``.
"""
import contextlib
import io
import re
import socket
import socketserver
import sys
import threading
import time
import unittest
from unittest import mock

import bench.egress as egress

KEY = "test-key-not-real"
CLIENT_KEY = "client-dummy-not-real"
QUERY = "token=hunter2&q=secretquery"
UPSTREAM = ("up.example", 8080)
MAX_HEAD = 4096
OK_RESPONSE = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"
SECRETS = (KEY, CLIENT_KEY, "hunter2", "secretquery", "token=", "?", "agent.local", "/v1/models")
LINE_RE = re.compile(r"\A(?:http|https) \d+ REJECT [a-z_]+\n\Z")


def head(request_line, *lines):
    return ("\r\n".join((request_line,) + lines) + "\r\n\r\n").encode("latin-1")


def tcp_pair():
    """Connected loopback TCP sockets (handle_http reads getsockname()[1], unlike AF_UNIX)."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    near = socket.create_connection(listener.getsockname(), timeout=5)
    far, _ = listener.accept()
    listener.close()
    far.settimeout(5)
    return near, far


def drain(sock):
    data = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return data
        data += chunk


def good_head(request_line="GET /v1/models?%s HTTP/1.1" % QUERY):
    return head(request_line, "Host: agent.local", "Authorization: Bearer " + CLIENT_KEY)


# name -> (head bytes, reason code). Every head carries a key, a query and a Host value
# that must stay out of the log. The method and request-line checks run before the
# header checks, so each head is built to fail exactly one of them.
REJECTED = {
    "TRACE method": (head("TRACE /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                          "Authorization: Bearer " + CLIENT_KEY), "method_not_allowed"),
    "lower-case method": (head("get /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local"),
                          "method_not_allowed"),
    "control bytes in the method": (head("\x1b[31mGET /v1/models?%s HTTP/1.1" % QUERY,
                                         "Host: agent.local"), "method_not_allowed"),
    "bytes that are not HTTP": (b"\x16\x03\x01\x00\xa5\x01\x00\x00\xa1 " + KEY.encode()
                                + b"\r\nHost: agent.local\r\n\r\n", "method_not_allowed"),
    "HTTP/2 version": (head("GET /v1/models?%s HTTP/2" % QUERY, "Host: agent.local"),
                       "bad_request_line"),
    "absolute-form target": (head("GET http://evil.example/v1/models?%s HTTP/1.1" % QUERY,
                                  "Host: agent.local"), "bad_request_line"),
    "four tokens": (head("GET /v1/models?%s HTTP/1.1 extra" % QUERY, "Host: agent.local"),
                    "bad_request_line"),
    "bare LF in the target": (head("GET /v1/models?%s\nAuthorization:%s HTTP/1.1" % (QUERY, KEY),
                                   "Host: agent.local"), "bad_request_line"),
    "header without a colon": (head("GET /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                                    "no-colon-here"), "bad_header"),
    "obs-fold continuation": (head("GET /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                                   " folded"), "bad_header"),
    "bare LF in a header value": (head("GET /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                                       "X-A: b\nAuthorization: Bearer " + KEY), "bad_header"),
    "NUL in a header value": (head("GET /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                                   "X-A: b\x00c"), "bad_header"),
    "bad header name": (head("GET /v1/models?%s HTTP/1.1" % QUERY, "Host: agent.local",
                             "X A: b"), "bad_header"),
}


class HandlerCase(unittest.TestCase):
    def sockets(self):
        client, far = tcp_pair()
        self.addCleanup(far.close)
        self.addCleanup(client.close)
        return client, far

    def run_handler(self, client, connect=None, stderr=None, **kwargs):
        """Run handle_http to completion; return ``(stdout, stderr, connect_mock)``."""
        out = io.StringIO()
        err = io.StringIO() if stderr is None else stderr
        connect = connect if connect is not None else mock.Mock(side_effect=OSError("must not connect"))
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            egress.handle_http(client, UPSTREAM, KEY, 2, kwargs.pop("max_head", MAX_HEAD),
                               connect=connect, **kwargs)
        return out.getvalue(), err.getvalue() if stderr is None else None, connect

    def reject(self, raw, **kwargs):
        """Send ``raw`` and half-close, run the handler; return ``(response, stdout, stderr, port, connect)``."""
        client, far = self.sockets()
        port = client.getsockname()[1]
        far.sendall(raw)
        far.shutdown(socket.SHUT_WR)
        out, err, connect = self.run_handler(client, **kwargs)
        return drain(far), out, err, port, connect

    def assert_one_reject(self, err, port, reason, prefix="http"):
        # whole-string equality: exactly one line, nothing but prefix, port, REJECT and the code
        self.assertEqual(err, "%s %d REJECT %s\n" % (prefix, port, reason))

    def assert_no_secret(self, *texts):
        for text in texts:
            if isinstance(text, bytes):
                text = text.decode("latin-1")
            for secret in SECRETS:
                self.assertNotIn(secret, text)


class RejectedRequestLogTests(HandlerCase):
    def test_rejected_request_is_logged_with_reason_and_without_key_or_query(self):
        for name, (raw, reason) in REJECTED.items():
            with self.subTest(name):
                response, out, err, port, connect = self.reject(raw)
                self.assertEqual(response, egress.BAD_REQUEST)
                connect.assert_not_called()
                self.assert_one_reject(err, port, reason)
                self.assertEqual(out, "")
                self.assert_no_secret(out, err)

    def test_https_route_uses_its_own_prefix(self):
        response, _, err, port, _ = self.reject(REJECTED["TRACE method"][0], log_prefix="https")
        self.assertEqual(response, egress.BAD_REQUEST)
        self.assert_one_reject(err, port, "method_not_allowed", prefix="https")

    def test_head_over_the_limit_is_logged_as_head_too_large(self):
        for name, raw in (
            ("no terminator", b"GET /v1/models?" + QUERY.encode() + b" HTTP/1.1\r\nX-Pad: " + b"a" * 5000),
            ("terminator past the limit", good_head()[:-4] + b"\r\nX-Pad: " + b"a" * 5000 + b"\r\n\r\n"),
        ):
            with self.subTest(name):
                response, out, err, port, connect = self.reject(raw, max_head=MAX_HEAD)
                self.assertEqual(response, egress.BAD_REQUEST)
                connect.assert_not_called()
                self.assert_one_reject(err, port, "head_too_large")
                self.assert_no_secret(out, err)

    def test_peer_that_closes_after_some_bytes_is_logged_as_connection_closed(self):
        response, out, err, port, connect = self.reject(b"GET /v1/models?" + QUERY.encode() + b" HT")
        self.assertEqual(response, egress.BAD_REQUEST)
        connect.assert_not_called()
        self.assert_one_reject(err, port, "connection_closed")
        self.assert_no_secret(out, err)

    def test_peer_that_sends_exactly_one_byte_is_logged_as_connection_closed(self):
        # The boundary between a probe (0 bytes) and an attempt (1 or more).
        response, out, err, port, connect = self.reject(b"G")
        self.assertEqual(response, egress.BAD_REQUEST)
        connect.assert_not_called()
        self.assert_one_reject(err, port, "connection_closed")

    def test_peer_that_stalls_after_one_byte_is_logged_as_connection_closed(self):
        client, far = self.sockets()
        port = client.getsockname()[1]
        client.settimeout(0.3)
        far.sendall(b"G")
        out, err, _ = self.run_handler(client)
        self.assert_one_reject(err, port, "connection_closed")

    def test_peer_that_stalls_after_some_bytes_is_logged_as_connection_closed(self):
        client, far = self.sockets()
        port = client.getsockname()[1]
        client.settimeout(0.3)
        far.sendall(b"GET /v1/models?" + QUERY.encode())  # far stays open and silent: recv times out
        out, err, _ = self.run_handler(client)
        self.assert_one_reject(err, port, "connection_closed")
        self.assert_no_secret(out, err)

    def test_peer_that_sends_nothing_is_not_logged(self):
        # A bare connect-then-close (a port probe) is not an attempt: no REJECT line.
        client, far = self.sockets()
        far.close()
        out, err, connect = self.run_handler(client)
        self.assertEqual((out, err), ("", ""))
        connect.assert_not_called()

    def test_peer_that_stalls_with_no_bytes_is_not_logged(self):
        client, far = self.sockets()
        client.settimeout(0.3)
        out, err, _ = self.run_handler(client)
        self.assertEqual((out, err), ("", ""))

    def test_head_error_without_a_known_message_is_logged_as_bad_request(self):
        client, far = self.sockets()
        port = client.getsockname()[1]
        far.sendall(good_head())
        far.shutdown(socket.SHUT_WR)
        with mock.patch.object(egress, "rewrite_head", side_effect=ValueError("something unmapped " + KEY)):
            out, err, connect = self.run_handler(client)
        self.assertEqual(drain(far), egress.BAD_REQUEST)
        connect.assert_not_called()
        self.assert_one_reject(err, port, "bad_request")
        self.assert_no_secret(out, err)


class UpstreamFailureLogTests(HandlerCase):
    def test_upstream_failure_is_logged_as_502(self):
        for name, error in (("refused", ConnectionRefusedError("refused " + KEY)),
                            ("timeout", socket.timeout("timed out")),
                            ("generic", OSError("down"))):
            for prefix in ("http", "https"):
                with self.subTest(name=name, prefix=prefix):
                    client, far = self.sockets()
                    port = client.getsockname()[1]
                    far.sendall(good_head())
                    connect = mock.Mock(side_effect=error)
                    out, err, _ = self.run_handler(client, connect=connect, log_prefix=prefix)
                    self.assertEqual(drain(far), egress.BAD_GATEWAY)
                    self.assertEqual(client.fileno(), -1)
                    connect.assert_called_once_with(UPSTREAM, egress.CONNECT_TIMEOUT)
                    self.assert_one_reject(err, port, "bad_gateway", prefix=prefix)
                    self.assert_no_secret(out, err)

    def test_upstream_send_failure_is_logged_without_a_response(self):
        for prefix in ("http", "https"):
            with self.subTest(prefix):
                client, far = self.sockets()
                port = client.getsockname()[1]
                far.sendall(good_head())
                upstream = mock.Mock()
                upstream.sendall.side_effect = OSError("broken pipe " + KEY)
                out, err, _ = self.run_handler(client, connect=mock.Mock(return_value=upstream),
                                               log_prefix=prefix)
                self.assertEqual(drain(far), b"")
                self.assertEqual(client.fileno(), -1)
                upstream.close.assert_called_once_with()
                self.assert_one_reject(err, port, "upstream_send_failed", prefix=prefix)
                self.assert_no_secret(out, err)


class NamelessSocket(socket.socket):
    """A real socket whose getsockname() fails, as on a peer that is already gone."""

    def __init__(self, sock):
        super().__init__(fileno=sock.detach())
        self.settimeout(5)  # a rebuilt socket loses the timeout; keep recv waiting for a late head

    def getsockname(self):
        raise OSError("injected getsockname failure")


class ListenPortFallbackTests(HandlerCase):
    def test_reject_line_uses_port_zero_when_getsockname_fails(self):
        for name, raw, connect, expected in (
            ("400", REJECTED["TRACE method"][0], None, egress.BAD_REQUEST),
            ("502", good_head(), mock.Mock(side_effect=OSError("down")), egress.BAD_GATEWAY),
        ):
            with self.subTest(name):
                near, far = tcp_pair()
                self.addCleanup(far.close)
                client = NamelessSocket(near)
                self.addCleanup(lambda sock=client: socket.socket.close(sock))
                far.sendall(raw)
                _, err, _ = self.run_handler(client, connect=connect)
                self.assertEqual(drain(far), expected)
                self.assert_one_reject(err, 0, "method_not_allowed" if name == "400" else "bad_gateway")


class LogOrderTests(HandlerCase):
    def test_reject_line_is_written_before_the_response_is_sent(self):
        # A client that has read the 400/502 can rely on the line already being on stderr.
        cases = {
            "400": (REJECTED["TRACE method"][0], None),
            "502": (good_head(), mock.Mock(side_effect=OSError("down"))),
        }
        for name, (raw, connect) in cases.items():
            with self.subTest(name):
                client, far = self.sockets()
                far.sendall(raw)
                err = io.StringIO()
                seen = []
                respond = egress._respond

                def spy(sock, body):
                    seen.append(err.getvalue())
                    respond(sock, body)

                with mock.patch.object(egress, "_respond", spy):
                    self.run_handler(client, connect=connect, stderr=err)
                self.assertEqual(len(seen), 1)
                self.assertRegex(seen[0], LINE_RE)

    def test_send_failure_line_is_written_before_either_socket_is_closed(self):
        client, far = self.sockets()
        far.sendall(good_head())
        upstream = mock.Mock()
        upstream.sendall.side_effect = OSError("broken pipe")
        err = io.StringIO()
        seen = []
        close = egress._safe_close

        def spy(sock):
            seen.append(err.getvalue())
            close(sock)

        with mock.patch.object(egress, "_safe_close", spy):
            self.run_handler(client, connect=mock.Mock(return_value=upstream), stderr=err)
        self.assertEqual(len(seen), 2)  # the upstream socket, then the client
        for line in seen:
            self.assertRegex(line, LINE_RE)


class SuccessLogTests(HandlerCase):
    def relay_once(self, prefix="http"):
        client, far = self.sockets()
        port = client.getsockname()[1]
        upstream, upstream_far = socket.socketpair()
        upstream_far.settimeout(5)
        self.addCleanup(upstream_far.close)
        far.sendall(good_head())
        far.shutdown(socket.SHUT_WR)
        upstream_far.sendall(OK_RESPONSE)
        upstream_far.shutdown(socket.SHUT_WR)
        out, err, _ = self.run_handler(client, connect=mock.Mock(return_value=upstream), log_prefix=prefix)
        self.assertEqual(drain(far), OK_RESPONSE)
        return out, err, port

    def test_successful_relay_keeps_the_existing_single_line(self):
        for prefix in ("http", "https"):
            with self.subTest(prefix):
                out, err, port = self.relay_once(prefix)
                self.assertEqual(err, "%s %d GET /v1/models -> up.example:8080\n" % (prefix, port))
                self.assertNotIn("REJECT", err)
                self.assertEqual(out, "")
                self.assert_no_secret(out, err.replace("/v1/models", ""))


class LogWriteFailureTests(HandlerCase):
    @staticmethod
    def broken_stderr():
        broken = mock.Mock()
        broken.write.side_effect = OSError("stderr closed")
        return broken

    def test_stderr_write_error_does_not_change_the_response(self):
        cases = {
            "400 method": (REJECTED["TRACE method"][0], None, egress.BAD_REQUEST),
            "400 too large": (b"GET / HTTP/1.1\r\nX-Pad: " + b"a" * 5000, None, egress.BAD_REQUEST),
            "502": (good_head(), mock.Mock(side_effect=OSError("down")), egress.BAD_GATEWAY),
        }
        for name, (raw, connect, expected) in cases.items():
            with self.subTest(name):
                client, far = self.sockets()
                far.sendall(raw)
                far.shutdown(socket.SHUT_WR)
                broken = self.broken_stderr()
                self.run_handler(client, connect=connect, stderr=broken)
                self.assertEqual(drain(far), expected)
                self.assertEqual(client.fileno(), -1)
                broken.write.assert_called_once()
                self.assertRegex(broken.write.call_args[0][0], LINE_RE)

    def test_stderr_write_error_does_not_change_the_upstream_send_failure(self):
        client, far = self.sockets()
        far.sendall(good_head())
        upstream = mock.Mock()
        upstream.sendall.side_effect = OSError("broken pipe")
        broken = self.broken_stderr()
        self.run_handler(client, connect=mock.Mock(return_value=upstream), stderr=broken)
        self.assertEqual(drain(far), b"")
        self.assertEqual((client.fileno(), upstream.close.call_count), (-1, 1))
        broken.write.assert_called_once()
        self.assertRegex(broken.write.call_args[0][0], LINE_RE)


class _OkUpstream(socketserver.BaseRequestHandler):
    def handle(self):
        self.request.settimeout(5)
        buffer = b""
        while b"\r\n\r\n" not in buffer:
            data = self.request.recv(4096)
            if not data:
                return
            buffer += data
        self.request.sendall(OK_RESPONSE)


class _UpstreamServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class GatewayRejectLogTests(unittest.TestCase):
    """The same lines through a real listener, so the wiring from ``_serve`` is covered too."""

    def setUp(self):
        self.stderr = io.StringIO()
        patcher = mock.patch.object(sys, "stderr", self.stderr)
        patcher.start()
        self.addCleanup(patcher.stop)

    def start(self, *routes):
        servers = egress.start("127.0.0.1", list(routes), [], KEY, 5, MAX_HEAD)
        for server in servers:
            self.addCleanup(server.server_close)
            self.addCleanup(server.shutdown)
        return [server.server_address[1] for server in servers]

    def upstream(self):
        server = _UpstreamServer(("127.0.0.1", 0), _OkUpstream)
        threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02}, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1]

    def exchange(self, port, raw):
        with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
            sock.sendall(raw)
            return drain(sock)

    def lines(self, count):
        deadline = time.monotonic() + 3
        while self.stderr.getvalue().count("\n") < count and time.monotonic() < deadline:
            time.sleep(0.02)
        time.sleep(0.1)  # let a stray extra line show up before the exact comparison
        return self.stderr.getvalue().splitlines()

    def test_reject_502_and_success_each_log_one_line(self):
        with socket.socket() as spare:
            spare.bind(("127.0.0.1", 0))
            dead_port = spare.getsockname()[1]
        live_port = self.upstream()
        dead, live = self.start((0, "127.0.0.1", dead_port), (0, "127.0.0.1", live_port))
        self.assertEqual(self.exchange(live, REJECTED["TRACE method"][0]), egress.BAD_REQUEST)
        self.assertEqual(self.lines(1), ["http %d REJECT method_not_allowed" % live])
        self.assertEqual(self.exchange(dead, good_head()), egress.BAD_GATEWAY)
        self.assertEqual(self.lines(2)[1:], ["http %d REJECT bad_gateway" % dead])
        with socket.create_connection(("127.0.0.1", live), timeout=5):
            pass  # a probe that sends nothing
        self.assertEqual(self.exchange(live, good_head()), OK_RESPONSE)
        self.assertEqual(self.lines(3)[2:], ["http %d GET /v1/models -> 127.0.0.1:%d" % (live, live_port)])
        log = self.stderr.getvalue()
        self.assertEqual(log.count("\n"), 3)
        self.assertEqual(log.count("REJECT"), 2)
        for secret in (KEY, CLIENT_KEY, "hunter2", "secretquery", "token=", "agent.local"):
            self.assertNotIn(secret, log)


if __name__ == "__main__":
    unittest.main()
