"""Pinned Codex CLI invocation and exec JSONL accounting."""
import json

VERSION = "0.174.0"
REASONING_EFFORTS = ("none", "minimal", "low", "medium", "high", "xhigh")
DEFAULT_REASONING_EFFORT = "medium"


def command(model, local_base_url, reasoning_effort, *, binary="codex"):
    """Read the mounted prompt from stdin instead of assembling shell arguments."""
    settings = {
        "model_provider": "bench",
        "model_providers.bench.name": "Benchmark Responses",
        "model_providers.bench.base_url": local_base_url,
        "model_providers.bench.env_key": "AAB_CODEX_TOKEN",
        "model_providers.bench.wire_api": "responses",
        "model_providers.bench.requires_openai_auth": False,
        "model_providers.bench.supports_websockets": False,
        "approval_policy": "never",
        "agents.enabled": False,
        "web_search": "disabled",
        "analytics.enabled": False,
        "check_for_update_on_startup": False,
    }
    if reasoning_effort is not None:
        settings["model_reasoning_effort"] = reasoning_effort
    argv = ["bash", "-c", 'mkdir -p -- "$CODEX_HOME" && exec "$0" "$@" < /run/task/PROMPT.md', binary,
            "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config",
            "--ignore-rules", "--sandbox", "danger-full-access",
            "--disable", "multi_agent", "--disable", "multi_agent_v2", "--disable", "plugins"]
    for key, value in settings.items():
        argv.extend(("-c", key + "=" + json.dumps(value)))
    return argv + ["--model", model, "-"]


def token_count(value):
    return value if type(value) is int and value >= 0 else None


def copy_usage(source, target, cache_key):
    util = source.get("usage")
    if not isinstance(util, dict):
        util = {}
    for key in ("input_tokens", "output_tokens"):
        target[key] = token_count(util.get(key))
    target["cache_read_input_tokens"] = token_count(util.get(cache_key))


def summarize_event(obj, usage):
    kind = obj.get("type")
    if kind not in ("turn.completed", "turn.failed"):
        return
    success = kind == "turn.completed"
    copy_usage(obj, usage, "cached_input_tokens")
    if usage["input_tokens"] == usage["output_tokens"] == usage["cache_read_input_tokens"] == 0:
        # CLI は使用量通知がなければ全項目を 0 で初期化する。
        copy_usage({}, usage, "cached_input_tokens")
    usage["num_turns"] = (usage["num_turns"] or 0) + int(success)
    usage["result_subtype"] = "success" if success else "error"
    usage["is_error"] = not success
