"""Aggregate run manifests into a per-case comparison table.

``bench.run`` writes one ``run.json`` manifest per case/run under
``<runs-dir>/<case id>/<run id>/run.json``. This module reads those manifests
without running a model or Docker and summarises them into a Markdown (or JSON)
table with one row per case, agent, client version, upstream response model and
run conditions (case inputs, limits and grading version), so that results obtained
under different conditions never share a pass rate.
A record that is inconsistent with its checksum, its directory or its own pass
claim is held as incomplete, and the reason is written to stderr when its fields
alone would have counted it.
The output never carries the agent argv, environment values or host paths,
which may hold local or secret data.
"""
import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

STATUSES = ("pass", "task_fail", "invalid_submission", "infra_error")
SCORED_STATUSES = ("pass", "task_fail", "invalid_submission")
# Conditions recorded in run.json; the grading version lives in verify.json.
RUN_CONDITIONS = ("image", "bundle_sha256", "grader_tests_sha256", "package", "limits")
LIMITS = ("wall_seconds", "output_tokens", "tool_calls")
SCHEMA_VERSION = 1
NOTES = "infra_error / incomplete runs are listed but not scored (docs/protocol.md)."

HEADER = (
    "| case | agent | client | model | runs | pass | task_fail | invalid | infra | incomplete "
    "| pass rate | median min | median out tokens | median in tokens | median cache read tokens | median tools "
    "| response model |\n"
    "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|\n"
)
# float(n) and n / d round to nearest and raise OverflowError once the result
# reaches this halfway point above the largest float; json.loads accepts ints
# of any size.
_FLOAT_OVERFLOW = 2 ** 1024 - 2 ** 970


def _fits_float(number, divisor=1):
    """True when ``float(number)`` or ``number / divisor`` cannot overflow."""
    return number < _FLOAT_OVERFLOW * divisor


def median(values):
    """Median of ``values``: None for an empty list, else the mean of the two
    middle values for an even count, otherwise the single middle value."""
    ordered = sorted(values)
    if not ordered:
        return None
    mid = len(ordered) // 2
    if len(ordered) % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2


def _checksum_matches(manifest, data):
    """True when ``run.json.sha256`` records the SHA-256 of ``data``, or is absent.

    Runners older than the checksum file did not write it.
    """
    checksum = manifest.with_name(manifest.name + ".sha256")
    if not checksum.is_symlink() and not checksum.exists():
        return True
    if checksum.is_symlink() or not checksum.is_file():
        return False
    try:
        recorded = checksum.read_bytes()
    except OSError:
        return False
    return recorded.split() == [hashlib.sha256(data).hexdigest().encode(), manifest.name.encode()]


def _read_record(run_dir):
    """Parsed ``run.json`` when it is valid JSON with schema_version 1, else
    ``(None, note)`` describing why the run counts as incomplete. A record that
    differs from its checksum is returned together with a note."""
    manifest = run_dir / "run.json"
    if manifest.is_symlink() or not manifest.is_file():
        return None, "run.json is missing"
    try:
        raw = manifest.read_bytes()
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, OSError, RecursionError):
        return None, "run.json could not be parsed"
    if not isinstance(data, dict) or data.get("schema_version") != SCHEMA_VERSION:
        return None, "unsupported schema_version"
    if not _checksum_matches(manifest, raw):
        return data, "run.json.sha256 does not match run.json"
    return data, None


def read_verify_record(run_dir, verify):
    """The ``verify.json`` whose SHA-256 ``run.json`` records in ``verify``.

    Raises ValueError when it is missing, a symlink, unparseable or different.
    """
    path = run_dir / "verify.json"
    try:
        if path.is_symlink() or not path.is_file():
            raise ValueError
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != verify["record_sha256"]:
            raise ValueError
        data = json.loads(content.decode("utf-8"))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise ValueError("verify.json is missing or does not match run.json") from None
    if not isinstance(data, dict):
        raise ValueError("verify.json is not an object")
    return data


def _scoring_version(run_dir, record):
    """None for a run without a grading record, "unknown" when it cannot be read."""
    verify = _info_of(record, "verify")
    if verify is None:
        return None
    try:
        # A verify.json without the field used version 1 (docs/verify.md).
        version = read_verify_record(run_dir, verify).get("scoring_version", 1)
    except ValueError:
        return "unknown"
    return version if type(version) is int and version > 0 else "unknown"


def _agent_name(record):
    """The agent's ``name`` when it is a non-empty str, otherwise ``"?"``."""
    if not isinstance(record, dict):
        return "?"
    agent = record.get("agent")
    if isinstance(agent, dict):
        name = agent.get("name")
        if isinstance(name, str) and name:
            return name
    return "?"


