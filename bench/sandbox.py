"""Isolated model launcher: run one agent inside a private Docker network.

``bench.run`` sets ``BENCH_*``; this builds the internal network, an egress
gateway to the model endpoint, and the agent, capturing the transcript
host-side so the usage file cannot be forged from inside the container.
"""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
import re
import signal
import socket
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

if __package__:
    from . import codex, opencode
    from .egress import CLAUDE_TOOLS, MODEL_ID_PATTERN, CONNECT_TIMEOUT, DEFAULT_IDLE_TIMEOUT, relay
else:
    import codex
    import opencode
    from egress import CLAUDE_TOOLS, MODEL_ID_PATTERN, CONNECT_TIMEOUT, DEFAULT_IDLE_TIMEOUT, relay


SCHEMA_VERSION = 4
RULES_VERSION = 1
EGRESS_PORT = 18888
DUMMY_KEY = "sk-bench-dummy"  # public-check: allow token
DUMMY_OAUTH_TOKEN = "sk-ant-oat01-bench-dummy"  # public-check: allow token
CLIENTS = ("claude-code", "codex", "opencode")
OPENAI_UPSTREAM = ("https", "api.openai.com", 443)
CLIENT_AUTHS = ("api-key", "oauth")
AGENT_TOOLS = ",".join(CLAUDE_TOOLS)
DENIED_TOOLS = ("WebFetch", "WebSearch")
PROXY_ENV = ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY", "NO_PROXY", "ALL_PROXY")
CLEAR_PROXY_ENV = tuple(
    arg for name in PROXY_ENV for alias in (name, name.lower()) for arg in ("-e", alias + "=")
)

RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
AUTH_STYLES = ("both", "x-api-key", "bearer")
ENDPOINT_RE = re.compile(r"^(?P<scheme>http|https)://"
                         r"(?P<host>[A-Za-z0-9.-]+)"
                         r"(?::(?P<port>[0-9]+))?"
                         r"(?:/)?$")
# 並列実行では撤去が遅れ、rm が失敗した直後に消えることがある。一覧に残る間だけ間隔を伸ばして
# 再確認する。合計 111 秒は、Issue #131 で観測した container の die イベントの遅れ(最大約 105 秒)を上回る値。
CLEANUP_RECHECK_DELAYS = (1, 2, 4, 8, 16, 16, 16, 16, 16, 16)
# 撤去中の docker コマンド 1 回の上限(秒)。並列実行では egress の停止に 9〜15 秒かかった
# (Issue #131)ため、観測した最大値の 2 倍にする。応答が早ければ待ち時間は増えない。
TEARDOWN_TIMEOUT = 30

USAGE_KEYS = ("output_tokens", "input_tokens", "cache_read_input_tokens",
              "num_turns", "result_subtype", "is_error")


class UsageError(Exception):
    """Bad invocation of the launcher itself, e.g. a bad run id or endpoint."""


def _parse_editable_paths(value):
    """Return ``value`` parsed as a non-empty JSON array of non-empty strings."""
    try:
        paths = json.loads(value)
    except (TypeError, ValueError):
        raise UsageError("BENCH_EDITABLE_PATHS must be a JSON array of strings")
    if not isinstance(paths, list) or not paths or any(
            not isinstance(part, str) or not part for part in paths):
        raise UsageError("BENCH_EDITABLE_PATHS must be a non-empty JSON array of strings")
    return paths


def _parse_decimal_int(value, name):
    """Return ``value`` as a positive decimal int or raise ``UsageError``."""
    if not isinstance(value, str) or re.fullmatch(r"[0-9]+", value) is None:
        raise UsageError(name + " must be a decimal int")
    number = int(value)
    if number < 1:
        raise UsageError(name + " must be a positive int")
    return number


def rules_text(editable_paths, wall_seconds, tool_calls) -> str:
    """Build the harness-rules block from the editable paths and the budget."""
    if (not isinstance(editable_paths, list) or not editable_paths or any(
            not isinstance(part, str) or not part for part in editable_paths)):
        raise UsageError("editable_paths must be a non-empty list of non-empty strings")
    for label, value in (("wall_seconds", wall_seconds), ("tool_calls", tool_calls)):
        if not isinstance(value, int) or isinstance(value, bool) or value < 1:
            raise UsageError(label + " must be a positive int")
    bullets = "\n".join("  - `%s`" % path for path in editable_paths)
    return (
        "## Benchmark rules (harness rules v1)\n\n"
        "- `/work` is the workspace. You may create, change, or delete files only under these paths in it:\n"
        + bullets + "\n"
        "- Creating, changing, or deleting anything else under `/work` makes the whole submission invalid, "
        "even if the fix is correct.\n"
        "- Running the build from `/work` is fine: the top-level `build/`, `install/` and `log/` directories "
        "are ignored.\n"
        "- Put reproductions, scratch programs and extra builds under `/tmp`. It is writable and is discarded "
        "after the run.\n"
        "- Time limit: %d minutes. Tool-call limit: %d. There is no network access.\n"
    ) % (wall_seconds // 60, tool_calls)


def write_prompt(task_file, rules, dest) -> None:
    """Atomically write ``task_file`` (trailing whitespace trimmed) plus rules."""
    task_text = Path(task_file).read_text(encoding="utf-8").rstrip()
    content = task_text + "\n\n" + rules
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, dest)


