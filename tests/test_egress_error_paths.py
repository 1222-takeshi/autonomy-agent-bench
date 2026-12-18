"""Pins the failure and shutdown paths of bench.egress.

Only 127.0.0.1 / socketpair sockets and tempfile directories are used. The key is
the synthetic value ``test-key-0000``; every failure path asserts it never reaches
stdout, stderr or the log.
"""
import contextlib
import io
import os
import selectors
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import bench.egress as egress

ROOT = Path(__file__).resolve().parents[1]
KEY = "test-key-0000"
UPSTREAM = ("upstream.invalid", 4443)


class FlakySocket(socket.socket):
    """A real socket whose selected operations raise OSError (after performing them where sane)."""

    def __init__(self, sock, **faults):
        super().__init__(fileno=sock.detach())
        self.faults = faults
        self.calls = []

    def _note(self, name):
        self.calls.append(name)
        if name in self.faults:
            raise OSError("injected %s failure" % name)

    def sendall(self, data, *args):
        self._note("sendall")
        return super().sendall(data, *args)

    def settimeout(self, value):
        self._note("settimeout")
        return super().settimeout(value)

    def getsockname(self):
        self._note("getsockname")
        return super().getsockname()

    def shutdown(self, how):
        self._note("shutdown")
        return super().shutdown(how)

    def close(self):
        self.calls.append("close")
        super().close()
        if "close" in self.faults:
            raise OSError("injected close failure")


def tcp_pair():
    """Connected loopback TCP sockets (AF_INET: handle_http reads getsockname()[1], unlike AF_UNIX)."""
    listener = socket.socket()
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(5)
    near = socket.create_connection(listener.getsockname(), timeout=5)
    far, _ = listener.accept()
    listener.close()
    return near, far


def flaky_pair(**faults):
    near, far = tcp_pair()
    far.settimeout(5)
    return FlakySocket(near, **faults), far


def drain(sock):
    """Everything the peer sent until EOF."""
    data = b""
    while True:
        chunk = sock.recv(65536)
        if not chunk:
            return data
        data += chunk


class Captured:
    """Collects stdout/stderr written by the code under test."""

    def __enter__(self):
        self.out, self.err = io.StringIO(), io.StringIO()
        self._stack = contextlib.ExitStack()
        self._stack.enter_context(contextlib.redirect_stdout(self.out))
        self._stack.enter_context(contextlib.redirect_stderr(self.err))
        return self

    def __exit__(self, *exc):
        self._stack.close()

    @property
    def text(self):
        return self.out.getvalue() + self.err.getvalue()


GET_HEAD = b"GET /v1/models?token=abc HTTP/1.1\r\nHost: agent.local\r\n\r\n"


def serve_once(far, reply=b""):
    """Thread body helper: read one request head from ``far``, answer ``reply``, close; returns the thread."""
    seen = {}

    def run():
        got = b""
        while b"\r\n\r\n" not in got:
            chunk = far.recv(4096)
            if not chunk:
                break
            got += chunk
        seen["request"] = got
        if reply:
            far.sendall(reply)
        far.close()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.seen = seen
    return thread


class SocketCase(unittest.TestCase):
    def sockets(self, **faults):
        sock, far = flaky_pair(**faults)
        self.addCleanup(far.close)
        self.addCleanup(lambda: socket.socket.close(sock))
        return sock, far


