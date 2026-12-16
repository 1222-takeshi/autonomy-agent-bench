"""OpenCode CLI configuration and host-side NDJSON usage accounting."""
import json
import re


_MODEL = r"[A-Za-z0-9][A-Za-z0-9._:+-]*(?:/[A-Za-z0-9][A-Za-z0-9._:+-]*)*"
_API_PATH = r"(?:/[A-Za-z0-9_-]+)*/v1"
_TOOLS = ("bash", "read", "edit", "write", "glob", "grep", "todowrite")


def provider_config(model, base_url, egress_port):
    """Build the assumed OpenCode provider and permission schema (unverified)."""
    if not re.fullmatch(_MODEL, model):
        raise ValueError("--model must be an upstream model ID without a variant")
    if not re.fullmatch(rf"http://egress:{egress_port}{_API_PATH}", base_url):
        raise ValueError("OpenCode baseURL must point to the sandbox egress and end in /v1")
    return {
        "providers": {
            "bench": {
                "package": "@opencode/ai/providers/openai-compatible",
                "settings": {"baseURL": base_url, "apiKey": "bench-dummy"},
                "models": {model: {"name": model}},
            },
        },
        "enabled_providers": ["bench"],
        "autoupdate": False,
        "share": "disabled",
        "mcp": {},
        "permission": {"*": "deny", **dict.fromkeys(_TOOLS, "allow")},
    }


def client_args(model, variant, api_path, egress_port):
    """Return the image command and Docker env flags for assumed OpenCode settings (unverified)."""
    config = provider_config(model, f"http://egress:{egress_port}{api_path}", egress_port)
    if variant is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", variant):
        raise ValueError("invalid --variant")
    selector = f"bench/{model}"
    if variant is not None:
        selector += f"#{variant}"
    env = [
        "HOME=/home/bench",
        "OPENCODE_CONFIG_CONTENT=" + json.dumps(config),
        "OPENCODE_DISABLE_PROJECT_CONFIG=1",
        "OPENCODE_DISABLE_DEFAULT_PLUGINS=1",
        "OPENCODE_DISABLE_MODELS_FETCH=1",
        "OPENCODE_DISABLE_CLAUDE_CODE=1",
        "OPENCODE_DISABLE_EXTERNAL_SKILLS=1",
        "OPENCODE_DISABLE_LSP_DOWNLOAD=1",
    ]
    flags = [arg for item in env for arg in ("-e", item)]
    command = [
        "bash", "-c",
        'exec opencode --standalone run --model "$0" --format json --auto --archived '
        '-- "$(cat /run/task/PROMPT.md)" </dev/null',
        selector,
    ]
    return flags, command


def _object(value):
    return value if isinstance(value, dict) else {}


def _identifier(value):
    return value if isinstance(value, str) and value else None


def _add_tokens(total, value):
    if total is not None and type(value) is int and value >= 0:
        return total + value
    return None


def parse_transcript(lines):
    """Sum reported step tokens and count tool calls once per session/call ID."""
    totals = {"output_tokens": 0, "input_tokens": 0}
    seen_tools = set()
    tools = steps = objects = 0
    is_error = None
    for raw in lines:
        if not isinstance(raw, str):
            continue
        try:
            event = json.loads(raw)
        except (ValueError, RecursionError):
            continue
        if not isinstance(event, dict):
            continue
        objects += 1
        part = _object(event.get("part"))
        event_type = event.get("type")
        if event_type == "step_finish":
            steps += 1
            tokens = _object(part.get("tokens"))
            for key, field in (("output_tokens", "output"), ("input_tokens", "input")):
                totals[key] = _add_tokens(totals[key], tokens.get(field))
        elif event_type == "tool_use":
            session = _identifier(event.get("sessionID")) or _identifier(part.get("sessionID"))
            call = _identifier(part.get("callID"))
            part_id = _identifier(part.get("id"))
            identities = {(session, field, value) for field, value in
                          (("callID", call), ("id", part_id)) if value is not None}
            if not (identities & seen_tools):
                tools += 1
            seen_tools.update(identities)
        elif event_type == "error":
            is_error = True
    return {
        **(totals if steps else dict.fromkeys(totals)),
        "tool_calls": tools,
        "num_turns": steps or None,
        "result_subtype": None,
        "is_error": is_error,
        "transcript_lines": objects,
    }