def names(run_id):
    """Return the network/egress/agent names derived from ``run_id``.

    A run id not matching the name pattern raises ``UsageError``. When the id
    is already a valid network name (lower-case and short enough) it is used as
    is; otherwise it is normalised and given a short hash suffix so two ids
    that differ only in case or punctuation never share a Docker name.
    """
    if not isinstance(run_id, str) or not RUN_ID_RE.fullmatch(run_id):
        raise UsageError("invalid run id: " + repr(run_id))
    if re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,47}", run_id):
        s = run_id
    else:
        s = re.sub(r"[^a-z0-9.-]", "-", run_id.lower())[:39]
        s = s + "-" + hashlib.sha256(run_id.encode("ascii")).hexdigest()[:8]
    base = {"network": "aab-net-", "egress": "aab-egress-", "agent": "aab-agent-"}
    return {key: prefix + s for key, prefix in base.items()}


def parse_endpoint(url):
    """Return ``(scheme, host, port)`` for ``http://`` or ``https://`` URLs.

    ``https`` ports default to 443; ``http`` ports are required. A path,
    user-info, out-of-range port or anything else raises ``UsageError``.
    """
    match = ENDPOINT_RE.fullmatch(url or "")
    if not match:
        raise UsageError("invalid endpoint")
    scheme = match.group("scheme")
    host = match.group("host")
    port_str = match.group("port")
    if port_str is None:
        if scheme == "http":
            raise UsageError("invalid endpoint")
        return (scheme, host, 443)
    try:
        port = int(port_str)
    except ValueError:
        raise UsageError("invalid port in endpoint") from None
    if not 1 <= port <= 65535:
        raise UsageError("invalid port in endpoint")
    return (scheme, host, port)


def local_endpoint(url):
    upstream = parse_endpoint(url)
    if upstream[:2] != ("http", "127.0.0.1") or upstream[2] == 8766:
        raise UsageError("local models require a permitted HTTP loopback origin")
    return upstream


@contextmanager
def loopback_relay(address):
    """Expose only the pinned host loopback route to the egress container."""
    local_endpoint("http://%s:%d" % address)

    class RelayHandler(socketserver.BaseRequestHandler):
        def handle(self):
            try:
                with socket.create_connection(address, timeout=CONNECT_TIMEOUT) as upstream:
                    upstream.settimeout(DEFAULT_IDLE_TIMEOUT)
                    self.request.settimeout(DEFAULT_IDLE_TIMEOUT)
                    relay(self.request, upstream, DEFAULT_IDLE_TIMEOUT)
            except OSError:
                pass

    class Relay(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

    with tempfile.TemporaryDirectory(prefix="aab-", dir="/tmp") as scratch:
        path = Path(scratch) / "relay.sock"
        with Relay(str(path), RelayHandler) as server:
            # 親は0700。socketだけをegressコンテナのUID 1000に公開する。
            path.chmod(0o666)
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1})
            thread.start()
            try:
                yield path
            finally:
                server.shutdown()
                thread.join()


def egress_argv(names, egress_image, egress_src, key_file, upstream,
                auth_style="both", *, model, client="claude-code", reasoning_effort=None,
                request_limit=None, rotate=False, redact_credential=False, api_path="/v1",
                relay_socket=None):
    """Return the ``docker run`` argv for the egress gateway container.

    ``upstream`` is ``(scheme, host, port)``; the route flag is ``--https`` for
    ``https`` and ``--http`` otherwise. ``--auth-style`` always follows the key
    file, which makes runs self-describing. HTTPS upstreams rely on the image's
    system CA store, so no ``--ca-file`` is passed. Use ``redact_credential``
    to build the representation for the run record.
    """
    if (not os.path.isabs(egress_src)) or (not os.path.isabs(key_file)):
        raise UsageError("egress source and key file must be absolute")
    if not isinstance(model, str) or not model.strip():
        raise UsageError("egress requires a model")
    scheme, host, port = upstream
    route_flag = "--https" if scheme == "https" else "--http"
    key_target = "/run/egress/key"
    mount_source, mount_target = key_file, key_target
    if rotate:
        key_target = "/run/egress/access-token"
        mount_source, mount_target = Path(key_file).parent, "/run/egress"
    if redact_credential:
        mount_source = "<credential>"
    key_mount = "type=bind,source=%s,target=%s,readonly" % (mount_source, mount_target)
    extra = []
    if request_limit is not None:
        extra.extend(("--request-limit", str(request_limit), "--max-connections", "4"))
    if client == "codex":
        if reasoning_effort not in codex.REASONING_EFFORTS:
            raise UsageError("invalid Codex reasoning effort")
        extra.extend(("--openai-model", model, "--reasoning-effort", reasoning_effort))
    elif client == "opencode":
        extra.extend(("--chat-model", model, "--chat-path", api_path + "/chat/completions"))
    else:
        extra.extend(("--anthropic-model", model))
    local_mount = []
    if relay_socket is not None:
        socket_target = "/run/egress/relay.sock"
        local_mount = ["--mount", f"type=bind,source={relay_socket},target={socket_target},readonly"]
        extra.extend(("--upstream-socket", socket_target))
    return [
        "docker", "run", "-d", *(["--pull=never", "--log-driver=local"] if relay_socket else []),
        "--name", names["egress"],
        "--network", names["network"],
        "--network-alias", "egress",
        "--user", "1000:1000", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges", "--read-only",
        "--pids-limit", "64", "--memory", "256m",
        "--mount", "type=bind,source=%s,target=/opt/egress.py,readonly" % egress_src,
        "--mount", key_mount, *local_mount,
        egress_image, "python3", "/opt/egress.py",
        "--bind", "egress",
        route_flag, "%d=%s:%d" % (EGRESS_PORT, host, port),
        "--key-file", key_target,
        "--auth-style", auth_style, *extra,
    ]