class ResponseConstantTests(unittest.TestCase):
    def test_error_responses_are_exact_http_messages(self):
        self.assertEqual(egress.BAD_GATEWAY,
                         b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
        self.assertEqual(egress.BAD_REQUEST,
                         b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")


class HeadParsingFailureTests(SocketCase):
    def test_read_head_recv_error_is_connection_closed(self):
        class Broken:
            def recv(self, size):
                raise OSError("reset")

        with self.assertRaises(ValueError) as caught:
            egress.read_head(Broken(), 100)
        self.assertEqual(str(caught.exception), "connection closed")

    def test_read_head_eof_is_connection_closed(self):
        near, far = socket.socketpair()
        self.addCleanup(near.close)
        far.sendall(b"GET / HT")
        far.close()
        with self.assertRaises(ValueError) as caught:
            egress.read_head(near, 100)
        self.assertEqual(str(caught.exception), "connection closed")

    def test_rewrite_head_without_terminator_is_completed(self):
        rewritten = egress.rewrite_head(b"GET / HTTP/1.1\r\nHost: a", KEY, "h", 80, auth_style="bearer")
        self.assertEqual(rewritten, b"GET / HTTP/1.1\r\nHost: h:80\r\nAuthorization: Bearer " + KEY.encode()
                         + b"\r\nConnection: close\r\n\r\n")


class RelayFailureTests(SocketCase):
    def test_close_errors_never_escape_and_both_sockets_are_closed(self):
        a, a_far = self.sockets(close=True)
        b, b_far = self.sockets(close=True)
        a_far.close()
        b_far.close()
        egress.relay(a, b, 2)
        self.assertEqual(a.calls.count("close"), 1)
        self.assertEqual(b.calls.count("close"), 1)
        self.assertEqual((a.fileno(), b.fileno()), (-1, -1))

    def test_half_close_shutdown_error_is_ignored(self):
        a, a_far = self.sockets()
        b, b_far = self.sockets(shutdown=True)
        a_far.close()
        b_far.close()
        egress.relay(a, b, 2)
        self.assertIn("shutdown", b.calls)
        self.assertEqual((a.fileno(), b.fileno()), (-1, -1))

    def test_deregister_swallows_selector_errors(self):
        selector = mock.Mock()
        selector.unregister.side_effect = KeyError("gone")
        self.assertIsNone(egress._deregister(selector, mock.Mock(fileobj="conn")))
        selector.unregister.assert_called_once_with("conn")


class RelayIdleTimeoutTests(SocketCase):
    def test_idle_timeout_still_applies_after_one_side_reaches_eof(self):
        """One peer closes, the other stays open and silent: relay must return at the idle timeout.

        A selector that counts ``select`` calls turns a busy loop into a clean failure
        (the selector raises after 100 calls) instead of hanging the suite.
        """
        calls = []

        class CountingSelector(selectors.DefaultSelector):
            def select(self, timeout=None):
                calls.append(timeout)
                if len(calls) > 100:
                    raise RuntimeError("relay is spinning: select called %d times" % len(calls))
                return super().select(timeout)

        a, a_far = self.sockets()
        b, b_far = self.sockets()
        b_far.close()  # EOF on b; a_far stays open and sends nothing
        with mock.patch.object(egress.selectors, "DefaultSelector", CountingSelector):
            egress.relay(a, b, 0.3)
        self.assertLessEqual(len(calls), 5)
        self.assertEqual((a.fileno(), b.fileno()), (-1, -1))
        self.assertEqual(drain(a_far), b"")  # a was closed by relay


class SafeHelperTests(SocketCase):
    def test_respond_swallows_send_errors_and_sends_nothing(self):
        sock, far = self.sockets(sendall=True)
        self.assertIsNone(egress._respond(sock, egress.BAD_GATEWAY))
        sock.close()
        self.assertEqual(drain(far), b"")

    def test_respond_delivers_body(self):
        sock, far = self.sockets()
        egress._respond(sock, egress.BAD_REQUEST)
        sock.close()
        self.assertEqual(drain(far), egress.BAD_REQUEST)

    def test_safe_close_swallows_close_error_after_closing(self):
        sock, _ = self.sockets(close=True)
        self.assertIsNone(egress._safe_close(sock))
        self.assertEqual((sock.calls, sock.fileno()), (["close"], -1))

    def test_write_log_swallows_stderr_errors(self):
        broken = mock.Mock()
        broken.write.side_effect = OSError("stderr closed")
        with mock.patch.object(sys, "stderr", broken):
            self.assertIsNone(egress._write_log("line\n"))
        broken.write.assert_called_once_with("line\n")

    def test_reject_client_shuts_down_then_closes_and_peer_sees_eof(self):
        sock, far = self.sockets()
        egress._reject_client(sock)
        self.assertEqual(sock.calls, ["shutdown", "close"])
        self.assertEqual(drain(far), b"")

    def test_reject_client_still_closes_when_shutdown_fails(self):
        sock, far = self.sockets(shutdown=True)
        egress._reject_client(sock)
        self.assertEqual(sock.calls, ["shutdown", "close"])
        self.assertEqual(sock.fileno(), -1)


class HandleHttpFailureTests(SocketCase):
    def run_handler(self, client, connect, **kwargs):
        with Captured() as captured:
            egress.handle_http(client, UPSTREAM, KEY, 2, 4096, connect=connect, **kwargs)
        self.assertNotIn(KEY, captured.text)
        return captured

    def test_upstream_connect_failure_returns_exact_502_and_closes_client(self):
        client, far = self.sockets()
        far.sendall(GET_HEAD)
        seen = []

        def refuse(address, timeout):
            seen.append((address, timeout))
            raise ConnectionRefusedError("refused")

        captured = self.run_handler(client, refuse)
        self.assertEqual(seen, [(UPSTREAM, egress.CONNECT_TIMEOUT)])
        self.assertEqual(drain(far), egress.BAD_GATEWAY)
        self.assertEqual(client.fileno(), -1)
        self.assertRegex(captured.text, r"^http \d+ REJECT bad_gateway\n$")

    def test_502_is_sent_even_if_client_already_gone(self):
        client, far = self.sockets(sendall=True)
        far.sendall(GET_HEAD)

        def refuse(address, timeout):
            raise OSError("down")

        self.run_handler(client, refuse)
        self.assertEqual(drain(far), b"")
        self.assertEqual(client.fileno(), -1)

    def test_malformed_head_gets_exact_400_without_connecting(self):
        client, far = self.sockets()
        far.sendall(b"BREW / HTTP/1.1\r\n\r\n")
        connect = mock.Mock()
        self.run_handler(client, connect)
        connect.assert_not_called()
        self.assertEqual(drain(far), egress.BAD_REQUEST)
        self.assertEqual(client.fileno(), -1)

    def test_upstream_settimeout_failure_does_not_stop_the_relay(self):
        client, far = self.sockets()
        upstream, upstream_far = self.sockets(settimeout=True)
        far.sendall(GET_HEAD)
        far.shutdown(socket.SHUT_WR)
        reply = b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"
        worker = serve_once(upstream_far, reply)
        captured = self.run_handler(client, lambda address, timeout: upstream)
        worker.join(5)
        self.assertEqual(drain(far), reply)
        self.assertIn("settimeout", upstream.calls)
        self.assertIn(b"x-api-key: " + KEY.encode(), worker.seen["request"])
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))
        self.assertRegex(captured.err.getvalue(), r"^http \d+ GET /v1/models -> upstream\.invalid:4443\n$")
        self.assertNotIn("token=abc", captured.text)

    def test_upstream_send_failure_closes_both_and_sends_nothing_back(self):
        client, far = self.sockets()
        upstream, upstream_far = self.sockets(sendall=True)
        far.sendall(GET_HEAD)
        captured = self.run_handler(client, lambda address, timeout: upstream)
        self.assertEqual(drain(far), b"")
        self.assertEqual(drain(upstream_far), b"")
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))
        # nothing was relayed, so only a reject line is logged, not a route line
        self.assertRegex(captured.text, r"^http \d+ REJECT upstream_send_failed\n$")

    def test_getsockname_failure_logs_listen_port_zero(self):
        client, far = self.sockets(getsockname=True)
        upstream, upstream_far = self.sockets()
        far.sendall(GET_HEAD)
        far.shutdown(socket.SHUT_WR)
        worker = serve_once(upstream_far)
        captured = self.run_handler(client, lambda address, timeout: upstream)
        worker.join(5)
        self.assertEqual(captured.err.getvalue(), "http 0 GET /v1/models -> upstream.invalid:4443\n")
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))

    def test_relay_exception_is_swallowed_and_both_sockets_closed(self):
        client, far = self.sockets()
        upstream, _ = self.sockets()
        far.sendall(GET_HEAD)
        with mock.patch.object(egress, "relay", side_effect=RuntimeError("boom")):
            captured = self.run_handler(client, lambda address, timeout: upstream, log_prefix="https")
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))
        self.assertTrue(captured.err.getvalue().startswith("https "))
        self.assertTrue(captured.err.getvalue().endswith(" GET /v1/models -> upstream.invalid:4443\n"))

    def test_close_errors_after_relay_do_not_escape(self):
        client, far = self.sockets(close=True)
        upstream, upstream_far = self.sockets(close=True)
        far.sendall(GET_HEAD)
        far.shutdown(socket.SHUT_WR)
        worker = serve_once(upstream_far)
        self.run_handler(client, lambda address, timeout: upstream)
        worker.join(5)
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))


