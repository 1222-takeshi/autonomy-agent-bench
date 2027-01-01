"""Egress gateway: forward fixed listen ports to fixed upstreams and inject a key.

The agent under test sits on an internal Docker network with no route out.
This gateway lives on that network and on the default bridge. Each listen port
forwards to exactly one upstream, and for plain-HTTP routes it swaps a dummy
credential for the real one read from a key file before forwarding. Nothing else
is reachable. Standard library only.
"""
import argparse
import http.client
import io
import json
import os
import re
import selectors
import ssl
import signal
import socket
import socketserver
import stat
import sys
import threading
from pathlib import Path

DEFAULT_IDLE_TIMEOUT = 600
DEFAULT_MAX_HEAD_BYTES = 65536
DEFAULT_MAX_CONNECTIONS = 64
HOP_HEADERS = frozenset(("connection", "proxy-connection", "keep-alive",
                         "proxy-authorization", "te", "upgrade"))
AUTH_HEADERS = frozenset(("authorization", "x-api-key"))
AUTH_STYLES = ("both", "x-api-key", "bearer")
CHUNK_SIZE = 65536
RESPONSES_PATH = "/v1/responses"
RESPONSES_LITE_HEADER = "x-openai-internal-codex-responses-lite"
MAX_PAYLOAD_BYTES = 8 * 1024 * 1024
MESSAGES_PATH = b"/v1/messages"
COUNT_TOKENS_PATH = MESSAGES_PATH + b"/count_tokens"
CLAUDE_TOOLS = ("Bash", "Read", "Edit", "Write", "Glob", "Grep", "TodoWrite")
MODEL_ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._:-]{0,255}"
RESPONSE_MODEL_HEADERS = ("openai-model", "x-openai-model")
RESPONSES_FAILURE = (
    b'event: response.failed\ndata: {"type":"response.failed","response":'
    b'{"error":{"code":"upstream_error","message":"Upstream response failed"}}}\n\n'
)
MESSAGES_FIELDS = frozenset({
    "model", "messages", "system", "tools", "tool_choice", "max_tokens", "stream",
    "thinking", "output_config", "metadata", "stop_sequences", "context_management",
    "temperature", "top_k", "top_p", "service_tier", "cache_control", "speed",
})
RESPONSES_FIELDS = frozenset({
    "model", "instructions", "input", "tools", "tool_choice", "parallel_tool_calls",
    "reasoning", "store", "stream", "include", "prompt_cache_key", "text", "client_metadata",
})
LOCAL_INPUT_TYPES = (
    "message", "reasoning", "function_call", "function_call_output",
    "custom_tool_call", "custom_tool_call_output", "compaction", "additional_tools",
)
CONNECT_TIMEOUT = 30
ALLOWED_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE",
                             "OPTIONS"})

HOST_RE = re.compile(r"[A-Za-z0-9.-]+")
# RFC 9110 field-name token: no whitespace allowed at all.
TOKEN_RE = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+")
# rewrite_head splits on "\r\n" only; a bare LF, bare CR or NUL left inside one
# line could be read upstream as a line break of its own (header injection).
LINE_CTL_RE = re.compile(r"[\r\n\x00]")

_BAD_PREFIX = "HTTP/1.1 %s\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
_LOG_LOCK = threading.Lock()
BAD_REQUEST = (_BAD_PREFIX % "400 Bad Request").encode("latin-1")
BAD_GATEWAY = (_BAD_PREFIX % "502 Bad Gateway").encode("latin-1")
BUDGET_EXHAUSTED = (_BAD_PREFIX % "429 Too Many Requests").encode("latin-1")


# ValueError text -> reason code for the one-line reject log. An unlisted text is
# logged as bad_request, so a new check can never put its message in the log.
REJECT_REASONS = {
    "head too large": "head_too_large",
    "connection closed": "connection_closed",
    "method not allowed": "method_not_allowed",
    "bad request line": "bad_request_line",
    "bad header": "bad_header",
}
DEFAULT_REJECT_REASON = "bad_request"


class UsageError(Exception):
    """The gateway itself was invoked badly: bad argv, key, or listen port."""


class ConnectionClosed(ValueError):
    """The peer closed or broke the connection; ``received`` bytes had arrived."""

    def __init__(self, received):
        super().__init__("connection closed")
        self.received = received


def parse_route(spec):
    """Split ``LISTEN=HOST:PORT`` into ``(listen_port, host, port)``.

    Raises ``UsageError`` naming ``spec`` unless the listen and upstream ports
    are ints in 1..65535 and the host is a non-empty ``[A-Za-z0-9.-]+`` string.
    """
    match = re.fullmatch(r"(\d+)=(.+)", spec)
    if not match:
        raise UsageError("invalid route: " + spec)
    listen, rest = match.group(1), match.group(2)
    host, _, port = rest.rpartition(":")
    if not host or not HOST_RE.fullmatch(host):
        raise UsageError("invalid route: " + spec)
    try:
        listen_port = int(listen)
        upstream_port = int(port)
    except ValueError:
        raise UsageError("invalid route: " + spec)
    if not (1 <= listen_port <= 65535) or not (1 <= upstream_port <= 65535):
        raise UsageError("invalid route: " + spec)
    return (listen_port, host, upstream_port)


def read_key(path, *, private=False):
    """Return the stripped key text read from ``path``.

    Raises ``UsageError("key file missing or empty")`` on any read failure or
    content that is empty after stripping, or ``UsageError`` if the stripped
    key contains a line break or NUL; the key text never appears in a message.
    With private=True, validate the opened file before reading it.
    """
    try:
        # どちらの経路も改行を変換せず、raw の内容をそのまま検査する。
        if private:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, encoding="latin-1", newline="") as handle:
                mode = os.fstat(handle.fileno()).st_mode
                if not stat.S_ISREG(mode) or stat.S_IMODE(mode) != 0o600:
                    raise UsageError("key file must be a regular file with mode 600")
                text = handle.read()
        else:
            text = Path(path).read_bytes().decode("latin-1")
    except (OSError, ValueError):
        raise UsageError("key file missing or empty")
    stripped = text.strip()
    if not stripped:
        raise UsageError("key file missing or empty")
    if LINE_CTL_RE.search(stripped):
        raise UsageError("key file contains line break or NUL")
    return stripped