def _completeness_note(record):
    """A short reason the record is incomplete, or None when it is complete.

    A record is complete only when it is a ``schema_version == 1`` dict,
    ``agent`` is a dict whose ``name`` is a non-empty str, and ``status`` is one
    of ``STATUSES``.
    """
    if not isinstance(record, dict):
        return "record is not a manifest"
    if record.get("schema_version") != SCHEMA_VERSION:
        return "unsupported schema_version"
    agent = record.get("agent")
    if not isinstance(agent, dict) \
            or not isinstance(agent.get("name"), str) \
            or not agent.get("name"):
        return "agent name missing or empty"
    if record.get("status") not in STATUSES:
        return "unknown status"
    return None


def _consistency_note(record, case_id, run_id):
    """Why a complete record cannot be trusted as this run's result, or None.

    The runner names both directories after the record and only reports ``pass``
    for a graded run without violations or an exceeded budget. A wall-clock
    timeout or missing budget metrics, both in ``agent_result``, rule it out too.
    """
    if record.get("run_id") != run_id:
        return "run_id does not match the directory name"
    if record.get("case_id") != case_id:
        return "case_id does not match the directory name"
    if record.get("status") == "pass":
        if record.get("graded") is not True:
            return "pass without graded=true"
        for key in ("violations", "budget_exceeded"):
            if record.get(key) not in (None, []):
                return "pass with " + key
        for key in ("timed_out", "budget_metrics_missing"):
            if _info_of(record, "agent_result", key):
                return "pass with " + key
    return None


def load_runs(runs_dir):
    """Runs discovered at depth two under ``runs_dir``, sorted by case then id.

    A run without a parseable schema_version 1 manifest is incomplete and carries
    agent "?", status None, a null record and a non-empty note. A parsed record
    that is inconsistent is also incomplete but keeps its agent and record.
    """
    root = Path(runs_dir)
    runs = []
    if not root.is_dir():
        return runs
    for case_dir in sorted(root.iterdir(), key=str):
        if case_dir.is_symlink() or not case_dir.is_dir():
            continue
        for run_dir in sorted(case_dir.iterdir(), key=str):
            if run_dir.is_symlink() or not run_dir.is_dir():
                continue
            record, note = _read_record(run_dir)
            if record is not None:
                note = (note or _completeness_note(record)
                        or _consistency_note(record, case_dir.name, run_dir.name))
            note = note or ""
            complete = note == ""
            agent = _agent_name(record) if record is not None else "?"
            runs.append({
                "case_id": case_dir.name,
                "run_id": run_dir.name,
                "agent": agent,
                "status": record.get("status") if complete else None,
                "complete": complete,
                "record": record,
                "note": note or "",
                "scoring_version": _scoring_version(run_dir, record),
            })
    runs.sort(key=lambda r: (r["case_id"], r["run_id"]))
    return runs


def _info_of(record, *path):
    """Nested dict value following ``path`` keys, or None if absent or not a dict."""
    current = record
    for key in path:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _client_identity(record):
    for path in (("agent", "sandbox", "client"), ("agent", "info", "client"), ("usage", "client")):
        value = _info_of(record, *path)
        if isinstance(value, str) and value:
            version = _info_of(record, "agent", "sandbox", "client_version")
            return (value, version if isinstance(version, str) else "")
    return ("", "")


def _run_conditions(record):
    """The ``RUN_CONDITIONS`` of a record; None for a missing or malformed value."""
    values = {}
    for field in RUN_CONDITIONS:
        value = _info_of(record, field)
        values[field] = value if isinstance(value, str) and value else None
    limits = _info_of(record, "limits")
    limits = {key: value if type(value := _info_of(limits, key)) is int else None for key in LIMITS}
    values["limits"] = limits if any(value is not None for value in limits.values()) else None
    return values


def _split_by_scoring_version(group):
    """``{scoring version: runs}`` for runs that otherwise share a row.

    A run without a grading record (not graded: a violation, an exceeded budget,
    an infra error) joins the only version read from the scored runs, or from the
    unscored ones when no scored run has one. With several versions it is not
    guessed, and it counts in no version's pass rate.
    """
    def versions(runs):
        return {run.get("scoring_version") for run in runs} - {None}

    found = versions(r for r in group if r["status"] in SCORED_STATUSES) or versions(group)
    readable = found - {"unknown"}
    if len(readable) == 1:
        fallback, = readable
    else:
        fallback = "unknown" if found and not readable else None
    split = {}
    for run in group:
        version = run.get("scoring_version")
        split.setdefault(fallback if version is None else version, []).append(run)
    # None and "unknown" do not compare with integers.
    return sorted(split.items(), key=lambda item: json.dumps(item[0]))