def agent_argv(names, agent_image, workspace, prompt_file, model, max_turns,
               memory="8g", cpus="4", client_auth="api-key", *,
               client="claude-code", reasoning_effort=None, request_limit=None,
               variant=None, api_path="/v1", local=False):
    """Return the ``docker run`` argv for the agent container."""
    if (not os.path.isabs(workspace)) or (not os.path.isabs(prompt_file)):
        raise UsageError("workspace and prompt file must be absolute")
    if client_auth not in CLIENT_AUTHS:
        raise UsageError("unknown client_auth: " + repr(client_auth))
    gateway = "http://egress:%d" % EGRESS_PORT
    if client == "claude-code":
        command = client_command(model, max_turns, request_limit=request_limit)
        client_env = ("CLAUDE_CODE_OAUTH_TOKEN=" + DUMMY_OAUTH_TOKEN
                      if client_auth == "oauth" else "ANTHROPIC_API_KEY=" + DUMMY_KEY)
        environment = ["-e", "ANTHROPIC_BASE_URL=" + gateway, "-e", client_env,
                       "-e", "HOME=/home/bench"]
        if request_limit is None:
            environment.extend(("-e", "CLAUDE_CODE_MAX_OUTPUT_TOKENS=16384"))
        environment.extend(("-e", "API_TIMEOUT_MS=900000"))
    elif client == "codex":
        binary = "codex-work" if local else "codex"
        command = codex.command(model, gateway + "/v1", reasoning_effort, binary=binary)
        codex_home = ".codex-work" if local else ".codex"
        environment = ["-e", "HOME=/home/bench", "-e", f"CODEX_HOME=/home/bench/{codex_home}",
                       "-e", "AAB_CODEX_TOKEN=" + DUMMY_KEY]
    elif client == "opencode":
        try:
            environment, command = opencode.client_args(model, variant, api_path, EGRESS_PORT)
        except ValueError as exc:
            raise UsageError(str(exc)) from exc
    else:
        raise UsageError("unknown client")
    return [
        "docker", "run", "--rm", *(["--pull=never", "--log-driver=local"] if local else []),
        *(["-i"] if client != "opencode" else []), "--name", names["agent"],
        "--network", names["network"],
        "--user", "1000:1000", "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--pids-limit", "1024", "--memory", memory, "--cpus", str(cpus),
        "--tmpfs", "/tmp:rw,exec,size=4g",
        "--tmpfs", "/home/bench:rw,size=1g,uid=1000,gid=1000,mode=0700",
        "--mount", "type=bind,source=%s,target=/work" % workspace,
        "--mount", "type=bind,source=%s,target=/run/task/PROMPT.md,readonly" % prompt_file,
        "-w", "/work",
        *CLEAR_PROXY_ENV, *environment,
        agent_image, *command,
    ]


def client_command(model, max_turns, *, request_limit=None):
    """Return the ``claude`` client argv (image command) for ``model``/``max_turns``."""
    if request_limit is None:
        if type(max_turns) is not int or max_turns < 1:
            raise UsageError("max_turns must be a positive int")
        turns_flag = '--max-turns "$1" '
    else:
        turns_flag = ""
    return [
        "bash", "-c",
        "exec claude -p \"$(cat /run/task/PROMPT.md)\" --model \"$0\" "
        "--output-format stream-json --verbose "
        + turns_flag + "--permission-mode acceptEdits "
        "--tools \"$2\" --allowedTools \"$2\" --disallowedTools \"$3\" \"$4\" "
        "--strict-mcp-config --no-session-persistence",
        model, str(max_turns) if turns_flag else "", AGENT_TOOLS, DENIED_TOOLS[0], DENIED_TOOLS[1],
    ]


def parse_transcript(lines, client="claude-code"):
    """Parse stream-json ``lines``; return summary statistics.

    Only top-level JSON object lines count; text inside a string is ignored.
    """
    if client == "opencode":
        return {"cache_read_input_tokens": None, **opencode.parse_transcript(lines)}
    usage = {key: None for key in USAGE_KEYS}
    usage["tool_calls"] = None if client == "codex" else 0
    usage["transcript_lines"] = 0
    for raw in lines:
        if not isinstance(raw, str):
            continue
        text = raw.strip()
        if not text or text[0] != "{":
            continue
        try:
            obj = json.loads(text)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        usage["transcript_lines"] += 1
        if client == "codex":
            codex.summarize_event(obj, usage)
        elif obj.get("type") == "assistant":
            usage["tool_calls"] += _count_tool_uses(obj)
        elif obj.get("type") == "result":
            _copy_result(obj, usage)
    return usage


def _count_tool_uses(obj):
    """Count ``content`` items of ``type == tool_use`` in an assistant message."""
    message = obj.get("message")
    if not isinstance(message, dict):
        return 0
    content = message.get("content")
    if not isinstance(content, list):
        return 0
    return sum(1 for item in content if isinstance(item, dict)
               and item.get("type") == "tool_use")


def _copy_result(obj, usage):
    """Copy usage/subtype/is_error/num_turns; a bool is never an int."""
    codex.copy_usage(obj, usage, "cache_read_input_tokens")
    num_turns = obj.get("num_turns")
    usage["num_turns"] = num_turns if isinstance(num_turns, int) and not isinstance(num_turns, bool) else None
    subtype = obj.get("subtype")
    usage["result_subtype"] = subtype if isinstance(subtype, str) else None
    is_error = obj.get("is_error")
    usage["is_error"] = is_error if isinstance(is_error, bool) else None