def read_head(sock, max_bytes):
    """Return ``(head, rest)`` for ``sock`` up to and including the terminator.

    ``head`` keeps the terminator; ``rest`` holds any bytes read past it.
    Raises ``ValueError("head too large")`` past ``max_bytes`` without the
    terminator, or ``ConnectionClosed`` (a ``ValueError`` saying "connection
    closed") when the peer closes or errors.
    """
    buffer = b""
    while True:
        if len(buffer) > max_bytes:
            raise ValueError("head too large")
        cut = buffer.find(b"\r\n\r\n")
        if cut != -1:
            return buffer[:cut + 4], buffer[cut + 4:]
        try:
            data = sock.recv(CHUNK_SIZE)
        except OSError:
            raise ConnectionClosed(len(buffer))
        if not data:
            raise ConnectionClosed(len(buffer))
        buffer += data


def rewrite_head(head, key, upstream_host, upstream_port,
                 auth_style="both", default_port=None):
    """Return the request head rewritten to reach ``upstream_host:upstream_port``.

    Validates the request line, drops hop and auth headers, resets ``Host`` (all
    cases, all counts), and appends ``Host``, the auth header(s) the style asks
    for (``Authorization`` before ``x-api-key``) and ``Connection: close``. Other
    headers keep their original order and case. ``default_port`` suppresses the
    ``:port`` on ``Host`` when it equals ``upstream_port`` (the HTTPS case).
    Raises ``ValueError`` on a bad request line, header, obs-fold continuation,
    a bare LF, bare CR or NUL in the request line or any header line, or an
    unknown ``auth_style``.
    """
    if auth_style not in AUTH_STYLES:
        raise ValueError("unknown auth style: %r" % (auth_style,))
    text = head.decode("latin-1")
    cut = text.find("\r\n\r\n")
    if cut == -1:
        text = text + "\r\n\r\n"
        cut = len(text) - 4
    request_line, rest = text[:cut].split("\r\n", 1)
    request_line, rest_lines = request_line, rest.split("\r\n")
    parts = request_line.split(" ")
    if parts[0] not in ALLOWED_METHODS:
        raise ValueError("method not allowed")
    if (len(parts) != 3 or not parts[2].startswith("HTTP/1.")
            or not parts[1].startswith("/") or LINE_CTL_RE.search(request_line)):
        raise ValueError("bad request line")
    headers = []
    for raw in rest_lines:
        if raw[:1] in (" ", "\t") or LINE_CTL_RE.search(raw):
            raise ValueError("bad header")
        if ":" not in raw:
            raise ValueError("bad header")
        name = raw.split(":", 1)[0]
        if not TOKEN_RE.fullmatch(name):
            raise ValueError("bad header")
        lower = name.lower()
        if lower in HOP_HEADERS or lower in AUTH_HEADERS or lower == "host":
            continue
        headers.append(raw)
    output = [request_line]
    output.extend(headers)
    if default_port is not None and default_port == upstream_port:
        output.append("Host: %s" % upstream_host)
    else:
        output.append("Host: %s:%d" % (upstream_host, upstream_port))
    if auth_style in ("bearer", "both"):
        output.append("Authorization: Bearer %s" % key)
    if auth_style in ("x-api-key", "both"):
        output.append("x-api-key: %s" % key)
    output.append("Connection: close")
    return ("\r\n".join(output) + "\r\n\r\n").encode("latin-1")


def tls_connector(ca_file=None):
    """Return ``connect(address, timeout)`` that TLS-wraps a fresh socket.

    ``ssl.create_default_context`` keeps hostname and certificate verification
    enabled, so a self-signed or mismatched upstream raises ``ssl.SSLError`` (an
    ``OSError`` subclass) that ``handle_http`` answers with a 502.
    """
    context = ssl.create_default_context(cafile=ca_file)

    def connect(address, timeout):
        sock = socket.create_connection(address, timeout=timeout)
        return context.wrap_socket(sock, server_hostname=address[0])

    return connect


def relay(a, b, idle_timeout):
    """Copy bytes both ways until both EOF or the idle timeout elapses.

    When one side reaches EOF, ``shutdown(SHUT_WR)`` is issued on the peer so a
    half-close propagates; that side keeps reading until the peer replies. Both
    sockets are closed before returning, and peer errors never propagate.
    """
    selector = selectors.DefaultSelector()
    peers = {a.fileno(): b, b.fileno(): a}

    def service(conn):
        peer = peers.get(conn.fileno())
        try:
            buffer = conn.recv(CHUNK_SIZE)
        except OSError:
            return b""
        if not buffer:
            if peer is not None:
                try:
                    peer.shutdown(socket.SHUT_WR)
                except OSError:
                    pass
            return b""
        try:
            peer.sendall(buffer)
        except OSError:
            pass
        return buffer

    regs = [(conn, selector.register(conn, selectors.EVENT_READ, service))
            for conn in (a, b)]
    try:
        while regs:
            events = selector.select(timeout=idle_timeout)
            if not events:
                break
            ready = {key.fileobj for key, _ in events}
            still = []
            for conn, reg in regs:
                if conn in ready:
                    moved = service(conn)
                    if moved:
                        still.append((conn, reg))
                    else:
                        _deregister(selector, reg)
                else:
                    still.append((conn, reg))
            regs = still
    finally:
        for conn in (a, b):
            try:
                conn.close()
            except OSError:
                pass


def _deregister(selector, reg):
    try:
        selector.unregister(reg.fileobj)
    except Exception:  # noqa: BLE001 - a deregister must never escape relay
        pass


def _respond(sock, body):
    try:
        sock.sendall(body)
    except OSError:
        pass


def _safe_close(sock):
    try:
        sock.close()
    except OSError:
        pass


def _write_log(line):
    """Append ``line`` to stderr; a write error must never escape the handler."""
    try:
        with _LOG_LOCK:
            sys.stderr.write(line)
    except OSError:
        pass


def _listen_port(client):
    try:
        return client.getsockname()[1]
    except OSError:
        return 0


def _log_reject(client, log_prefix, reason):
    """Log ``<prefix> <listen port> REJECT <reason>``; never the rejected input."""
    _write_log("%s %d REJECT %s\n" % (log_prefix, _listen_port(client), reason))


def _reject_client(client):
    """Drop a client that arrived with no free slot.

    Tears the connection down via ``SHUT_RDWR`` then close. Nothing is read and
    no response is sent, yet the peer observes a clean EOF rather than a reset
    (closing with unread data would otherwise send a RST).
    """
    try:
        client.shutdown(socket.SHUT_RDWR)
    except OSError:
        pass
    _safe_close(client)