def summarize(runs):
    """Collapse runs by case, agent, client version, response model and conditions.

    ``infra_error`` and incomplete runs are counted and shown, but excluded from
    ``scored`` and from the medians. A duration that is not finite or is negative,
    and a negative usage count, are ignored (``json.loads`` accepts NaN and
    Infinity), as is an integer too large for a float; the run itself is still
    counted.
    """
    reported = []
    versions = {}
    for run in runs:
        client, version = _client_identity(run["record"])
        # agent "?" の記録は条件を読まず、従来どおりケースごとの 1 行にまとめる。
        conditions = _run_conditions(run["record"] if run["agent"] != "?" else None)
        key = (run["case_id"], run["agent"], client, json.dumps(conditions, sort_keys=True))
        reported.append((key, version, run))
        if version:
            versions.setdefault(key, set()).add(version)

    grouped = {}
    for key, version, run in reported:
        known = versions.get(key, ())
        # 事前確認で版を取得できなかった試行は、同じ構成・条件に版が一つだけあればそこへ計上する。
        case_id, agent, client, conditions = key
        if client and not version and run["status"] == "infra_error" and len(known) == 1:
            version, = known
        response_model = _info_of(run["record"], "agent", "sandbox", "response_model")
        if not isinstance(response_model, str) or not response_model.strip():
            response_model = ""
        grouped.setdefault((case_id, agent, client, version, response_model, conditions), []).append(run)

    split = [(key, scoring, runs_of_version) for key, group in sorted(grouped.items())
             for scoring, runs_of_version in
             (_split_by_scoring_version(group) if key[1] != "?" else [(None, group)])]
    rows = []
    for (case_id, agent, client, version, response_model, conditions), scoring, group in split:
        scored = [r for r in group if r["status"] in SCORED_STATUSES]

        model = None
        for run in group:  # the first complete run supplies the model
            if run["complete"]:
                candidate = (_info_of(run["record"], "agent", "sandbox", "model")
                             or _info_of(run["record"], "agent", "info", "model"))
                model = candidate if isinstance(candidate, str) else None
                break

        counts = Counter(r["status"] for r in group if r["status"] in STATUSES)
        incomplete = sum(1 for run in group if not run["complete"])
        scored_total = counts["pass"] + counts["task_fail"] + counts["invalid_submission"]

        durations = []
        for run in scored:
            seconds = run["record"].get("duration_seconds")
            if isinstance(seconds, (int, float)) and not isinstance(seconds, bool) \
                    and (isinstance(seconds, int) or math.isfinite(seconds)) and seconds >= 0 \
                    and _fits_float(seconds, 60):
                durations.append(seconds / 60)
        median_minutes = round(median(durations), 1) if durations else None

        def median_field(field):
            values = []
            for run in scored:
                usage = run["record"].get("usage")
                if not isinstance(usage, dict):
                    continue
                value = usage.get(field)
                if isinstance(value, int) and not isinstance(value, bool) and value >= 0 \
                        and _fits_float(value):
                    values.append(value)
            value = median(values)
            return round(value) if value is not None else None

        # None や欠落は「未検査」(追加前の runner、基準の tree がない run)で、印なしとは数えない。
        checked = [flags for run in group
                   if isinstance(flags := _info_of(run["record"], "review_flags"), list)]

        rows.append({
            "case_id": case_id,
            "agent": agent,
            "client": client or None,
            "client_version": version or None,
            "model": model,
            "response_model": response_model or None,
            **json.loads(conditions),
            "scoring_version": scoring,
            "runs": len(group),
            "pass": counts["pass"],
            "task_fail": counts["task_fail"],
            "invalid_submission": counts["invalid_submission"],
            "infra_error": counts["infra_error"],
            "incomplete": incomplete,
            "scored": scored_total,
            "pass_rate": counts["pass"] / scored_total if scored_total else None,
            "median_minutes": median_minutes,
            "median_output_tokens": median_field("output_tokens"),
            "median_input_tokens": median_field("input_tokens"),
            "median_cache_read_input_tokens": median_field("cache_read_input_tokens"),
            "median_tool_calls": median_field("tool_calls"),
            "review_flagged": sum(map(bool, checked)) if checked else None,
            "review_checked": len(checked),
        })
    return rows


def _str_cell(value):
    if value is None:
        return "-"
    return str(value).replace("|", "\\|")


def _int_cell(value):
    return "-" if value is None else str(int(value))


def _rate_cell(row):
    scored = row["scored"]
    if scored == 0:
        return "-"
    percent = round(row["pass"] / scored * 100)
    return f"{row['pass']}/{scored} ({percent}%)"


