"""Pins that bare LF, bare CR and NUL never survive into a proxied request head.

``rewrite_head`` splits on ``\\r\\n`` only, so a lone ``\\n`` / ``\\r`` / ``\\x00``
inside the request line or a header line would reach the upstream as a line
break (or a terminator) of its own and let the agent smuggle a header such as
``Authorization`` in front of the one the gateway appends. Only 127.0.0.1 / socketpair
sockets are used; the key is the synthetic value ``test-key-not-real`` and every
rejection asserts it never reaches the exception text, the response or the log.
"""
import contextlib
import io
import socket
import unittest
from unittest import mock

import bench.egress as egress

KEY = "test-key-not-real"
UPSTREAM = ("up.example", 8080)
REQUEST_LINE = "POST /v1/chat HTTP/1.1"
BAD_REQUEST_LINE = "bad request line"
BAD_HEADER = "bad header"
REASONS = {BAD_REQUEST_LINE: "bad_request_line", BAD_HEADER: "bad_header"}  # reject-log codes


def head(request_line=REQUEST_LINE, *lines):
    return ("\r\n".join((request_line,) + lines) + "\r\n\r\n").encode("latin-1")


# name -> (head bytes, exact ValueError text). The request line and every header
# line are built so that the unfixed splitter keeps the offending byte inside one
# "line" and every pre-existing check (method, shape, TOKEN_RE) still passes.
REJECTED = {
    # header value
    "value bare LF smuggles Authorization": (
        head(REQUEST_LINE, "Host: a", "X-A: b\nAuthorization: Bearer evil"), BAD_HEADER),
    "value bare CR smuggles Authorization": (
        head(REQUEST_LINE, "Host: a", "X-A: b\rAuthorization: Bearer evil"), BAD_HEADER),
    "value NUL": (head(REQUEST_LINE, "Host: a", "X-A: b\x00c"), BAD_HEADER),
    "value ends with bare LF": (head(REQUEST_LINE, "X-A: b\n", "X-B: c"), BAD_HEADER),
    "value ends with bare CR": (head(REQUEST_LINE, "X-A: b\r", "X-B: c"), BAD_HEADER),
    "value is only NUL": (head(REQUEST_LINE, "X-A:\x00"), BAD_HEADER),
    "first header has bare LF": (head(REQUEST_LINE, "X-A: b\nX-B: c"), BAD_HEADER),
    "last header has bare LF": (head(REQUEST_LINE, "X-A: a", "X-B: b\nX-C: c"), BAD_HEADER),
    # dropped headers are validated before they are dropped
    "dropped Authorization has bare LF": (
        head(REQUEST_LINE, "Authorization: Bearer x\nX-A: b"), BAD_HEADER),
    "dropped Host has bare CR": (head(REQUEST_LINE, "Host: a\rX-A: b"), BAD_HEADER),
    "dropped hop header has NUL": (head(REQUEST_LINE, "Connection: a\x00b"), BAD_HEADER),
    # request line
    "target bare LF smuggles Authorization": (
        head("POST /x\nAuthorization:evil HTTP/1.1", "Host: a"), BAD_REQUEST_LINE),
    "target bare CR": (head("POST /x\rX-A:b HTTP/1.1", "Host: a"), BAD_REQUEST_LINE),
    "target NUL": (head("POST /x\x00y HTTP/1.1", "Host: a"), BAD_REQUEST_LINE),
    "target ends with bare LF": (head("POST /x\n HTTP/1.1", "Host: a"), BAD_REQUEST_LINE),
    "version bare LF smuggles Authorization": (
        head("POST /x HTTP/1.1\nAuthorization:evil", "Host: a"), BAD_REQUEST_LINE),
    "version bare CR": (head("POST /x HTTP/1.1\rX-A:b", "Host: a"), BAD_REQUEST_LINE),
    "version NUL": (head("POST /x HTTP/1.1\x00", "Host: a"), BAD_REQUEST_LINE),
    # header name (already rejected by TOKEN_RE; pinned so it stays rejected)
    "name bare LF": (head(REQUEST_LINE, "X-A\nB: v"), BAD_HEADER),
    "name bare CR": (head(REQUEST_LINE, "X-A\rB: v"), BAD_HEADER),
    "name NUL": (head(REQUEST_LINE, "X-A\x00: v"), BAD_HEADER),
}


class RewriteHeadInjectionTests(unittest.TestCase):
    def rewrite(self, raw, **kwargs):
        return egress.rewrite_head(raw, KEY, UPSTREAM[0], UPSTREAM[1], **kwargs)

    def test_bare_lf_cr_and_nul_raise_value_error_without_key(self):
        for name, (raw, message) in REJECTED.items():
            with self.subTest(name):
                with self.assertRaises(ValueError) as caught:
                    self.rewrite(raw)
                self.assertEqual(str(caught.exception), message)
                self.assertNotIn(KEY, str(caught.exception))

    def test_rejected_in_every_auth_style(self):
        raw, message = REJECTED["value bare LF smuggles Authorization"]
        for style in egress.AUTH_STYLES:
            with self.subTest(style):
                with self.assertRaisesRegex(ValueError, message):
                    self.rewrite(raw, auth_style=style)