def handle_http(client, upstream, key, idle_timeout, max_head_bytes,
                connect=socket.create_connection, auth_style="both",
                default_port=None, log_prefix="http", budget=None):
    """Read one request head, rewrite it, connect upstream, and relay the swap."""
    try:
        head, rest = read_head(client, max_head_bytes)
        request_line = head.split(b"\r\n", 1)[0]
        parts = request_line.split(b" ")
        method = path = ""
        if len(parts) == 3:
            method = parts[0].decode("latin-1")
            path = parts[1].split(b"?", 1)[0].decode("latin-1")
        head = rewrite_head(head, key, upstream[0], upstream[1],
                            auth_style=auth_style, default_port=default_port)
    except ValueError as exc:
        # A peer that sent nothing is a port probe, not a rejected request.
        if not (isinstance(exc, ConnectionClosed) and exc.received == 0):
            _log_reject(client, log_prefix,
                        REJECT_REASONS.get(str(exc), DEFAULT_REJECT_REASON))
        _respond(client, BAD_REQUEST)
        client.close()
        return
    if budget is not None and not budget.acquire(blocking=False):
        _respond(client, BUDGET_EXHAUSTED)
        client.close()
        return
    try:
        upstream_sock = connect(upstream, CONNECT_TIMEOUT)
    except OSError:
        _log_reject(client, log_prefix, "bad_gateway")
        _respond(client, BAD_GATEWAY)
        client.close()
        return
    try:
        upstream_sock.settimeout(idle_timeout)
    except OSError:
        pass
    try:
        upstream_sock.sendall(head + rest)
    except OSError:
        _log_reject(client, log_prefix, "upstream_send_failed")
        _safe_close(upstream_sock)
        _safe_close(client)
        return
    listen_port = _listen_port(client)
    try:
        relay(client, upstream_sock, idle_timeout)
    except Exception:  # noqa: BLE001 - a relay failure must not break the loop
        pass
    _safe_close(upstream_sock)
    _safe_close(client)
    _write_log("%s %d %s %s -> %s:%d\n"
               % (log_prefix, listen_port, method, path, upstream[0], upstream[1]))


def _local_tools(tools):
    return isinstance(tools, list) and all(
        isinstance(tool, dict) and (
            tool.get("type") in ("function", "custom") or
            (tool.get("type") == "namespace" and isinstance(tool.get("tools"), list)
             and all(isinstance(entry, dict) and entry.get("type") in ("function", "custom")
                     for entry in tool["tools"])))
        for tool in tools)


def _text_content(value):
    return value is None or isinstance(value, str) or (
        isinstance(value, list) and all(
            isinstance(part, dict) and part.get("type") in ("input_text", "output_text", "refusal")
            for part in value))


def _responses_body(client, model, max_head_bytes, reasoning_effort):
    """Return the validated payload and the pinned CLI's Responses Lite selection."""
    head, body = read_head(client, max_head_bytes + CHUNK_SIZE)
    if len(head) > max_head_bytes:
        raise ValueError("Responses headers too large")
    line, headers = head.split(b"\r\n", 1)
    if line != b"POST /v1/responses HTTP/1.1":
        raise ValueError("invalid Responses route")
    headers = http.client.parse_headers(io.BytesIO(headers))
    lite = headers.get_all(RESPONSES_LITE_HEADER, [])
    if lite not in ([], ["true"]):
        raise ValueError("invalid Responses Lite header")
    lengths = headers.get_all("Content-Length", ())
    if (len(lengths) != 1 or "Transfer-Encoding" in headers or "Content-Encoding" in headers
            or not re.fullmatch(r"[0-9]{1,8}", lengths[0])):
        raise ValueError("invalid Responses framing")
    size = int(lengths[0])
    if not 0 < size <= MAX_PAYLOAD_BYTES or len(body) > size:
        raise ValueError("invalid Responses body length")
    if len(body) < size:
        with client.makefile("rb") as reader:
            body += reader.read(size - len(body))
    if len(body) != size:
        raise ValueError("incomplete Responses body")
    request = json.loads(body)
    if (not isinstance(request, dict) or request.keys() - RESPONSES_FIELDS
            or request.get("model") != model or request.get("stream") is not True
            or not isinstance(request.get("input"), list) or not _local_tools(request.get("tools", []))):
        raise ValueError("invalid Responses payload")
    reasoning = request.get("reasoning")
    if not isinstance(reasoning, dict) or reasoning.get("effort") != reasoning_effort:
        raise ValueError("invalid Responses reasoning effort")
    # テキストのベンチマークに、外部から取得するファイルや画像を渡さない。
    for item in request["input"]:
        if not isinstance(item, dict) or item.get("type") not in LOCAL_INPUT_TYPES:
            raise ValueError("invalid Responses input")
        if item["type"] == "additional_tools" and (not lite or not _local_tools(item.get("tools"))):
            raise ValueError("invalid additional Responses tools")
        for field in ("content", "output"):
            if field in item and not _text_content(item[field]):
                raise ValueError("invalid Responses content")
    request.pop("client_metadata", None)
    request["store"] = False
    return json.dumps(request, allow_nan=False).encode("utf-8"), bool(lite)


def _token_count(value):
    return str(value) if type(value) is int and 0 <= value < 10 ** 12 else "missing"


class _AttemptBudget:
    """Count admitted upstream attempts independently of Docker log retention."""

    def __init__(self, limit):
        self.limit = limit
        self.count = 0
        self.closed = False
        self.lock = threading.Lock()

    def admit(self):
        with self.lock:
            if self.closed or self.count == self.limit:
                return False
            self.count += 1
            return True

    def close(self):
        with self.lock:
            self.closed = True
            return self.count


class _StreamMetrics:
    """Decode SSE and log numeric usage without recording model content."""

    def __init__(self):
        self.pending = b""
        self.data = bytearray()
        self.calls = set()
        self.model = None
        self.finished = False

    def feed(self, chunk):
        if self.finished:
            return
        lines = (self.pending + chunk).split(b"\n")
        self.pending = lines.pop()
        for line in lines:
            line = line.removesuffix(b"\r")
            if line.startswith(b"data:"):
                self.data.extend(line[5:].lstrip(b" ") + b"\n")
                if len(self.data) > MAX_PAYLOAD_BYTES:
                    self.close()
            elif not line and self.data:
                if self.prefix == "chat" and self.data.strip() == b"[DONE]":
                    self.done = True
                    self.close()
                    return
                try:
                    event = json.loads(self.data)
                except (ValueError, RecursionError):
                    event = None
                if isinstance(event, dict):
                    self._event(event)
                else:
                    self.close()
                self.data.clear()
            if self.finished:
                return
        if len(self.pending) + len(self.data) > MAX_PAYLOAD_BYTES:
            self.close()

    def close(self):
        if not self.finished:
            self.finished = True
            _write_log("%s metrics unavailable %d\n" % (self.prefix, len(self.calls)))

    def _record(self, cached, output, input_tokens, *, partial=False):
        model = self.model
        pattern = r"[A-Za-z0-9][A-Za-z0-9._:+/-]{0,255}" if self.prefix == "chat" else MODEL_ID_PATTERN
        if not isinstance(model, str) or not re.fullmatch(pattern, model):
            model = "-"
        _write_log("%s metrics%s %d %s %s %s %s\n" % (
            self.prefix, " partial" if partial else "", len(self.calls),
            _token_count(cached), _token_count(output), _token_count(input_tokens), model))
        self.finished = True

    def record_no_generation(self, reason):
        _write_log(f"{self.prefix} metrics {reason}\n")
        self.finished = True

    def _call(self, call_id):
        if not isinstance(call_id, str) or not call_id:
            self.close()
        elif call_id not in self.calls:
            self.calls.add(call_id)
            _write_log(self.prefix + " tool observed\n")