def network_create_argv(names):
    return [
        "docker", "network", "create", "--driver", "bridge", "--internal",
        "--opt", "com.docker.network.bridge.gateway_mode_ipv4=isolated",
        "--opt", "com.docker.network.bridge.gateway_mode_ipv6=isolated", names["network"],
    ]


def teardown_argvs(names):
    """Return the teardown commands, removing the credential holder first."""
    return [
        ["docker", "rm", "-f", names["egress"]],
        ["docker", "rm", "-f", names["agent"]],
        ["docker", "network", "rm", names["network"]],
    ]


def _docker(docker, argv, timeout):
    """Return the exit status, treating subprocess and decoding errors as failures."""
    try:
        return docker(argv, capture_output=True, text=True, timeout=timeout).returncode
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return 1


def cleanup(docker, names_obj, cancelled=lambda: False):
    """Remove run resources and verify absence when removal gives no confirmation.

    A resource that is still listed is listed again after each of
    ``CLEANUP_RECHECK_DELAYS``; one call shares that budget between all
    resources. A ``cancelled`` run stops waiting.
    """
    success = True
    delays = iter(CLEANUP_RECHECK_DELAYS)
    commands = teardown_argvs(names_obj)
    for command in commands:
        if _docker(docker, command, TEARDOWN_TIMEOUT) == 0:
            continue
        if _docker(docker, command, TEARDOWN_TIMEOUT) == 0:
            continue
        # 正常に片付け済みの場合も Docker は rm に非ゼロを返す。
        kind = "network" if command[1] == "network" else "container"
        name = command[-1]
        name_format = "{{.Names}}" if kind == "container" else "{{.Name}}"
        query = ["docker", kind, "ls", "--filter", "name=" + name, "--format", name_format]
        if kind == "container":
            query.append("--all")
        success &= _confirmed_absent(docker, query, name, delays, cancelled)
    return success


def _confirmed_absent(docker, query, name, delays, cancelled):
    """Return ``True`` only once a successful listing no longer shows ``name``."""
    while True:
        try:
            result = docker(query, capture_output=True, text=True, timeout=TEARDOWN_TIMEOUT)
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            return False
        if result.returncode != 0:
            return False
        if name not in result.stdout.splitlines():
            return True
        delay = next(delays, None)
        if delay is None:
            return False
        # シグナルを受けた run は runner に強制終了される前に終えるため、1 秒ずつ待つ。
        for _ in range(delay):
            if cancelled():
                return False
            time.sleep(1)


def _network_isolated(docker, name):
    """Verify that the engine created an internal bridge with no gateway address."""
    result = docker(["docker", "network", "inspect", name],
                    capture_output=True, text=True, timeout=10)
    if result.returncode != 0:
        return False
    network, = json.loads(result.stdout)
    # Docker 28.0 は未割当の IPv6 ゲートウェイを "<nil>" と表示することがある。
    return (network["Internal"] is True and network["Driver"] == "bridge"
            and all(config.get("Gateway") in (None, "", "<nil>")
                    for config in network["IPAM"]["Config"]))


def _egress_src():
    """Return the resolved absolute path of ``bench/egress.py``."""
    return Path(__file__).with_name("egress.py").resolve()


def _egress_ready(docker, name, cancelled):
    """Poll ``docker logs`` up to 15 times for the gateway's ``ready`` line."""
    for _ in range(15):
        if cancelled():
            return False
        try:
            completed = docker(["docker", "logs", name],
                               capture_output=True, text=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            completed = None
        logs = completed.stdout if completed is not None else None
        if logs is not None and "ready" in logs:
            return True
        time.sleep(1)
    return False


_CASE_PLACEHOLDER = "{case}"


def _resolve_agent_image(agent_image, env):
    """Return ``agent_image`` with ``{case}`` replaced by the lowercased case id.

    When the image contains the placeholder it is expanded from
    ``BENCH_CASE_ID`` so each case gets its own grading image; a missing or
    empty id raises ``UsageError`` before any docker call. Without the
    placeholder the image is returned unchanged.
    """
    if _CASE_PLACEHOLDER not in agent_image:
        return agent_image
    case_id = env.get("BENCH_CASE_ID")
    if not case_id:
        raise UsageError(
            "BENCH_CASE_ID is required when --agent-image contains "
            + repr(_CASE_PLACEHOLDER))
    return agent_image.replace(_CASE_PLACEHOLDER, case_id.lower())



def _opencode_preflight(args, workspace, prompt_path, auth_style):
    """Check local-tool client options before generating a prompt or starting Docker."""
    name = "codex-work" if getattr(args, "client", None) == "codex" else "OpenCode"
    if args.max_turns is not None or args.client_auth != "api-key" or args.max_requests is None:
        raise UsageError(name + " requires --max-requests and API-key auth")
    if auth_style not in AUTH_STYLES:
        raise UsageError("invalid --auth-style")
    for image in (args.agent_image.replace("{case}", "case"), args.egress_image):
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/@-]*", image):
            raise UsageError("invalid image reference")
    for path in (workspace, str(prompt_path), args.key_file, str(_egress_src())):
        if not os.path.isabs(path) or re.search(r'[,"\x00-\x1f\x7f]', path):
            raise UsageError("bind paths must be absolute and safe for --mount")
    key_path = Path(args.key_file).resolve()
    workspace_path = Path(workspace).resolve()
    if key_path == workspace_path or workspace_path in key_path.parents:
        raise UsageError(name + " credentials must be outside the candidate workspace")
    if (not re.fullmatch(r"[1-9][0-9]*[bBkKmMgG]?", args.memory)
            or not re.fullmatch(r"(?:[1-9][0-9]*(?:\.[0-9]+)?|0\.[0-9]*[1-9][0-9]*)", args.cpus)):
        raise UsageError("invalid --memory or --cpus")
    try:
        return parse_endpoint(args.endpoint)
    except (UsageError, ValueError):
        raise UsageError("--endpoint must be a fixed HTTP(S) origin") from None