class HandleTcpFailureTests(SocketCase):
    def run_handler(self, client, connect):
        with Captured() as captured:
            egress.handle_tcp(client, UPSTREAM, 2, connect=connect)
        self.assertNotIn(KEY, captured.text)
        return captured

    def test_connect_failure_closes_client_without_response_or_log(self):
        client, far = self.sockets()

        def refuse(address, timeout):
            raise OSError("down")

        captured = self.run_handler(client, refuse)
        self.assertEqual(drain(far), b"")
        self.assertEqual(client.fileno(), -1)
        self.assertEqual(captured.text, "")

    def test_settimeout_and_getsockname_failures_do_not_stop_the_relay(self):
        client, far = self.sockets(getsockname=True)
        upstream, upstream_far = self.sockets(settimeout=True)
        far.sendall(b"ping")
        far.shutdown(socket.SHUT_WR)

        def echo():
            upstream_far.sendall(upstream_far.recv(4))
            upstream_far.close()

        worker = threading.Thread(target=echo, daemon=True)
        worker.start()
        captured = self.run_handler(client, lambda address, timeout: upstream)
        worker.join(5)
        self.assertEqual(drain(far), b"ping")
        self.assertEqual(captured.err.getvalue(), "tcp 0 -> upstream.invalid:4443\n")
        self.assertIn("settimeout", upstream.calls)
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))

    def test_relay_exception_is_swallowed_and_both_sockets_closed(self):
        client, _ = self.sockets()
        upstream, _ = self.sockets()
        with mock.patch.object(egress, "relay", side_effect=RuntimeError("boom")):
            captured = self.run_handler(client, lambda address, timeout: upstream)
        self.assertEqual((client.fileno(), upstream.fileno()), (-1, -1))
        self.assertTrue(captured.err.getvalue().endswith(" -> upstream.invalid:4443\n"))