class _ResponsesMetrics(_StreamMetrics):
    prefix = "responses"

    def __init__(self):
        super().__init__()
        self.model_conflict = False

    def observe_model(self, value):
        if (not isinstance(value, str) or not re.fullmatch(MODEL_ID_PATTERN, value)
                or self.model not in (None, value)):
            self.model_conflict = True
        self.model = None if self.model_conflict else value

    def _event(self, event):
        response = event.get("response")
        nested = response.get("headers") if isinstance(response, dict) else None
        for headers in (nested, event.get("headers")):
            if isinstance(headers, dict):
                for name, value in headers.items():
                    if name.lower() in RESPONSE_MODEL_HEADERS:
                        # Codex は SSE ヘッダーの配列では先頭要素を参照する。
                        while isinstance(value, list) and value:
                            value = value[0]
                        self.observe_model(value)
        kind = event.get("type")
        if kind == "response.output_item.done":
            self._tool(event.get("item"))
        elif kind in ("response.completed", "response.incomplete"):
            if not isinstance(response, dict):
                self.close()
                return
            if kind == "response.incomplete":
                # 終了時の使用量は有効でも、ツール列は途中までしか観測できない。
                self._log_usage(response, partial=True)
                return
            if "model" in response:
                self.observe_model(response["model"])
            # Codex は完了イベントの output を省略できる。ツールは先行イベントから数える。
            output = response.get("output", [])
            if not isinstance(output, list):
                self.close()
                return
            for item in output:
                self._tool(item)
                if self.finished:
                    return
            self._log_usage(response)

    def _log_usage(self, response, *, partial=False):
        usage = response.get("usage")
        if not isinstance(usage, dict):
            usage = {}
        details = usage.get("input_tokens_details")
        cached = details.get("cached_tokens") if isinstance(details, dict) else None
        self._record(cached, usage.get("output_tokens"), usage.get("input_tokens"),
                     partial=partial)

    def _tool(self, item):
        if isinstance(item, dict) and item.get("type") in ("function_call", "custom_tool_call"):
            self._call(item.get("call_id"))


class _MessagesMetrics(_StreamMetrics):
    prefix = "messages"

    def __init__(self):
        super().__init__()
        self.started = False
        self.final_usage = False
        self.cached = self.output = self.input_tokens = None

    def _usage(self, usage):
        if not isinstance(usage, dict):
            return False
        # 想定外の複数生成でトップレベルのトークン数を確定しない。
        if "iterations" in usage:
            self.close()
            return False
        if "cache_read_input_tokens" in usage:
            self.cached = usage["cache_read_input_tokens"]
        if "input_tokens" in usage:
            self.input_tokens = usage["input_tokens"]
        output = usage.get("output_tokens")
        if _token_count(output) == "missing" or (self.output is not None and output < self.output):
            return False
        self.output = output
        return True

    def _tool(self, block):
        if not isinstance(block, dict):
            self.close()
        elif block.get("type") in ("compaction", "fallback"):
            self.close()
        elif block.get("type") in ("tool_use", "server_tool_use", "mcp_tool_use"):
            self._call(block.get("id"))

    def _event(self, event):
        kind = event.get("type")
        if kind == "message_start":
            message = event.get("message")
            if self.started or not isinstance(message, dict) or message.get("content") != []:
                self.close()
                return
            self.started = True
            self.model = message.get("model")
            self._usage(message.get("usage"))
        elif kind == "content_block_start":
            if self.started:
                self._tool(event.get("content_block"))
            else:
                self.close()
        elif kind == "message_delta":
            if self.started:
                self.final_usage = self._usage(event.get("usage"))
            else:
                self.close()
        elif kind in ("message_stop", "error"):
            self._record(self.cached, self.output, self.input_tokens, partial=not (
                kind == "message_stop" and self.started and self.final_usage))

    def message(self, doc):
        if (not isinstance(doc, dict) or doc.get("type") != "message"
                or not isinstance(doc.get("content"), list)):
            return
        self.model = doc.get("model")
        usage_valid = self._usage(doc.get("usage"))
        if self.finished:
            return
        for block in doc["content"]:
            self._tool(block)
            if self.finished:
                return
        self._record(self.cached, self.output, self.input_tokens, partial=not usage_valid)

    def close(self):
        if not self.finished:
            self._record(self.cached, self.output, self.input_tokens, partial=True)


CHAT_TOOLS = ("shell", "read", "edit", "write", "patch", "glob", "grep", "todowrite")


def _validate_chat_reasoning(message):
    fields = {"reasoning_content", "reasoning", "reasoning_text", "reasoning_opaque", "reasoning_details"}
    present = fields & message.keys()
    if present and message["role"] != "assistant":
        raise ValueError("reasoning requires an assistant message")
    for field in present - {"reasoning_details"}:
        if not isinstance(message[field], str):
            raise ValueError("invalid Chat reasoning text")
    if "reasoning_details" not in present:
        return
    details = message["reasoning_details"]
    if not isinstance(details, list):
        raise ValueError("invalid Chat reasoning details")
    for detail in details:
        if not isinstance(detail, dict):
            raise ValueError("invalid Chat reasoning detail")
        kind = detail.get("type")
        payloads = {"reasoning.text": "text", "reasoning.summary": "summary",
                    "reasoning.encrypted": "data", "summary": "summary", "encrypted": "encrypted"}
        if not isinstance(kind, str) or kind not in payloads:
            raise ValueError("invalid Chat reasoning detail type")
        payload = payloads[kind]
        common = {"id", "format", "index", "signature"} if kind.startswith("reasoning.") else set()
        if detail.keys() - {"type", payload} - common:
            raise ValueError("invalid Chat reasoning detail fields")
        if payload in detail:
            if not isinstance(detail[payload], str):
                raise ValueError("invalid Chat reasoning detail text")
        elif kind not in ("reasoning.text", "reasoning.summary"):
            raise ValueError("missing Chat reasoning detail text")
        for field in ("id", "signature"):
            if field in detail and detail[field] is not None and not isinstance(detail[field], str):
                raise ValueError("invalid Chat reasoning detail identifier")
        if "format" in detail and not isinstance(detail["format"], str):
            raise ValueError("invalid Chat reasoning detail format")
        if "index" in detail and (type(detail["index"]) is not int or detail["index"] < 0):
            raise ValueError("invalid Chat reasoning detail index")