def _codex_credential(args, workspace):
    """Validate the caller-provisioned credential path without opening it."""
    path = Path(args.key_file)
    if not path.is_absolute() or path.is_symlink():
        raise UsageError("Codex requires an absolute, dedicated key file")
    path = path.resolve()
    if "," in str(path):
        raise UsageError("Codex requires an absolute, dedicated key file")
    if any(part.startswith((".codex", ".claude")) for part in path.parts) or path.name == "auth.json":
        raise UsageError("client authentication caches are not supported")
    source = path.parent if args.client_auth == "oauth" else path
    workspace = Path(workspace).resolve()
    if source == workspace or source in workspace.parents or workspace in source.parents:
        raise UsageError("Codex credentials must be outside the candidate workspace")
    if args.client_auth == "oauth":
        try:
            if path.name != "access-token" or source.stat().st_mode & 0o777 != 0o700:
                raise UsageError("OAuth requires access-token in a private directory with mode 700")
            if set(source.iterdir()) != {path}:
                raise UsageError("OAuth directory must contain only access-token at startup")
        except OSError:
            raise UsageError("cannot inspect the private OAuth directory") from None
    return str(path)


def _inspect_image(docker, ref):
    try:
        result = docker(["docker", "image", "inspect", ref],
                        capture_output=True, text=True, timeout=30)
        meta, = json.loads(result.stdout) if result.returncode == 0 else []
        if re.fullmatch(r"sha256:[a-f0-9]{64}", meta["Id"]):
            return {"ref": ref, "id": meta["Id"], "repo_digests": meta.get("RepoDigests") or []}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        pass
    raise UsageError("cannot resolve local sandbox image ID")


def _client_version(docker, client, image, *, local=False):
    binary = {"codex": ("codex-work" if local else "codex"),
              "opencode": "opencode", "claude-code": "claude"}[client]
    try:
        extra_mounts = (("--tmpfs", "/home/bench:rw,size=64m,uid=1000,gid=1000,mode=0700")
                        if client == "opencode" or local else ())
        result = docker(["docker", "run", "--rm", "--pull=never", "--network", "none",
                         *(["--log-driver=local"] if local else []), "--read-only", "--user", "1000:1000", "--cap-drop", "ALL",
                         "--security-opt", "no-new-privileges", *extra_mounts,
                         *CLEAR_PROXY_ENV, "--entrypoint", binary,
                         image, "--version"], capture_output=True, text=True, timeout=30)
        version = re.fullmatch(r"(?:codex-cli |opencode v)?([0-9]+\.[0-9]+\.[0-9]+)(?: \(Claude Code\))?",
                               result.stdout.strip())
        if result.returncode == 0 and version:
            number = version[1]
            if ((client != "codex" or number == codex.VERSION)
                    and (client != "opencode" or number == opencode.VERSION)):
                return number
    except (OSError, subprocess.TimeoutExpired):
        pass
    raise UsageError("cannot verify sandbox client version")


def saved_launcher(directory):
    return directory / "sandbox/bench/sandbox.py"


def _snapshot_sources(directory, source_root=None):
    if source_root is None:
        source_root = Path(__file__).resolve().parent.parent
    sources = ("bench/sandbox.py", "bench/codex.py", "bench/opencode.py", "bench/egress.py",
               "cases/env/agent-claude/Dockerfile", "cases/env/agent-codex/Dockerfile")
    opencode_recipe = "cases/env/agent-opencode/Dockerfile"
    if (source_root / opencode_recipe).is_file():
        sources += (opencode_recipe,)
    checksums = {}
    for relative in sources:
        source = source_root / relative
        content = source.read_bytes()
        saved = Path("sandbox") / relative
        dest = directory / saved
        if source != dest:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(content)
        checksums[saved.as_posix()] = hashlib.sha256(content).hexdigest()
    return checksums


def _manifest_path(client, env):
    if env.get("BENCH_SANDBOX_FILE"):
        return Path(env["BENCH_SANDBOX_FILE"]).resolve()
    if client in ("codex", "opencode") and env.get("BENCH_USAGE_FILE"):
        return Path(env["BENCH_USAGE_FILE"]).resolve().with_name("sandbox.json")
    return None


def run_sandbox(args, env, docker=subprocess.run, popen=subprocess.Popen, out=sys.stdout):
    if not getattr(args, "local_loopback", False):
        return _run_sandbox(args, env, docker, popen, out)
    upstream = local_endpoint(args.endpoint)
    if args.client not in ("opencode", "codex") or args.client_auth != "api-key":
        raise UsageError("local mode requires OpenCode or codex-work with a local key")
    with loopback_relay(upstream[1:]) as relay_socket:
        return _run_sandbox(args, env, docker, popen, out, relay_socket)