class MainInProcessTests(unittest.TestCase):
    """main() without a child process, so the serve/shutdown lines are measured by coverage.

    ``signal.signal`` is replaced by a recorder; a timer then delivers the recorded
    handler exactly as the OS would on SIGTERM / SIGINT.
    """

    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def run_until(self, argv, signum):
        handlers = {}

        def deliver():
            # Fall back to any registered handler so a missing one fails the assertion below, not hangs main().
            handler = handlers.get(signum) or next(iter(handlers.values()))
            handler(signum, None)

        timer = threading.Timer(0.4, deliver)
        timer.start()
        self.addCleanup(timer.cancel)
        real_start = egress.start
        self.servers = []

        def recording_start(*args, **kwargs):
            self.servers.extend(real_start(*args, **kwargs))
            return self.servers

        with Captured() as captured, \
                mock.patch.object(egress, "start", side_effect=recording_start), \
                mock.patch.object(egress.signal, "signal", side_effect=lambda n, h: handlers.setdefault(n, h)):
            code = egress.main(argv)
        self.assertIn(signum, handlers)
        return code, captured

    def test_sigterm_and_sigint_stop_serving_with_exit_0_and_close_listeners(self):
        for signum in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(signal=signum.name):
                port = self.free_port()
                code, captured = self.run_until(
                    ["--bind", "127.0.0.1", "--tcp", "%d=127.0.0.1:9" % port], signum)
                self.assertEqual(code, 0)
                self.assertEqual(captured.out.getvalue(), "ready %d\n" % port)
                self.assertEqual(captured.err.getvalue(), "")
                self.assertEqual([server.socket.fileno() for server in self.servers], [-1])  # listener closed
                with self.assertRaises(OSError):
                    socket.create_connection(("127.0.0.1", port), timeout=2).close()

    def test_duplicate_tcp_listen_port_exits_2(self):
        port = self.free_port()
        with Captured() as captured:
            code = egress.main(["--tcp", "%d=127.0.0.1:9" % port, "--tcp", "%d=127.0.0.1:10" % port])
        self.assertEqual((code, captured.out.getvalue()), (2, ""))
        self.assertEqual(captured.err.getvalue(), "duplicate listen port: %d\n" % port)

    def test_duplicate_http_listen_port_exits_2(self):
        with Captured() as captured:
            code = egress.main(["--http", "7001=127.0.0.1:9", "--http", "7001=127.0.0.1:10", "--key-file", "unused"])
        self.assertEqual((code, captured.out.getvalue()), (2, ""))
        self.assertEqual(captured.err.getvalue(), "duplicate listen port: 7001\n")

    def test_tcp_only_route_does_not_need_a_key_file(self):
        port = self.free_port()
        code, captured = self.run_until(["--bind", "127.0.0.1", "--tcp", "%d=127.0.0.1:9" % port], signal.SIGTERM)
        self.assertEqual((code, captured.out.getvalue(), captured.err.getvalue()), (0, "ready %d\n" % port, ""))

    def test_tcp_only_route_with_unreadable_key_file_still_fails(self):
        port = self.free_port()
        with Captured() as captured:
            code = egress.main(["--tcp", "%d=127.0.0.1:9" % port, "--key-file", "/nonexistent-dir/key"])
        self.assertEqual((code, captured.out.getvalue()), (2, ""))
        self.assertEqual(captured.err.getvalue(), "key file missing or empty\n")

    def test_ready_line_lists_sorted_ports(self):
        servers = [mock.Mock(server_address=("127.0.0.1", port)) for port in (9000, 80, 8080)]
        self.assertEqual(egress._ready_line(servers), "ready 80 8080 9000")