def _validate_chat(request, model):
    fields = {"model", "messages", "tools", "tool_choice", "stream", "stream_options",
              "max_tokens", "max_completion_tokens", "temperature", "top_p",
              "stop", "seed", "presence_penalty", "frequency_penalty", "parallel_tool_calls",
              "reasoning_effort"}
    if (not isinstance(request, dict) or request.keys() - fields
            or request.get("model") != model
            or not isinstance(request.get("messages"), list)
            or type(request.get("stream", False)) is not bool):
        raise ValueError("invalid Chat request")
    for message in request["messages"]:
        if not isinstance(message, dict) or message.get("role") not in (
                "system", "developer", "user", "assistant", "tool"):
            raise ValueError("invalid Chat message")
        if message.keys() - {"role", "content", "tool_calls", "tool_call_id", "name", "reasoning_content",
                             "reasoning", "reasoning_text", "reasoning_opaque", "reasoning_details"}:
            raise ValueError("invalid Chat message fields")
        _validate_chat_reasoning(message)
        content = message.get("content")
        if content is not None and not isinstance(content, str):
            if not isinstance(content, list) or any(
                    not isinstance(part, dict) or part.get("type") != "text"
                    or not isinstance(part.get("text"), str) for part in content):
                raise ValueError("nonlocal Chat input")
    tools = request.get("tools", [])
    if not isinstance(tools, list) or any(
            not isinstance(tool, dict) or tool.get("type") != "function"
            or not isinstance(tool.get("function"), dict)
            or tool["function"].get("name") not in CHAT_TOOLS for tool in tools):
        raise ValueError("invalid Chat tools")


class _ChatMetrics(_StreamMetrics):
    prefix = "chat"

    def __init__(self):
        super().__init__()
        self.indices = set()
        self.done = False
        self.completed = False
        self.usage = None
        self.invalid = False

    def _event(self, event):
        if not isinstance(event.get("model"), str):
            self.invalid = True
        elif self.model not in (None, event["model"]):
            self.invalid = True
        else:
            self.model = event["model"]
        choices = event.get("choices")
        if not isinstance(choices, list):
            self.invalid = True
            return
        for choice in choices:
            if not isinstance(choice, dict) or choice.get("index") != 0 or self.completed:
                self.invalid = True
                continue
            delta = choice.get("delta", {})
            if not isinstance(delta, dict):
                self.invalid = True
                continue
            calls = delta.get("tool_calls", [])
            if not isinstance(calls, list):
                self.invalid = True
                continue
            for call in calls:
                if not isinstance(call, dict) or type(call.get("index")) is not int or call["index"] < 0:
                    self.invalid = True
                    continue
                index = call["index"]
                if index not in self.indices:
                    self.indices.add(index)
                    self._call(str(index))
            if choice.get("finish_reason") is not None:
                self.completed = choice["finish_reason"] in ("stop", "tool_calls")
                self.invalid |= not self.completed
        if event.get("usage") is not None:
            if self.usage is not None or not self.completed or not isinstance(event["usage"], dict):
                self.invalid = True
            self.usage = event["usage"]

    def close(self):
        if not self.finished:
            usage = self.usage if isinstance(self.usage, dict) else {}
            details = usage.get("prompt_tokens_details")
            cached = details.get("cached_tokens") if isinstance(details, dict) else None
            self._record(cached, usage.get("completion_tokens"), usage.get("prompt_tokens"),
                         partial=self.invalid or not self.completed or not self.done or self.usage is None)

    def message(self, doc):
        if not isinstance(doc, dict):
            self.invalid = True
            return
        choices = doc.get("choices")
        if not isinstance(choices, list) or len(choices) != 1:
            self.invalid = True
            return
        choice = choices[0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            self.invalid = True
            return
        delta = dict(choice["message"])
        calls = delta.get("tool_calls", [])
        if not isinstance(calls, list) or any(not isinstance(call, dict) for call in calls):
            self.invalid = True
            return
        self.done = True
        delta["tool_calls"] = [dict(call, index=i) for i, call in enumerate(calls)]
        self._event({**doc, "choices": [{**choice, "delta": delta}]})


def _messages_content(content, block_types):
    return isinstance(content, str) or (
        isinstance(content, list) and all(
            isinstance(block, dict) and block.get("type") in block_types
            and (block["type"] != "tool_result"
                 or _messages_content(block.get("content", ""), ("text",)))
            for block in content))


def _validate_messages(request, model):
    if (not isinstance(request, dict) or request.keys() - MESSAGES_FIELDS
            or request.get("model") != model):
        raise ValueError("invalid Messages payload")
    if "context_management" in request:
        context = request["context_management"]
        # 履歴の削除だけを許可し、追加生成を伴うコンパクションは拒否する。
        edit_types = ("clear_thinking_20251015", "clear_tool_uses_20250919")
        if (not isinstance(context, dict) or context.keys() != {"edits"}
                or not isinstance(context["edits"], list)
                or not all(isinstance(edit, dict) and edit.get("type") in edit_types
                           for edit in context["edits"])):
            raise ValueError("invalid Messages context management")
    tools = request.get("tools", [])
    if not isinstance(tools, list) or not all(
            isinstance(tool, dict) and tool.get("type", "custom") == "custom"
            and tool.get("name") in CLAUDE_TOOLS and isinstance(tool.get("input_schema"), dict)
            for tool in tools):
        raise ValueError("invalid Messages tools")
    messages = request.get("messages")
    block_types = ("text", "thinking", "redacted_thinking", "tool_use", "tool_result")
    if (not _messages_content(request.get("system", ""), ("text",))
            or not isinstance(messages, list) or not all(
                isinstance(message, dict) and _messages_content(message.get("content"), block_types)
                for message in messages)):
        raise ValueError("invalid Messages content")


def _unique_json_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def _reject_json_constant(_value):
    raise ValueError("invalid Messages JSON constant")


def _messages_request(client, upstream, key, auth_style, default_port, max_head_bytes, model, chat_path=None):
    head, body = read_head(client, max_head_bytes + CHUNK_SIZE)
    if len(head) > max_head_bytes:
        raise ValueError("Messages headers too large")
    head = rewrite_head(head, key, *upstream, auth_style=auth_style, default_port=default_port)
    line, raw_headers = head.split(b"\r\n", 1)
    method, target, version = line.split(b" ")
    path = target.partition(b"?")[0]
    if (method != b"POST" or path not in ((chat_path,) if chat_path else (MESSAGES_PATH, COUNT_TOKENS_PATH))
            or not re.fullmatch(rb"[!-~]+", target)
            or version not in (b"HTTP/1.0", b"HTTP/1.1")):
        raise ValueError("invalid Messages route")
    headers = http.client.parse_headers(io.BytesIO(raw_headers))
    lengths = headers.get_all("Content-Length", ())
    if (len(lengths) != 1 or "Transfer-Encoding" in headers or "Content-Encoding" in headers
            or not re.fullmatch(r"[0-9]{1,8}", lengths[0])):
        raise ValueError("invalid Messages framing")
    size = int(lengths[0])
    if not 0 < size <= MAX_PAYLOAD_BYTES or len(body) > size:
        raise ValueError("invalid Messages body length")
    if len(body) < size:
        with client.makefile("rb") as reader:
            body += reader.read(size - len(body))
    if len(body) != size:
        raise ValueError("incomplete Messages body")
    request = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_json_object,
                         parse_constant=_reject_json_constant)
    if chat_path:
        _validate_chat(request, model)
        if request.get("stream"):
            request["stream_options"] = {"include_usage": True}
            body = json.dumps(request).encode("utf-8")
            raw_headers = b"\r\n".join(field for field in raw_headers.split(b"\r\n")
                                         if not field.lower().startswith(b"content-length:"))
            raw_headers = b"Content-Length: %d\r\n" % len(body) + raw_headers
    else:
        _validate_messages(request, model)
    # CLI が生成した本文を保ち、レスポンスは圧縮なしで取得する。
    headers = [field for field in raw_headers.rstrip(b"\r\n").split(b"\r\n")
               if not field.lower().startswith(b"accept-encoding:")]
    return b"\r\n".join([line, *headers, b"Accept-Encoding: identity", b"", body]), path