def _run_sandbox(args, env, docker, popen, out, relay_socket=None):
    """Read ``BENCH_*``, build the network, run the egress gateway and agent,
    capture the transcript, write the usage file, tear everything down, restore
    the SIGTERM/SIGINT handlers, and return the exit code.
    """
    for name in ("BENCH_RUN_ID", "BENCH_WORKSPACE", "BENCH_TASK_FILE", "BENCH_USAGE_FILE"):
        if not env.get(name):
            raise UsageError("missing " + name)
    for name in ("BENCH_EDITABLE_PATHS", "BENCH_WALL_SECONDS", "BENCH_TOOL_CALLS"):
        if not env.get(name):
            raise UsageError("missing " + name)
    client = getattr(args, "client", "claude-code")
    client_auth = getattr(args, "client_auth", "api-key")
    effort = getattr(args, "reasoning_effort", None)
    if client == "codex" and effort is None:
        effort = codex.DEFAULT_REASONING_EFFORT
    sandbox_id = env.get("BENCH_SANDBOX_ID")
    manifest_file = _manifest_path(client, env)
    evidence = {"candidate_started": False, "client": client, "model": args.model,
                "response_model": None,
                "client_auth": client_auth, "reasoning_effort": effort}
    if relay_socket is not None:
        evidence["egress_transport"] = "host_loopback_unix_socket"
        evidence["client_entrypoint"] = "codex-work" if client == "codex" else "opencode"
    if sandbox_id:
        evidence["sandbox_id"] = sandbox_id
    if manifest_file:
        _write_json(manifest_file, evidence)
    agent_ref = _resolve_agent_image(args.agent_image, env)
    workspace = env["BENCH_WORKSPACE"]
    task_file = env["BENCH_TASK_FILE"]
    usage_file = env["BENCH_USAGE_FILE"]
    editable_paths = _parse_editable_paths(env["BENCH_EDITABLE_PATHS"])
    wall_seconds = _parse_decimal_int(env["BENCH_WALL_SECONDS"], "BENCH_WALL_SECONDS")
    tool_calls = _parse_decimal_int(env["BENCH_TOOL_CALLS"], "BENCH_TOOL_CALLS")
    names_obj = names(sandbox_id or env["BENCH_RUN_ID"])
    key_file = args.key_file
    if (not os.path.isfile(key_file)) or oct(os.stat(key_file).st_mode & 0o777) != "0o600":
        raise UsageError("key file must be a regular file with mode 600")
    upstream = parse_endpoint(args.endpoint)
    prompt_path = Path(usage_file).with_name("prompt.md")
    if client == "opencode" or relay_socket is not None:
        _opencode_preflight(args, workspace, prompt_path, args.auth_style)
    request_limit = getattr(args, "max_requests", None)
    if request_limit is not None:
        _parse_decimal_int(str(request_limit), "max_requests")
    egress_options = {"request_limit": request_limit, "model": args.model, "client": client,
                      "reasoning_effort": effort}
    if client == "opencode":
        egress_options["api_path"] = args.api_path or "/v1"
    if relay_socket is not None:
        egress_options["relay_socket"] = relay_socket
        if any(not re.fullmatch(r"sha256:[a-f0-9]{64}", image) for image in (agent_ref, args.egress_image)):
            raise UsageError("local mode requires pinned local image IDs")
    if client == "codex":
        if (relay_socket is None and upstream != OPENAI_UPSTREAM) or args.auth_style != "bearer":
            raise UsageError("Codex requires https://api.openai.com with bearer auth")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]*", args.model):
            raise UsageError("invalid Codex model ID")
        key_file = _codex_credential(args, workspace)
        if request_limit is None:
            raise UsageError("Codex requires --max-requests")
        egress_options["rotate"] = client_auth == "oauth"
    elif effort is not None:
        raise UsageError("--reasoning-effort requires --client codex")

    # 先に全引数を組み立て、入力不備を Docker の起動前に検出する。
    egress_source = _egress_src()
    egress_command = egress_argv(
        names_obj, args.egress_image, egress_source, key_file,
        upstream, args.auth_style, **egress_options)
    agent_command = agent_argv(
        names_obj, agent_ref, workspace, str(prompt_path), args.model,
        args.max_turns, args.memory, args.cpus, client_auth,
        client=client, reasoning_effort=effort, request_limit=request_limit,
        variant=getattr(args, "variant", None), api_path=getattr(args, "api_path", None) or "/v1",
        local=relay_socket is not None)
    prompt = rules_text(editable_paths, wall_seconds, tool_calls)
    if manifest_file:
        output_limit = env.get("BENCH_OUTPUT_TOKENS")
        if output_limit is not None:
            output_limit = _parse_decimal_int(output_limit, "BENCH_OUTPUT_TOKENS")
        agent_image = _inspect_image(docker, agent_ref)
        egress_image = _inspect_image(docker, args.egress_image)
        version = _client_version(docker, client, agent_image["id"], local=relay_socket is not None)
        files = _snapshot_sources(manifest_file.parent)
        egress_inputs = (names_obj, egress_image["id"],
                         saved_launcher(manifest_file.parent).with_name("egress.py"),
                         key_file, upstream, args.auth_style)
        egress_command = egress_argv(*egress_inputs, **egress_options)
        agent_command = agent_argv(
            names_obj, agent_image["id"], workspace, str(prompt_path), args.model,
            args.max_turns, args.memory, args.cpus, client_auth,
            client=client, reasoning_effort=effort, request_limit=request_limit,
            variant=getattr(args, "variant", None), api_path=getattr(args, "api_path", None) or "/v1",
            local=relay_socket is not None)
        evidence.update({
            "client_version": version,
            "agent_image": agent_image, "egress_image": egress_image,
            "agent_argv": agent_command,
            "egress_argv": egress_argv(*egress_inputs, redact_credential=True, **egress_options),
            "limits": {"wall_seconds": wall_seconds, "tool_calls": tool_calls,
                       "tool_call_unit": "model_emitted_call",
                       "output_tokens": output_limit,
                       "max_requests": request_limit, "max_turns": args.max_turns,
                       "memory": args.memory, "cpus": args.cpus},
            "files_sha256": files,
        })
    write_prompt(task_file, prompt, str(prompt_path))
    if manifest_file:
        files[prompt_path.name] = hashlib.sha256(prompt_path.read_bytes()).hexdigest()
        _write_json(manifest_file, evidence)

    proc = None
    cancelled = False

    def on_signal(signum, frame):
        nonlocal cancelled
        already_cancelled, cancelled = cancelled, True
        if proc is not None and not already_cancelled:
            _docker(docker, ["docker", "kill", names_obj["agent"]], 30)

    old_term = signal.signal(signal.SIGTERM, on_signal)
    old_int = signal.signal(signal.SIGINT, on_signal)
    try:
        transcript = []
        metrics, metrics_complete, observed = [], False, 0
        try:
            if cancelled or _docker(docker, network_create_argv(names_obj), 120):
                raise RuntimeError("network create failed")
            if cancelled or not _network_isolated(docker, names_obj["network"]):
                raise RuntimeError("network isolation could not be verified")
            if cancelled or _docker(docker, egress_command, 120):
                raise RuntimeError("egress start failed")
            if relay_socket is None and (cancelled or _docker(
                    docker, ["docker", "network", "connect", "bridge", names_obj["egress"]], 120)):
                raise RuntimeError("network connect failed")
            if not _egress_ready(docker, names_obj["egress"], lambda: cancelled) or cancelled:
                raise RuntimeError("egress did not become ready")
            proc = popen(agent_command, stdout=subprocess.PIPE, text=True)
            if cancelled:
                raise RuntimeError("candidate launch cancelled")
            for line in proc.stdout:
                if manifest_file and not evidence["candidate_started"]:
                    evidence["candidate_started"] = True
                    _write_json(manifest_file, evidence)
                out.write(line)
                out.flush()
                transcript.append(line)
            code = proc.wait()
            # Docker は起動や実行ファイルのエラーを 125、126、127 で返す。
            if manifest_file and not evidence["candidate_started"] and code not in (125, 126, 127):
                evidence["candidate_started"] = True
                _write_json(manifest_file, evidence)
        except Exception:
            code = 3
            transcript = []
        finally:
            try:
                if proc is not None:
                    # egress を止めてから読み、集計後に別の上流試行が始まるのを防ぐ。
                    name = names_obj["egress"]
                    # stop の失敗時は kill の成功で停止を確認する。どちらも失敗なら読まない。
                    if (_docker(docker, ["docker", "stop", "--time", "2", name], TEARDOWN_TIMEOUT) == 0
                            or _docker(docker, ["docker", "kill", name], TEARDOWN_TIMEOUT) == 0):
                        prefix = {"codex": "responses", "opencode": "chat", "claude-code": "messages"}[client]
                        metrics, metrics_complete, observed = _egress_metrics(docker, name, prefix)
            finally:
                cleanup_verified = cleanup(docker, names_obj, lambda: cancelled)
                if manifest_file:
                    evidence["sandbox_cleanup_verified"] = cleanup_verified
                    _write_json(manifest_file, evidence)
        response_model = _write_usage(usage_file, transcript, client, metrics,
                                      metrics_complete=metrics_complete, observed=observed)
        if manifest_file and response_model is not None:
            evidence["response_model"] = response_model
            _write_json(manifest_file, evidence)
        return code if cleanup_verified else 3
    finally:
        signal.signal(signal.SIGTERM, old_term)
        signal.signal(signal.SIGINT, old_int)