def _condition_text(field, value):
    if field == "limits" and value is not None:
        names = zip(("wall", "out", "tools"), LIMITS)
        return ",".join(f"{name}:{'-' if value.get(key) is None else value[key]}" for name, key in names)
    if value is None:
        return "-" if field == "scoring_version" else "unrecorded"
    value = str(value)
    if field == "image":
        value = value.removeprefix("sha256:")
    if field in ("image", "bundle_sha256", "grader_tests_sha256"):
        value = value[:12]
    return value if value.isprintable() else ascii(value)


def _condition_cells(rows):
    """Per row, the conditions that set it apart from other rows of its case.

    An unreadable grading version is named even when nothing else differs.
    """
    labels = ("image", "bundle", "grader", "package", "limits", "scoring")
    fields = tuple(zip(labels, (*RUN_CONDITIONS, "scoring_version")))
    seen = {}
    for row in rows:
        if row["agent"] == "?":
            continue
        for _, field in fields:
            value = row.get(field)
            # A run that was not graded has no version to differ in.
            if field != "scoring_version" or value is not None:
                seen.setdefault((row["case_id"], field), set()).add(json.dumps(value, sort_keys=True))
    cells = []
    for row in rows:
        parts = []
        for label, field in fields if row["agent"] != "?" else ():
            value = row.get(field)
            differs = len(seen.get((row["case_id"], field), ())) > 1
            if differs or (field == "scoring_version" and value == "unknown"):
                parts.append(f"{label}={_condition_text(field, value)}")
        cells.append(" ".join(parts))
    return cells


def to_markdown(rows):
    """Render rows as a GitHub table followed by the protocol notes line."""
    # 検査した記録がなければ列を足さず、過去の記録の表は変えない。
    review = any(row.get("review_checked") for row in rows)
    # 条件が違う行がなければ列を足さない。
    conditions = _condition_cells(rows)
    titles, alignment = HEADER.splitlines()
    if review:
        titles, alignment = f"{titles} review flags |", f"{alignment}---:|"
    if any(conditions):
        titles, alignment = f"{titles} conditions |", f"{alignment}---|"
    lines = [f"{titles}\n{alignment}\n"]
    for row, condition in zip(rows, conditions):
        client = " ".join(value for value in (row.get("client"), row.get("client_version")) if value)
        cells = [
            _str_cell(row["case_id"]), _str_cell(row["agent"]), _str_cell(client or None),
            _str_cell(row["model"]),
            _int_cell(row["runs"]), _int_cell(row["pass"]), _int_cell(row["task_fail"]),
            _int_cell(row["invalid_submission"]), _int_cell(row["infra_error"]),
            _int_cell(row["incomplete"]), _rate_cell(row),
            str(row["median_minutes"]) if row["median_minutes"] is not None else "-",
            _int_cell(row["median_output_tokens"]), _int_cell(row["median_input_tokens"]),
            _int_cell(row.get("median_cache_read_input_tokens")), _int_cell(row["median_tool_calls"]),
            _str_cell(row.get("response_model")),
        ]
        if review:
            checked = row.get("review_checked")
            cells.append(f"{row['review_flagged']}/{checked}" if checked else "-")
        if any(conditions):
            cells.append(_str_cell(condition or "-"))
        lines.append("| " + " | ".join(cells) + " |\n")
    return "".join(lines) + "\n" + NOTES + "\n"


def _filter(rows, cases, agents):
    if cases:
        rows = [r for r in rows if r["case_id"] in cases]
    if agents:
        rows = [r for r in rows if r["agent"] in agents]
    return rows


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs-dir", required=True, help="directory holding the run manifests")
    parser.add_argument("--case", action="append", default=[], metavar="ID", help="repeatable case id")
    parser.add_argument("--agent", action="append", default=[], metavar="NAME", help="repeatable agent name")
    parser.add_argument("--format", choices=("md", "json"), default="md", help="output format; default md")
    parser.add_argument("--out", default=None, help="write output to this file instead of stdout")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    runs_dir = Path(args.runs_dir)
    if not runs_dir.is_dir():
        print("runs dir does not exist: " + str(runs_dir), file=sys.stderr)
        return 2

    runs = load_runs(runs_dir)
    for run in _filter(runs, args.case, args.agent):
        # Only announce runs that the manifest fields alone would have counted.
        record = run["record"]
        if not run["complete"] and record is not None and _completeness_note(record) is None:
            # A directory name with a newline must not be able to add lines.
            name = run["case_id"] + "/" + run["run_id"]
            name = name if name.isprintable() else ascii(name)
            print(f"incomplete: {name}: {run['note']}", file=sys.stderr)

    rows = _filter(summarize(runs), args.case, args.agent)
    if not rows:
        text = "no runs\n"
    elif args.format == "json":
        text = json.dumps(rows, indent=2)
    else:
        text = to_markdown(rows)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