def _messages_handler(upstream, key, idle_timeout, max_head_bytes, connect,
                      auth_style, default_port, budget, *, model, chat_path=None):
    def handle(client):
        try:
            request, path = _messages_request(
                client, upstream, key, auth_style, default_port, max_head_bytes, model, chat_path)
        except (ValueError, OSError, http.client.HTTPException, RecursionError):
            _respond(client, BAD_REQUEST)
            return
        if not budget.admit():
            _respond(client, BUDGET_EXHAUSTED)
            return
        _write_log(("chat" if chat_path else "messages") + " metrics started\n")
        metrics = _ChatMetrics() if chat_path else _MessagesMetrics()
        count_tokens = path == COUNT_TOKENS_PATH
        if count_tokens:
            # 照会は成否にかかわらず生成を伴わず、上流試行数には含める。
            metrics.record_no_generation("token_count")
        streaming = False
        sending = False
        try:
            with connect(upstream, CONNECT_TIMEOUT) as sock:
                sock.settimeout(idle_timeout)
                sending = True
                sock.sendall(request)
                with http.client.HTTPResponse(sock) as response:
                    response.begin()
                    content_type = response.headers.get_content_type()
                    if response.status != 200:
                        status = response.status if 400 <= response.status <= 599 else 502
                        _respond(client, (_BAD_PREFIX % ("%d Upstream error" % status)).encode("ascii"))
                        return
                    if response.getheader("Content-Encoding", "identity").lower() != "identity":
                        raise ValueError("unsupported Messages response encoding")
                    if content_type == "text/event-stream" and path == (chat_path or MESSAGES_PATH):
                        streaming = True
                        client.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n")
                        while chunk := response.read1(CHUNK_SIZE):
                            metrics.feed(chunk)
                            client.sendall(chunk)
                    elif content_type == "application/json":
                        data = response.read(MAX_PAYLOAD_BYTES + 1)
                        if len(data) > MAX_PAYLOAD_BYTES or response.length not in (None, 0):
                            raise ValueError("incomplete Messages response")
                        doc = json.loads(data)
                        if not count_tokens:
                            metrics.message(doc)
                        client.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                                       b"Connection: close\r\nContent-Length: %d\r\n\r\n" % len(data) + data)
                    else:
                        raise ValueError("unsupported Messages response type")
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            if not sending and not count_tokens:
                metrics.record_no_generation("not_sent")
            if not streaming:
                _respond(client, BAD_GATEWAY)
        finally:
            metrics.close()

    return handle


def _responses_frames(response):
    """Yield complete, bounded SSE frames, accepting LF, CRLF and CR."""
    pending = bytearray()
    trailing_cr = False
    scan_from = 0
    while chunk := response.read1(CHUNK_SIZE):
        if trailing_cr and chunk.startswith(b"\n"):
            chunk = chunk[1:]
        trailing_cr = chunk.endswith(b"\r")
        pending.extend(chunk.replace(b"\r\n", b"\n").replace(b"\r", b"\n"))
        while (end := pending.find(b"\n\n", scan_from)) != -1:
            if end > MAX_PAYLOAD_BYTES:
                raise ValueError("Responses SSE frame too large")
            yield bytes(pending[:end + 2])
            del pending[:end + 2]
            scan_from = 0
        if len(pending) > MAX_PAYLOAD_BYTES:
            raise ValueError("Responses SSE frame too large")
        scan_from = max(0, len(pending) - 1)


def _relay_responses(response, client, metrics):
    failure_types = ("response.failed", "error")
    for frame in _responses_frames(response):
        frame = frame.removeprefix(b"\xef\xbb\xbf")
        fields = [line.partition(b":") for line in frame.split(b"\n")]
        names = [value.removeprefix(b" ") for field, _, value in fields if field == b"event"]
        if any(name in (b"response.failed", b"error") for name in names):
            client.sendall(RESPONSES_FAILURE)
            return
        data = b"\n".join(value.removeprefix(b" ") for field, _, value in fields if field == b"data")
        if not data:
            if frame.startswith(b":"):
                client.sendall(b": keepalive\n\n")
            continue
        if data == b"[DONE]":
            return
        try:
            event = json.loads(data, object_pairs_hook=_unique_json_object)
        except (ValueError, RecursionError):
            event = None
        if not isinstance(event, dict) or event.get("type") in failure_types:
            client.sendall(RESPONSES_FAILURE)
            return
        if not metrics.finished:
            metrics._event(event)
        client.sendall(frame)
        if event.get("type") in ("response.completed", "response.incomplete"):
            return


