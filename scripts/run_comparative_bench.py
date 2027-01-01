#!/usr/bin/env python3
"""Run a local two-client benchmark matrix and preserve the scored evidence."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench import catalog as catalog_module
from bench import codex, opencode, report, run, sandbox, verify, workspace

if (ROOT / "scripts/compare_baselines.py").is_file():
    # 版比較 (main) と同じく、1 試行内で割れた応答モデルも読む。import の失敗は隠さない。
    from scripts.compare_baselines import response_models
else:
    # 版比較がない版では bench.report と同じく、割れた試行の応答モデルは未記録になる。
    def response_models(_record):
        return []

DEEPSEEK_ENDPOINT = "http://127.0.0.1:8888/v1"
BACKENDS = {"deepseek-local": "opencode", "codex-work": "codex"}
MAX_REQUESTS = 200
VERIFY_TIMEOUT = 1800
USAGE_FIELDS = ("num_turns", "tool_calls", "input_tokens", "output_tokens", "cache_read_input_tokens")
# bench.report が行を分ける項目。版にない項目は全行で None になり、違いとして現れない。
CONDITION_FIELDS = ("client", "client_version", "response_model", "image", "bundle_sha256",
                    "grader_tests_sha256", "package", "limits", "scoring_version")


def loopback_origin(endpoint):
    if isinstance(endpoint, str) and endpoint.endswith("/v1"):
        origin = endpoint[:-3]
        try:
            _, host, port = sandbox.local_endpoint(origin)
            if origin == f"http://{host}:{port}":
                return origin
        except sandbox.UsageError:
            pass
    raise ValueError("モデル接続先は許可された http://127.0.0.1:<port>/v1 を指定してください")


def write_json(path, content):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(content, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")


def read_object(path):
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict):
        raise ValueError("JSONのルートにオブジェクトを指定してください")
    return data


def model_settings(config, base):
    settings = {}
    for backend, client in BACKENDS.items():
        values = config.get(backend, {})
        if not isinstance(values, dict):
            raise ValueError(f"{backend} の設定にはオブジェクトを指定してください")
        model = values.get("model", "DeepSeek-V4.1-Flash-1214" if client == "opencode" else None)
        pattern = opencode.MODEL_ID_PATTERN if client == "opencode" else sandbox.MODEL_ID_PATTERN
        if model is not None and (not isinstance(model, str) or not re.fullmatch(pattern, model)):
            raise ValueError(f"{backend} のモデルIDが無効です")
        endpoint = DEEPSEEK_ENDPOINT if client == "opencode" else values.get("endpoint")
        origin = loopback_origin(endpoint) if endpoint is not None else None
        effort = values.get("reasoning_effort", codex.DEFAULT_REASONING_EFFORT) if client == "codex" else None
        if client == "codex" and effort not in codex.REASONING_EFFORTS:
            raise ValueError("codex-work の推論強度が無効です")
        key_file = values.get("key_file")
        settings[backend] = {
            "client": client, "model": model, "origin": origin, "reasoning_effort": effort,
            "key_file": (base / key_file).resolve() if key_file else None,
        }
    return settings


def case_inputs(config, base, cases):
    inputs = {}
    for case_id in cases:
        try:
            values = config["cases"][case_id]
            image = values["agent_image"]
            if not re.fullmatch(r"sha256:[a-f0-9]{64}", image):
                raise ValueError("候補イメージには固定の sha256 ID が必要です")
            package = values["package"]
            if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]*", package):
                raise ValueError("ROSパッケージ名が無効です")
            inputs[case_id] = {
                "bundle": (base / values["bundle"]).resolve(),
                "grader_tests": (base / values["grader_tests"]).resolve(),
                "agent_image": image, "package": package,
            }
        except (KeyError, TypeError):
            raise ValueError(f"{case_id} の bundle、grader_tests、package、agent_image を指定してください") from None
    return inputs


def preflight(inputs, cases, settings, out, docker):
    for backend, values in settings.items():
        key = values["key_file"]
        if key is not None and (not key.is_file() or key.stat().st_mode & 0o777 != 0o600):
            raise ValueError(f"{backend} の key_file は mode 0600 のファイルにしてください")
    images = set()
    for case_id, values in inputs.items():
        bundle = values["bundle"]
        grader = values["grader_tests"]
        if workspace.sha256_file(bundle) != cases[case_id]["artifacts"]["bundle_sha256"]:
            raise ValueError(f"{case_id} の bundle のSHA-256がcatalogと一致しません")
        if not grader.is_dir() or grader == out or grader in out.parents:
            raise ValueError(f"{case_id} の採点ディレクトリと出力先を確認してください")
        values["grader_tests_sha256"] = verify.sha256_tree(grader)
        images.update((values["agent_image"], run.image_ref(cases[case_id]["runtime"]["image"])))
    for image in sorted(images):
        if sandbox._inspect_image(docker, image)["id"] != image:
            raise ValueError("ローカルのイメージIDが指定と一致しません")
    for image in sorted({values["agent_image"] for values in inputs.values()}):
        for client in BACKENDS.values():
            sandbox._client_version(docker, client, image, local=True)


def read_result(manifest, trial, expected):
    try:
        digest = workspace.sha256_file(manifest)
        if manifest.with_name("run.json.sha256").read_text().split() != [digest, "run.json"]:
            raise ValueError("manifest digest mismatch")
        record = read_object(manifest)
        agent = record["agent"]
        if (record.get("schema_version") != run.SCHEMA_VERSION
                or record.get("case_id") != trial["case_id"] or record.get("run_id") != trial["run_id"]
                or any(record.get(key) != expected[key] for key in
                       ("catalog_sha256", "grader_tests_sha256", "bundle_sha256", "image", "package"))
                or agent["name"] != trial["backend"] or record.get("status") not in run.STATUSES):
            raise ValueError("manifest identity mismatch")
        sandbox_record = agent.get("sandbox")
        verification = record.get("verify")
        usage = record.get("usage")
        if any(data is not None and not isinstance(data, dict) for data in (sandbox_record, verification, usage)):
            raise ValueError("manifest fields must be objects")
        counts = (verification or {}).get("counts")
        if counts is not None and (not isinstance(counts, dict)
                                   or any(type(counts.get(key)) is not int or counts[key] < 0
                                          for key in ("pass", "total"))):
            raise ValueError("invalid test counts")
        # 数えてよい記録かは bench.report に合わせる。note が空でなければ未完了。
        held = next((entry["note"] for entry in report.load_runs(manifest.parents[2])
                     if (entry["case_id"], entry["run_id"]) == (trial["case_id"], trial["run_id"])),
                    "run not found by bench.report")
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        trial["state"] = "incomplete"
        trial["reason"] = "manifest_missing_or_invalid"
        return
    if held:
        trial["state"] = "incomplete"
        trial["reason"] = held
        return
    sandbox_record = sandbox_record or {}
    trial.update({
        "state": record["status"], "reason": record.get("status_reason"),
        "scored": record["status"] in report.SCORED_STATUSES,
        "grader_invoked": record.get("graded", False), "test_counts": counts,
        "client_version": sandbox_record.get("client_version"), "response_model": sandbox_record.get("response_model"),
        "duration_seconds": record.get("duration_seconds"), "start_utc": record.get("start_utc"),
        "usage": {field: (usage or {}).get(field) for field in USAGE_FIELDS},
        "manifest_sha256": digest,
    })


def run_trial(out, trial, settings, values, case, catalog, catalog_sha256, dummy_key, env):
    case_id, backend, run_id = (trial[key] for key in ("case_id", "backend", "run_id"))
    grader_image = run.image_ref(case["runtime"]["image"])
    argv = [sys.executable, "-m", "bench.sandbox", "--local-loopback", "--client", settings["client"],
            "--endpoint", settings["origin"], "--model", settings["model"], "--auth-style", "bearer",
            "--key-file", str(settings["key_file"] or dummy_key),
            "--agent-image", values["agent_image"], "--egress-image", grader_image,
            "--max-requests", str(MAX_REQUESTS), "--memory", "8g", "--cpus", "4"]
    if settings["reasoning_effort"] is not None:
        argv.extend(("--reasoning-effort", settings["reasoning_effort"]))
    agent_file = out / "launch" / f"{run_id}.json"
    write_json(agent_file, {"name": backend, "argv": argv, "info": {"model": settings["model"]}})
    command = [sys.executable, "-Es", "-m", "bench.run", "--catalog", str(catalog),
               "--case", case_id, "--run-id", run_id, "--runs-dir", str(out / "raw"),
               "--agent", str(agent_file), "--bundle", str(values["bundle"]),
               "--grader-tests", str(values["grader_tests"]), "--package", values["package"],
               "--verify-timeout", str(VERIFY_TIMEOUT)]
    cancelled = False
    with (out / "launch" / f"{run_id}.log").open("xb") as log:
        with subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                              start_new_session=True) as process:
            try:
                trial["runner_exit_code"] = process.wait()
            except KeyboardInterrupt:
                cancelled = True
                try:
                    os.killpg(process.pid, signal.SIGINT)
                except ProcessLookupError:
                    pass
                trial["runner_exit_code"] = process.wait()
    read_result(out / trial["manifest"], trial, {
        "catalog_sha256": catalog_sha256, "bundle_sha256": case["artifacts"]["bundle_sha256"],
        "grader_tests_sha256": values["grader_tests_sha256"], "image": grader_image,
        "package": values["package"],
    })
    return cancelled


def summarize(trials, runs):
    """Count outcomes per case and backend; ``runs`` is ``report.load_runs`` of the batch."""
    by_run = {(entry["case_id"], entry["run_id"]): entry for entry in runs}
    groups = {}
    for trial in trials:
        groups.setdefault((trial["case_id"], trial["backend"]), []).append(trial)
    rows = []
    for (case_id, backend), group in groups.items():
        counts = Counter(trial["state"] for trial in group)
        row = {"case_id": case_id, "backend": backend, "scheduled": len(group),
               "passed": counts["pass"], "scored": sum(counts[state] for state in report.SCORED_STATUSES),
               "outcomes": dict(counts)}
        found = [(trial, by_run[key]) for trial in group if (key := (case_id, trial["run_id"])) in by_run]
        scored = [entry for trial, entry in found if trial["state"] in report.SCORED_STATUSES]
        # bench.report で 1 行にならない試行は、合格数を合算しない。
        split = report.summarize(scored)
        mixed = [field for field in CONDITION_FIELDS
                 if len({json.dumps(part.get(field), sort_keys=True) for part in split}) > 1]
        models = {model for entry in scored for model in response_models(entry["record"])}
        if len(models) > 1 and "response_model" not in mixed:
            mixed.append("response_model")
        if len(split) > 1 or mixed:
            row.update(passed=None, mixed_conditions=mixed)
        # review_flags の数え方も bench.report に合わせる(未完了の記録の印も数える)。
        parts = report.summarize([entry for _, entry in found])
        checked = sum(part.get("review_checked", 0) for part in parts)
        if checked:
            row.update(review_flagged=sum(part.get("review_flagged") or 0 for part in parts),
                       review_checked=checked)
        rows.append(row)
    return rows


def markdown(data):
    review = any("review_checked" in row for row in data["summary"])
    lines = [
        "# ベンチマーク比較", "",
        f"モード `{data['mode']}` · カタログ SHA-256 `{data['catalog_sha256']}`", "",
        "| ケース | 構成 | 合格 / 判定済み | 判定済み / 予定 |" + (" 要確認 / 検査済み |" if review else ""),
        "|---|---|---:|---:|" + ("---:|" if review else ""),
    ]
    for row in data["summary"]:
        passed = f"{row['passed']} / {row['scored']}" if row["scored"] else "—"
        if "mixed_conditions" in row:
            passed = "条件混在: " + ", ".join(row["mixed_conditions"])
        line = f"| {row['case_id']} | {row['backend']} | {passed} | {row['scored']} / {row['scheduled']} |"
        if review:
            checked = row.get("review_checked")
            line += f" {row['review_flagged']} / {checked} |" if checked else " — |"
        lines.append(line)
    lines.extend([
        "", "## 試行別の記録", "",
        "| ケース | 構成 | クライアント | 要求モデル | 実応答モデル | 試行 | 結果 | 判定済み | テスト合格/総数 | 秒 | ターン | ツール | 入力 tokens | 出力 tokens | キャッシュ読取 tokens | 記録 |",
        "|---|---|---|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ])
    for trial in data["trials"]:
        usage = trial.get("usage", {})
        counts = trial.get("test_counts")
        client = " ".join(filter(None, (trial["client"], trial.get("client_version"))))
        cells = [trial["case_id"], trial["backend"], client, trial["requested_model"],
                 trial.get("response_model"), trial["attempt"], trial["state"],
                 {True: "済", False: "未"}.get(trial.get("scored")),
                 f"{counts['pass']}/{counts['total']}" if counts else None,
                 trial.get("duration_seconds"), *(usage.get(field) for field in USAGE_FIELDS),
                 f"[run.json]({trial['manifest']})" if "manifest_sha256" in trial else None]
        lines.append("| " + " | ".join("-" if cell is None else str(cell) for cell in cells) + " |")
    lines.extend(("", "比較の単位はクライアントとモデルの組み合わせです。", ""))
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", required=True, help="Ready case ID. Repeat to select cases.")
    parser.add_argument("--catalog", type=Path, default=ROOT / "cases/catalog.json")
    parser.add_argument("--config", type=Path, help="Local JSON with bundle, grader, images, and endpoints.")
    parser.add_argument("--trials", type=int, default=1, help="Trials per case and backend.")
    parser.add_argument("--out", type=Path, required=True, help="New private report directory.")
    parser.add_argument("--dry-run", action="store_true", help="Write a plan without starting Docker or models.")
    args = parser.parse_args(argv)
    if args.trials < 1 or len(args.case) != len(set(args.case)):
        parser.error("--trials must be positive and each case may be selected once")
    try:
        catalog_bytes = args.catalog.read_bytes()
        catalog_data = json.loads(catalog_bytes)
        errors = catalog_module.validate(catalog_data)
        if errors:
            raise ValueError("catalog: " + ", ".join(errors))
        ready = {case["id"]: case for case in catalog_data["cases"] if case["status"] == "ready"}
        if any(case_id not in ready for case_id in args.case):
            raise ValueError("すべての --case に catalog の ready ケースを指定してください")
        cases = {case_id: ready[case_id] for case_id in args.case}
        catalog_sha256 = hashlib.sha256(catalog_bytes).hexdigest()
        config = read_object(args.config) if args.config else {}
        base = args.config.resolve().parent if args.config else Path.cwd()
        settings = model_settings(config, base)
        out = args.out.absolute()
        if not args.dry_run and not all(values["origin"] and values["model"] for values in settings.values()):
            raise ValueError("codex-work のローカル Responses URL とモデルIDが必要です")
        inputs = case_inputs(config, base, cases) if args.config or not args.dry_run else {}
        batch_suffix = "" if args.dry_run else "-" + uuid.uuid4().hex[:12]
        trials = []
        for case_id in cases:
            for attempt in range(1, args.trials + 1):
                for backend, values in settings.items():
                    run_id = f"{case_id.lower()}-{backend}-{attempt}{batch_suffix}"
                    trials.append({
                        "case_id": case_id, "backend": backend, "attempt": attempt, "run_id": run_id,
                        "client": values["client"], "requested_model": values["model"], "state": "planned",
                        "manifest": f"raw/{case_id}/{run_id}/run.json",
                    })
        cancelled = False
        with tempfile.TemporaryDirectory(prefix="aab-home-") as home:
            env = {"HOME": home, "PATH": os.environ.get("PATH", os.defpath), "LC_ALL": "C.UTF-8"}
            if not args.dry_run:
                preflight(inputs, cases, settings, out.resolve(),
                          lambda command, **kwargs: subprocess.run(command, cwd=ROOT, env=env, **kwargs))
            out.mkdir(mode=0o700)
            snapshots = {
                case_id: {"bundle_sha256": case["artifacts"]["bundle_sha256"],
                          "grader_image": run.image_ref(case["runtime"]["image"]),
                          "limits": case["limits"],
                          **{key: value for key, value in inputs.get(case_id, {}).items() if not isinstance(value, Path)}}
                for case_id, case in cases.items()
            }
            data = {
                "schema_version": 1, "mode": "dry-run" if args.dry_run else "live",
                "start_utc": datetime.now(timezone.utc).isoformat(),
                "catalog_sha256": catalog_sha256, "runner_sha256": workspace.sha256_file(__file__),
                "candidate_limits": {"max_requests": MAX_REQUESTS, "cpus": 4, "memory": "8g",
                                     "tool_call_unit": "model_emitted_call"},
                "verify_timeout_seconds": VERIFY_TIMEOUT,
                "backends": {name: {key: value for key, value in model.items() if key != "key_file"}
                             for name, model in settings.items()},
                "cases": snapshots, "trials": trials,
            }
            if not args.dry_run:
                (out / "launch").mkdir()
                dummy_key = Path(home) / "local-model-key"
                dummy_key.touch(mode=0o600)
                dummy_key.write_text(sandbox.DUMMY_KEY, encoding="ascii")
                catalog_snapshot = out / "catalog.json"
                catalog_snapshot.write_bytes(catalog_bytes)
                for trial in trials:
                    case_id = trial["case_id"]
                    cancelled = run_trial(out, trial, settings[trial["backend"]], inputs[case_id], cases[case_id],
                                          catalog_snapshot, catalog_sha256, dummy_key, env)
                    if cancelled:
                        break
            data["summary"] = summarize(trials, report.load_runs(out / "raw"))
            write_json(out / "comparison.json", data)
            with (out / "comparison.md").open("x", encoding="utf-8") as handle:
                handle.write(markdown(data))
    except (OSError, TypeError, ValueError, subprocess.TimeoutExpired,
            run.UsageError, sandbox.UsageError, verify.InfraError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if cancelled:
        return 130
    return 0 if args.dry_run or all(trial["state"] in report.SCORED_STATUSES for trial in trials) else 1


if __name__ == "__main__":
    sys.exit(main())