def _egress_metrics(docker, name, prefix):
    """Collect usage and check that every upstream attempt is accounted for."""
    try:
        result = docker(["docker", "logs", name], capture_output=True, text=True,
                        timeout=TEARDOWN_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        return [], False, 0
    metrics = []
    totals = []
    opened = observed = 0
    lines = ((result.stdout or "") + "\n" + (getattr(result, "stderr", None) or "")).splitlines()
    count_pattern = r"(missing|[0-9]{1,12})"
    model_pattern = opencode.MODEL_ID_PATTERN if prefix == "chat" else MODEL_ID_PATTERN
    generation = re.compile(prefix + r" metrics( partial)? ([0-9]{1,12}) "
                            + " ".join([count_pattern] * 3) + rf" (-|{model_pattern})")
    for line in lines:
        if line == prefix + " metrics started":
            opened += 1
        if line == prefix + " tool observed":
            observed += 1
        total = re.fullmatch(r"egress attempts ([0-9]{1,12})", line)
        if total:
            totals.append(int(total[1]))
        match = generation.fullmatch(line)
        if match:
            partial, calls, cached, output, input_tokens, model = match.groups()
            item = {"tool_calls": int(calls), "response_model": None if model == "-" else model}
            for key, value in (("cache_read_input_tokens", cached), ("output_tokens", output),
                               ("input_tokens", input_tokens)):
                item[key] = None if value == "missing" else int(value)
            if partial:
                item["incomplete"] = True
            metrics.append(item)
        no_generation = re.fullmatch(prefix + r" metrics (not_sent|token_count)", line)
        if no_generation and (no_generation[1] == "not_sent" or prefix == "messages"):
            metrics.append({"kind": no_generation[1], "tool_calls": 0,
                            "cache_read_input_tokens": None, "output_tokens": 0})
        partial = re.fullmatch(prefix + r" metrics unavailable ([0-9]{1,12})", line)
        if partial:
            metrics.append({"tool_calls": int(partial[1]), "cache_read_input_tokens": None, "output_tokens": None,
                            "incomplete": True})
    recorded = sum(item["tool_calls"] for item in metrics)
    complete = (result.returncode == 0 and totals == [opened] and opened > 0
                and opened == len(metrics) and recorded == observed
                and not any(item.get("incomplete") for item in metrics))
    # 開いたままの SSE でも、重複排除済みの観測件数はログに残る。
    return metrics, complete, max(observed, recorded)


def _write_usage(usage_file, transcript, client="claude-code", metrics=(), *,
                 metrics_complete=False, observed=0):
    """Write usage atomically and return the confirmed upstream model, if any."""
    doc = parse_transcript(transcript, client)
    doc["egress_responses"] = metrics
    # 採点には生成の完了が必要。トークン数照会と送信前の失敗は試行数だけに含める。
    generations = [item for item in metrics if "kind" not in item]
    metrics_complete = metrics_complete and bool(generations)
    inputs = [item.get("input_tokens") for item in generations]
    doc["input_tokens"] = None
    if metrics_complete and all(type(count) is int and count >= 0 for count in inputs):
        doc["input_tokens"] = sum(inputs)
    models = {item.get("response_model") for item in generations}
    response_model = next(iter(models)) if metrics_complete and len(models) == 1 else None
    outputs = [item.get("output_tokens") for item in generations]
    measured = [count for count in outputs if type(count) is int and count >= 0]
    doc["output_tokens"] = None
    if metrics_complete and measured and len(measured) == len(outputs):
        doc["output_tokens"] = sum(measured)
    elif measured:
        doc["output_tokens_observed"] = sum(measured)
    doc["tool_calls"] = None
    if metrics_complete:
        doc["tool_calls"] = sum(item["tool_calls"] for item in metrics)
    elif observed or generations:
        doc["tool_calls_observed"] = observed
    cached = [item.get("cache_read_input_tokens") for item in generations]
    transcript_cached = doc["cache_read_input_tokens"]
    doc["cache_read_input_tokens"] = None
    if metrics_complete and all(type(count) is int and count >= 0 for count in cached):
        total_cached = sum(cached)
        # OpenCode が transcript に値を出さない場合も、完全な egress 実測値を保持する。
        if (total_cached == transcript_cached
                or (client == "opencode" and transcript_cached is None)):
            doc["cache_read_input_tokens"] = total_cached
    doc["schema_version"] = SCHEMA_VERSION
    doc["source"] = "transcript+egress"
    doc["client"] = client
    _write_json(usage_file, doc)
    return response_model


def _write_json(path, doc):
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    tmp = str(path) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(doc, handle)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(tmp, path)


def main(argv=None):
    """CLI entry point: parse arguments, run the sandbox, return its exit code."""
    parser = argparse.ArgumentParser(
        prog="python3 -m bench.sandbox",
        description="Isolate a model run inside a private Docker network.")
    parser.add_argument("--client", choices=CLIENTS, default="claude-code")
    parser.add_argument("--variant")
    parser.add_argument("--api-path")
    parser.add_argument("--reasoning-effort", choices=codex.REASONING_EFFORTS)
    parser.add_argument("--agent-image", required=True,
                        help="Agent image, e.g. aab/agent-claude:{case}. The "
                             "{case} placeholder is replaced with BENCH_CASE_ID "
                             "(lowercased) before the run.")
    parser.add_argument("--egress-image", required=True)
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--local-loopback", action="store_true")
    parser.add_argument("--key-file", required=True)
    parser.add_argument("--model", required=True)
    budget = parser.add_mutually_exclusive_group(required=True)
    budget.add_argument("--max-requests", type=int, help="Shared upstream attempt limit, including retries.")
    budget.add_argument("--max-turns", type=int, help="Legacy Claude Code CLI turn limit.")
    parser.add_argument("--auth-style", choices=AUTH_STYLES, default="both")
    parser.add_argument("--client-auth", choices=CLIENT_AUTHS, default="api-key",
                        help="Credential mode. OAuth uses bearer auth and, with Codex, "
                             "reads a rotating access-token from a private egress-only mount.")
    parser.add_argument("--memory", default="8g")
    parser.add_argument("--cpus", default="4")
    try:
        argv = sys.argv[1:] if argv is None else argv
        args = parser.parse_args(argv)
        if args.client != "opencode" and (args.variant is not None or args.api_path is not None):
            parser.error("--variant and --api-path require OpenCode")
        if args.client == "opencode" and not any(
                arg == "--auth-style" or arg.startswith("--auth-style=") for arg in argv):
            args.auth_style = "bearer"
        manifest = _manifest_path(args.client, os.environ)
        if manifest is not None:
            launcher = saved_launcher(manifest.parent)
            if Path(__file__).resolve() != launcher:
                _snapshot_sources(manifest.parent)
                os.execv(sys.executable, [sys.executable, "-Esu", str(launcher), *argv])
        return run_sandbox(args, os.environ)
    except UsageError as exc:
        sys.stderr.write(str(exc) + "\n")
        return 2


if __name__ == "__main__":
    sys.exit(main())