def _unix_connect(path, timeout):
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(os.fspath(path))
    except OSError:
        sock.close()
        raise
    return sock


class _UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host, port, path):
        super().__init__(host, port, timeout=CONNECT_TIMEOUT)
        self.path = path

    def connect(self):
        self.sock = _unix_connect(self.path, self.timeout)


def _responses_handler(model, key_file, request_limit, idle_timeout, max_head_bytes, *,
                       reasoning_effort, budget=None, loopback=None):
    if budget is None:
        budget = _AttemptBudget(request_limit)

    def handle(client):
        try:
            body, lite = _responses_body(client, model, max_head_bytes, reasoning_effort)
        except (ValueError, OSError, http.client.HTTPException, RecursionError):
            _log_reject(client, "responses", "bad_request")
            _respond(client, BAD_REQUEST)
            return
        try:
            key = read_key(key_file, private=True)
            if not re.fullmatch(r"[A-Za-z0-9._~+/=-]+", key):
                raise UsageError("invalid bearer credential")
        except UsageError:
            _log_reject(client, "responses", "credential_unavailable")
            _respond(client, BAD_GATEWAY)
            return
        if not budget.admit():
            _respond(client, BUDGET_EXHAUSTED)
            return

        # 上流へ送るヘッダーを組み直す。接続先は固定し、転送先変更やリダイレクトを許さない。
        headers = {
            "Authorization": "Bearer " + key, "Connection": "close",
            "Content-Type": "application/json", "Accept": "text/event-stream",
        }
        if lite:
            headers[RESPONSES_LITE_HEADER] = "true"
        if loopback is None:
            upstream = http.client.HTTPSConnection("api.openai.com", 443, timeout=CONNECT_TIMEOUT)
        else:
            port, path = loopback
            upstream = _UnixHTTPConnection("127.0.0.1", port, path)
        metrics = _ResponsesMetrics()
        _write_log("responses metrics started\n")
        streaming = False
        sending = False
        try:
            upstream.connect()
            upstream.sock.settimeout(idle_timeout)
            sending = True
            upstream.request("POST", RESPONSES_PATH, body=body, headers=headers)
            response = upstream.getresponse()
            if response.status != 200 or response.headers.get_content_type() != "text/event-stream":
                status = response.status if 400 <= response.status <= 599 else 502
                _respond(client, (_BAD_PREFIX % ("%d Upstream error" % status)).encode("ascii"))
                _write_log("responses upstream status %d\n" % status)
                return
            models = response.headers.get_all("OpenAI-Model", ())
            if models:
                metrics.observe_model(models[0] if len(models) == 1 else None)
            streaming = True
            client.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nConnection: close\r\n\r\n")
            _relay_responses(response, client, metrics)
        except (OSError, http.client.HTTPException, ValueError):
            if not sending:
                metrics.record_no_generation("not_sent")
            if streaming:
                _log_reject(client, "responses", "stream_interrupted")
            else:
                _log_reject(client, "responses", "bad_gateway")
                _respond(client, BAD_GATEWAY)
        finally:
            metrics.close()
            upstream.close()

    return handle


def handle_tcp(client, upstream, idle_timeout,
               connect=socket.create_connection):
    """Connect upstream and relay raw bytes both ways; log the route."""
    try:
        upstream_sock = connect(upstream, CONNECT_TIMEOUT)
    except OSError:
        client.close()
        return
    try:
        upstream_sock.settimeout(idle_timeout)
    except OSError:
        pass
    try:
        listen_port = client.getsockname()[1]
    except OSError:
        listen_port = 0
    try:
        relay(client, upstream_sock, idle_timeout)
    except Exception:  # noqa: BLE001
        pass
    _safe_close(upstream_sock)
    _safe_close(client)
    _write_log("tcp %d -> %s:%d\n"
               % (listen_port, upstream[0], upstream[1]))


class _Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def _serve(bind, route, http_route, key, idle_timeout, max_head_bytes,
           max_connections, connect, auth_style, default_port, log_prefix, request_handler=None, budget=None):
    listen_port, host, port = route
    upstream = (host, port)
    semaphore = threading.BoundedSemaphore(max_connections)

    class _Handler(socketserver.BaseRequestHandler):
        def handle(self):
            client = self.request
            if not semaphore.acquire(blocking=False):
                _reject_client(client)
                return
            try:
                client.settimeout(30)
                if request_handler is not None:
                    request_handler(client)
                elif self.server.route_kind == "http":
                    handle_http(client, upstream, key, idle_timeout, max_head_bytes,
                                connect=connect, auth_style=auth_style,
                                default_port=default_port, log_prefix=log_prefix, budget=budget)
                else:
                    handle_tcp(client, upstream, idle_timeout)
            finally:
                semaphore.release()

    server = _Server((bind, listen_port), _Handler)
    server.route_kind = "http" if http_route else "tcp"
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def start(bind, http_routes, tcp_routes, key, idle_timeout, max_head_bytes,
          max_connections=DEFAULT_MAX_CONNECTIONS,
          https_routes=(), auth_style="both", ca_file=None, request_limit=None):
    """Build and start one threaded server per route, returning the servers.

    Each route is ``(listen_port, host, port)``; ``http_routes``,
    ``https_routes`` and ``tcp_routes`` choose the handler. HTTPS routes
    connect with a TLS socket built from ``ca_file`` and log with an ``https``
    prefix. A listen port of ``0`` lets the OS pick the port. Each server runs
    in a daemon thread and accepts at most ``max_connections`` simultaneous
    clients.
    """
    https_connect = tls_connector(ca_file) if https_routes else None
    servers = []
    budget = threading.Semaphore(request_limit) if request_limit is not None else None
    for route in list(http_routes):
        servers.append(_serve(bind, route, True, key, idle_timeout, max_head_bytes,
                              max_connections, socket.create_connection,
                              auth_style, None, "http", budget=budget))
    for route in list(https_routes):
        servers.append(_serve(bind, route, True, key, idle_timeout, max_head_bytes,
                              max_connections, https_connect,
                              auth_style, 443, "https", budget=budget))
    for route in list(tcp_routes):
        servers.append(_serve(bind, route, False, key, idle_timeout, max_head_bytes,
                              max_connections, socket.create_connection,
                              auth_style, None, "http", budget=budget))
    return servers


def _ready_line(servers):
    ports = sorted(server.server_address[1] for server in servers)
    return "ready " + " ".join(str(port) for port in ports)