class GatewayProcessTests(unittest.TestCase):
    """Runs ``python3 -m bench.egress`` as a child process; only our own child is signalled."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="egress-paths-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.key_file = self.tmp / "key"
        self.key_file.write_text(KEY + "\n")

    def start(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        proc = subprocess.Popen([sys.executable, "-m", "bench.egress", *args], cwd=ROOT, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.reap, proc)
        return proc

    @staticmethod
    def reap(proc):
        if proc.poll() is None:  # safety net only: tests wait for a clean exit themselves
            proc.kill()
        proc.wait(10)
        proc.stdout.close()
        proc.stderr.close()

    def finish(self, proc, timeout=15):
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err

    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            return sock.getsockname()[1]

    def ready(self, proc):
        watchdog = threading.Timer(15, proc.kill)
        watchdog.start()
        try:
            return proc.stdout.readline()
        finally:
            watchdog.cancel()

    def test_invalid_route_exits_2_with_message_and_no_key(self):
        proc = self.start("--bind", "127.0.0.1", "--tcp", "oops", "--key-file", str(self.key_file))
        code, out, err = self.finish(proc)
        self.assertEqual((code, out, err), (2, "", "invalid route: oops\n"))

    def test_missing_key_file_exits_2(self):
        port = self.free_port()
        proc = self.start("--bind", "127.0.0.1", "--http", "%d=127.0.0.1:9" % port, "--key-file", str(self.tmp / "absent"))
        self.assertEqual(self.finish(proc), (2, "", "key file missing or empty\n"))

    def test_bind_failure_exits_2_with_bind_failed_message(self):
        with socket.socket() as occupier:
            occupier.bind(("127.0.0.1", 0))
            occupier.listen(1)
            port = occupier.getsockname()[1]
            proc = self.start("--bind", "127.0.0.1", "--http", "%d=127.0.0.1:9" % port, "--key-file", str(self.key_file))
            code, out, err = self.finish(proc)
        self.assertEqual((code, out), (2, ""))
        self.assertTrue(err.startswith("bind failed: "))
        self.assertTrue(err.endswith("\n"))
        self.assertNotIn(KEY, err)

    def test_sigterm_stops_gateway_with_exit_0_and_ready_line(self):
        self.assert_clean_stop(signal.SIGTERM)

    def test_sigint_stops_gateway_with_exit_0(self):
        self.assert_clean_stop(signal.SIGINT)

    def assert_clean_stop(self, sig):
        port, dead = self.free_port(), self.free_port()
        proc = self.start("--bind", "127.0.0.1", "--http", "%d=127.0.0.1:%d" % (port, dead),
                          "--key-file", str(self.key_file), "--idle-timeout", "2")
        self.assertEqual(self.ready(proc), "ready %d\n" % port)
        with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
            client.sendall(GET_HEAD)
            reply = drain(client)
        self.assertEqual(reply, egress.BAD_GATEWAY)  # upstream refused: exact 502
        proc.send_signal(sig)
        code, out, err = self.finish(proc)
        self.assertEqual(code, 0)
        self.assertEqual(out, "")  # the ready line was already consumed
        self.assertNotIn(KEY, out + err)
        self.assertNotIn("Traceback", err)

    def test_module_guard_propagates_exit_code(self):
        proc = self.start()
        code, out, err = self.finish(proc)
        self.assertEqual((code, out, err), (2, "", "at least one --http, --https or --tcp route is required\n"))


if __name__ == "__main__":
    unittest.main()