class RewriteHeadRegressionTests(unittest.TestCase):
    """A well-formed CRLF head is rewritten exactly as before the fix."""

    HEAD = head(
        "POST /v1/chat?x=1 HTTP/1.1",
        "Host: client.local:1234",
        "Authorization: Bearer dummy-client-key",
        "X-API-Key: dummy-client-key",
        "Content-Type: application/json",
        "Connection: keep-alive",
        "X-Custom-Header: Value",
        "Content-Length: 12",
    )
    PREFIX = ("POST /v1/chat?x=1 HTTP/1.1\r\n"
              "Content-Type: application/json\r\n"
              "X-Custom-Header: Value\r\n"
              "Content-Length: 12\r\n")

    def rewrite(self, raw=None, **kwargs):
        return egress.rewrite_head(raw or self.HEAD, KEY, UPSTREAM[0], UPSTREAM[1], **kwargs)

    def test_default_style_output_is_exact(self):
        self.assertEqual(
            self.rewrite(),
            (self.PREFIX + "Host: up.example:8080\r\n"
             "Authorization: Bearer test-key-not-real\r\n"
             "x-api-key: test-key-not-real\r\n"
             "Connection: close\r\n\r\n").encode("latin-1"))

    def test_bearer_and_x_api_key_styles_are_exact(self):
        self.assertEqual(
            self.rewrite(auth_style="bearer"),
            (self.PREFIX + "Host: up.example:8080\r\n"
             "Authorization: Bearer test-key-not-real\r\n"
             "Connection: close\r\n\r\n").encode("latin-1"))
        self.assertEqual(
            self.rewrite(auth_style="x-api-key"),
            (self.PREFIX + "Host: up.example:8080\r\n"
             "x-api-key: test-key-not-real\r\n"
             "Connection: close\r\n\r\n").encode("latin-1"))

    def test_default_port_drops_port_from_host(self):
        self.assertEqual(
            egress.rewrite_head(self.HEAD, KEY, "up.example", 443, default_port=443),
            (self.PREFIX + "Host: up.example\r\n"
             "Authorization: Bearer test-key-not-real\r\n"
             "x-api-key: test-key-not-real\r\n"
             "Connection: close\r\n\r\n").encode("latin-1"))

    def test_legitimate_control_free_values_are_kept(self):
        raw = head(REQUEST_LINE, "X-Tab: a\tb", "X-Empty:", "X-Colon: a:b", "X-Space:  padded  ")
        self.assertEqual(
            self.rewrite(raw),
            (REQUEST_LINE + "\r\nX-Tab: a\tb\r\nX-Empty:\r\nX-Colon: a:b\r\nX-Space:  padded  \r\n"
             "Host: up.example:8080\r\n"
             "Authorization: Bearer test-key-not-real\r\n"
             "x-api-key: test-key-not-real\r\n"
             "Connection: close\r\n\r\n").encode("latin-1"))

    def test_other_methods_and_http_1_0_are_kept(self):
        for line in ("GET /v1/models HTTP/1.0", "DELETE /v1/x?q=a%0Ab HTTP/1.1"):
            with self.subTest(line):
                out = self.rewrite(head(line, "Accept: */*"))
                self.assertTrue(out.startswith((line + "\r\n").encode("latin-1")))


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


class HandleHttpInjectionTests(unittest.TestCase):
    def sockets(self):
        client, far = tcp_pair()
        self.addCleanup(far.close)
        self.addCleanup(client.close)
        return client, far

    def run_handler(self, client, connect):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            egress.handle_http(client, UPSTREAM, KEY, 2, 4096, connect=connect)
        return out.getvalue() + err.getvalue()

    def test_rejected_heads_get_400_and_never_connect_upstream(self):
        for name, (raw, message) in REJECTED.items():
            with self.subTest(name):
                client, far = self.sockets()
                far.sendall(raw)
                connect = mock.Mock(side_effect=OSError("must not connect"))
                logged = self.run_handler(client, connect)
                self.assertEqual(connect.call_count, 0)
                response = drain(far)
                self.assertEqual(response, egress.BAD_REQUEST)
                self.assertEqual(client.fileno(), -1)
                self.assertNotIn(KEY.encode(), response)
                self.assertRegex(logged, r"^http \d+ REJECT %s\n$" % REASONS[message])

    def test_valid_head_still_reaches_upstream_rewritten(self):
        raw = head("POST /v1/chat HTTP/1.1", "Host: agent.local", "Authorization: Bearer dummy",
                   "X-A: b")
        client, far = self.sockets()
        upstream, upstream_far = socket.socketpair()
        upstream_far.settimeout(5)
        self.addCleanup(upstream_far.close)
        reply = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"
        far.sendall(raw)
        far.shutdown(socket.SHUT_WR)
        upstream_far.sendall(reply)
        upstream_far.shutdown(socket.SHUT_WR)
        connect = mock.Mock(return_value=upstream)
        logged = self.run_handler(client, connect)
        connect.assert_called_once_with(UPSTREAM, egress.CONNECT_TIMEOUT)
        self.assertEqual(
            drain(upstream_far),
            egress.rewrite_head(raw, KEY, UPSTREAM[0], UPSTREAM[1]))
        response = drain(far)
        self.assertEqual(response, reply)
        self.assertNotIn(KEY.encode(), response)
        self.assertNotIn(KEY, logged)
        self.assertIn("POST /v1/chat -> up.example:8080", logged)


if __name__ == "__main__":
    unittest.main()