def main(argv=None):
    """Parse argv, start the servers, print ``ready``, and serve until signalled."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--http", action="append", default=[],
                        metavar="LISTEN=HOST:PORT")
    parser.add_argument("--https", action="append", default=[],
                        metavar="LISTEN=HOST:PORT")
    parser.add_argument("--tcp", action="append", default=[],
                        metavar="LISTEN=HOST:PORT")
    parser.add_argument("--auth-style", choices=AUTH_STYLES, default="both")
    parser.add_argument("--ca-file", default=None)
    parser.add_argument("--openai-model")
    parser.add_argument("--reasoning-effort")
    parser.add_argument("--anthropic-model")
    parser.add_argument("--chat-model")
    parser.add_argument("--upstream-socket")
    parser.add_argument("--chat-path", default="/v1/chat/completions")
    parser.add_argument("--request-limit", type=int)
    parser.add_argument("--key-file", default=None)
    parser.add_argument("--idle-timeout", type=int, default=DEFAULT_IDLE_TIMEOUT)
    parser.add_argument("--max-head-bytes", type=int, default=DEFAULT_MAX_HEAD_BYTES)
    parser.add_argument("--max-connections", type=int, default=DEFAULT_MAX_CONNECTIONS)
    args = parser.parse_args(argv)
    try:
        http_routes = []
        https_routes = []
        tcp_routes = []
        ports = set()
        for spec in args.http:
            parsed = parse_route(spec)
            if parsed[0] in ports:
                raise UsageError("duplicate listen port: %d" % parsed[0])
            ports.add(parsed[0])
            http_routes.append(parsed)
        for spec in args.https:
            parsed = parse_route(spec)
            if parsed[0] in ports:
                raise UsageError("duplicate listen port: %d" % parsed[0])
            ports.add(parsed[0])
            https_routes.append(parsed)
        for spec in args.tcp:
            parsed = parse_route(spec)
            if parsed[0] in ports:
                raise UsageError("duplicate listen port: %d" % parsed[0])
            ports.add(parsed[0])
            tcp_routes.append(parsed)
        if not http_routes and not https_routes and not tcp_routes:
            raise UsageError("at least one --http, --https or --tcp route is required")
        if (http_routes or https_routes) and not args.key_file:
            raise UsageError("--key-file is required when an --http or --https route exists")
        if args.request_limit is not None and (args.request_limit < 1 or tcp_routes):
            raise UsageError("request limit must be positive and only applies to HTTP routes")
        if any(model is not None and not model.strip()
               for model in (args.openai_model, args.anthropic_model, args.chat_model)):
            raise UsageError("model must not be empty")
        if args.chat_model:
            if (args.openai_model or args.anthropic_model or args.request_limit is None
                    or tcp_routes or len(http_routes) + len(https_routes) != 1
                    or not re.fullmatch(r"(?:/[A-Za-z0-9_-]+)*/v1/chat/completions", args.chat_path)):
                raise UsageError("Chat requires one fixed route, path and request limit")
        if args.upstream_socket:
            if (len(http_routes) != 1 or http_routes[0][1] != "127.0.0.1"
                    or http_routes[0][2] == 8766 or https_routes or tcp_routes
                    or not (args.chat_model or args.openai_model)):
                raise UsageError("Unix upstream requires a single permitted loopback model route")
        if args.openai_model:
            cloud_route = len(https_routes) == 1 and https_routes[0][1:] == ("api.openai.com", 443)
            if (not (args.upstream_socket or cloud_route) or tcp_routes
                    or (http_routes and not args.upstream_socket)
                    or args.auth_style != "bearer" or args.request_limit is None
                    or args.anthropic_model or not args.reasoning_effort):
                raise UsageError("OpenAI requires fixed reasoning effort and one HTTPS Responses route with bearer auth")
        elif args.reasoning_effort is not None:
            raise UsageError("reasoning effort requires an OpenAI model")
        if args.anthropic_model and (tcp_routes or len(http_routes) + len(https_routes) != 1):
            raise UsageError("Messages requires one fixed HTTP or HTTPS route")
        key = read_key(args.key_file, private=bool(args.openai_model)) if args.key_file else None
    except UsageError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2
    budget = _AttemptBudget(args.request_limit) if args.openai_model or args.anthropic_model or args.chat_model else None
    try:
        if args.openai_model:
            route = http_routes[0] if args.upstream_socket else https_routes[0]
            local = (route[2], args.upstream_socket) if args.upstream_socket else None
            handler = _responses_handler(args.openai_model, args.key_file, args.request_limit,
                                         args.idle_timeout, args.max_head_bytes,
                                         reasoning_effort=args.reasoning_effort, budget=budget,
                                         loopback=local)
            servers = [_serve(args.bind, route, True, None, args.idle_timeout,
                              args.max_head_bytes, args.max_connections, None, "bearer",
                              443, "responses", request_handler=handler)]
        elif args.anthropic_model or args.chat_model:
            route, = http_routes + https_routes
            connect = tls_connector(args.ca_file) if https_routes else socket.create_connection
            if args.upstream_socket:
                def connect(_upstream, timeout):
                    return _unix_connect(args.upstream_socket, timeout)
            handler = _messages_handler(route[1:], key, args.idle_timeout, args.max_head_bytes,
                                        connect, args.auth_style, 443 if https_routes else None, budget,
                                        model=args.chat_model or args.anthropic_model,
                                        chat_path=args.chat_path.encode("ascii") if args.chat_model else None)
            servers = [_serve(args.bind, route, True, None, args.idle_timeout,
                              args.max_head_bytes, args.max_connections, None, args.auth_style,
                              None, "chat" if args.chat_model else "messages", request_handler=handler)]
        else:
            servers = start(args.bind, http_routes, tcp_routes, key,
                            args.idle_timeout, args.max_head_bytes,
                            args.max_connections, https_routes=https_routes,
                            auth_style=args.auth_style, ca_file=args.ca_file,
                            request_limit=args.request_limit)
    except OSError as exc:
        sys.stderr.write("bind failed: %s\n" % exc)
        return 2
    stop = threading.Event()

    def _handle(signum, frame):
        stop.set()

    signal.signal(signal.SIGTERM, _handle)
    signal.signal(signal.SIGINT, _handle)
    try:
        sys.stdout.write(_ready_line(servers) + "\n")
        sys.stdout.flush()
        while not stop.is_set():
            stop.wait(0.2)
    finally:
        total = budget.close() if budget is not None else None
        for server in servers:
            server.shutdown()
            server.server_close()
        if total is not None:
            _write_log("egress attempts %d\n" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
