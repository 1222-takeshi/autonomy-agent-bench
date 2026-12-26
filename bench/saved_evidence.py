"""Verify one explicitly selected directory of saved grading evidence."""

import argparse
import hashlib
import json
import math
import re
from collections.abc import Sequence
from pathlib import Path
from typing import NoReturn

from bench import catalog, report, run, verify


_IDENTITY_PATTERNS = {
    "case_id": r"(?:" + "|".join(catalog.TRACKS.values()) + r")-[0-9]{3}",
    "run_id": run.RUN_ID_RE,
    "bundle_sha256": catalog.HEX64,
    "grader_tests_sha256": catalog.HEX64,
    "image": "sha256:" + catalog.HEX64,
}


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    record: dict[str, object] = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("duplicate JSON member")
        record[key] = value
    return record


def _reject_constant(_constant: str) -> NoReturn:
    raise ValueError("non-finite JSON constant")


def _finite_float(number: str) -> float:
    value = float(number)
    if not math.isfinite(value):
        raise ValueError("non-finite JSON number")
    return value


def _read_object(path: Path) -> tuple[dict[str, object], bytes]:
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError
    raw = path.read_bytes()
    record = json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
        parse_float=_finite_float,
    )
    if not isinstance(record, dict):
        raise ValueError
    return record, raw


def _supported(record: dict[str, object], version: int) -> bool:
    actual = record.get("schema_version")
    return type(actual) is int and actual == version


def _held(reason: str) -> dict[str, str]:
    return {"status": "held", "reason": reason}


def _required_case_pairs(cases: Sequence[Sequence[str]]) -> list[tuple[str, str]] | None:
    if not isinstance(cases, Sequence) or not cases:
        return None
    pairs = []
    for case in cases:
        if not isinstance(case, Sequence) or isinstance(case, str) or len(case) != 2:
            return None
        suite, name = case
        if not all(isinstance(value, str) and value.strip() for value in (suite, name)):
            return None
        pairs.append((suite, name))
    return pairs if len(set(pairs)) == len(pairs) else None


def _required_case_reason(grading: dict[str, object], pairs: list[tuple[str, str]]) -> str | None:
    if "tests" not in grading:
        return "missing_test_results"
    tests = grading["tests"]
    if not isinstance(tests, list):
        return "invalid_test_results"

    matches: dict[tuple[str, str], list[str]] = {pair: [] for pair in pairs}
    for test in tests:
        if not isinstance(test, dict):
            return "invalid_test_results"
        suite, name, status = test.get("suite"), test.get("name"), test.get("status")
        if (not isinstance(suite, str) or not suite.strip()
                or not isinstance(name, str) or not name.strip()
                or not isinstance(status, str) or status not in ("pass", "skip", "fail")):
            return "invalid_test_results"
        matching = matches.get((suite, name))
        if matching is not None:
            matching.append(status)

    if grading.get("phase") != "test":
        return "unsuccessful_test_phase"
    for matching in matches.values():
        if not matching:
            return "required_case_missing"
        if len(matching) > 1:
            return "required_case_duplicate"
        if matching[0] == "skip":
            return "required_case_skipped"
        if matching[0] == "fail":
            return "required_case_failed"
    if grading.get("status") != "pass":
        return "unsuccessful_test_phase"
    return _test_counts_reason(grading, tests)


def _is_valid_counts(counts: object) -> bool:
    return (
        isinstance(counts, dict)
        and counts.keys() == {"total", "pass", "fail", "skip"}
        and all(type(value) is int and value >= 0 for value in counts.values())
    )


def _test_counts_reason(grading: dict[str, object], tests: list[dict[str, object]]) -> str | None:
    """Compare explicit counts with every validated row; legacy records without counts pass."""
    if "counts" not in grading:
        return None
    counts = grading["counts"]
    if not _is_valid_counts(counts):
        return "invalid_test_counts"
    statuses = [test["status"] for test in tests]
    recounted = {"total": len(statuses), **{status: statuses.count(status) for status in ("pass", "fail", "skip")}}
    return None if counts == recounted else "test_counts_mismatch"


def _manifest_counts_reason(summary: dict[str, object], grading: dict[str, object]) -> str | None:
    """Compare explicit run.json verify.counts with verify.json counts; legacy runs without counts pass."""
    if "counts" not in summary:
        return None
    manifest_counts = summary["counts"]
    if not _is_valid_counts(manifest_counts):
        return "invalid_manifest_counts"
    verify_counts = grading.get("counts")
    if not _is_valid_counts(verify_counts) or manifest_counts != verify_counts:
        return "manifest_counts_mismatch"
    return None


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        print(json.dumps(_held("invalid_arguments")))
        self.exit(2)


def read_saved_evidence(
    run_dir: str | Path, *, include_record_evidence: bool = False,
    expected_run_sha256: str | None = None, expected_verify_sha256: str | None = None,
    required_cases: Sequence[Sequence[str]] | None = None,
) -> dict[str, str]:
    """Verify saved records, requiring both expected hashes when checking case pairs.

    Case-pair checking also recounts explicit ``counts`` from every saved row.
    """
    expected_digests = (expected_run_sha256, expected_verify_sha256)
    if (required_cases is not None or expected_digests != (None, None)) and any(
        not isinstance(value, str) or not re.fullmatch(catalog.HEX64, value)
        for value in expected_digests
    ):
        return _held("invalid_arguments")

    pairs = None
    if required_cases is not None:
        pairs = _required_case_pairs(required_cases)
        if pairs is None:
            return _held("invalid_arguments")

    directory = Path(run_dir)
    try:
        manifest, run_raw = _read_object(directory / "run.json")
    except FileNotFoundError:
        return _held("incomplete_run")
    except OSError:
        return _held("unreadable_run")
    except (ValueError, RecursionError):
        return _held("invalid_run_json")
    if not _supported(manifest, run.SCHEMA_VERSION):
        return _held("unsupported_run_schema")
    if report._completeness_note(manifest) is not None:
        return _held("incomplete_run")
    run_sha256 = None
    if expected_run_sha256 is not None:
        run_sha256 = hashlib.sha256(run_raw).hexdigest()
        if run_sha256 != expected_run_sha256:
            return _held("expected_run_digest_mismatch")

    try:
        grading, verify_raw = _read_object(directory / "verify.json")
    except FileNotFoundError:
        return _held("missing_verify")
    except OSError:
        return _held("unreadable_verify")
    except (ValueError, RecursionError):
        return _held("invalid_verify_json")
    if not _supported(grading, verify.SCHEMA_VERSION):
        return _held("unsupported_verify_schema")

    summary = manifest.get("verify")
    if not isinstance(summary, dict) or summary.get("status") not in run.STATUSES:
        return _held("invalid_verify_summary")
    digest = summary.get("record_sha256")
    if not isinstance(digest, str) or not re.fullmatch(catalog.HEX64, digest):
        return _held("invalid_verify_summary")

    # JSON の解析に使ったバイトをそのまま照合する。
    verify_sha256 = hashlib.sha256(verify_raw).hexdigest()
    if expected_verify_sha256 is not None and verify_sha256 != expected_verify_sha256:
        return _held("expected_verify_digest_mismatch")
    if verify_sha256 != digest:
        return _held("digest_mismatch")
    grading_status = grading.get("status")
    if not isinstance(grading_status, str) or grading_status not in run.STATUSES:
        return _held("invalid_verify_status")
    if grading_status != summary["status"]:
        return _held("status_mismatch")
    if manifest.get("graded") is not True:
        return _held("run_not_graded")
    run_status = manifest.get("status")
    if not isinstance(run_status, str) or run_status != grading_status:
        return _held("run_status_mismatch")

    result = {"status": "verified"}
    for field, pattern in _IDENTITY_PATTERNS.items():
        value = manifest.get(field)
        if not isinstance(value, str) or not re.fullmatch(pattern, value):
            return _held("invalid_run_identity")
        result[field] = value

    # 旧形式では採点入力の両項目が無い。片方でもあれば両方を照合する。
    if "tests_sha256" in grading or "image" in grading:
        tests_sha256 = grading.get("tests_sha256")
        image = grading.get("image")
        if not isinstance(tests_sha256, str) or not isinstance(image, str):
            return _held("invalid_verify_identity")
        if tests_sha256 != result["grader_tests_sha256"]:
            return _held("grader_tests_mismatch")
        if image != result["image"]:
            return _held("grader_image_mismatch")

    # verify に package がある形式だけ、採点対象の一致を確認する。
    if "package" in grading:
        run_package = manifest.get("package")
        verify_package = grading["package"]
        if not all(isinstance(value, str) and value.strip() for value in (run_package, verify_package)):
            return _held("invalid_package_identity")
        if run_package != verify_package:
            return _held("package_mismatch")

    if pairs is not None:
        reason = _required_case_reason(grading, pairs)
        if reason is not None:
            return _held(reason)

    manifest_counts_reason = _manifest_counts_reason(summary, grading)
    if manifest_counts_reason is not None:
        return _held(manifest_counts_reason)

    if include_record_evidence:
        if run_sha256 is None:
            run_sha256 = hashlib.sha256(run_raw).hexdigest()
        result.update(
            run_sha256=run_sha256,
            verify_sha256=verify_sha256,
            run_status=run_status,
            grading_status=grading_status,
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = _ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument(
        "--include-record-evidence", action="store_true",
        help="include SHA-256 hashes and statuses for verified records",
    )
    parser.add_argument("--expected-run-sha256", help="expected run.json SHA-256, supplied with --expected-verify-sha256")
    parser.add_argument(
        "--expected-verify-sha256", help="expected verify.json SHA-256, supplied with --expected-run-sha256",
    )
    parser.add_argument(
        "--require-case", action="append", nargs=2, metavar=("SUITE", "NAME"),
        help="require one saved pass for an exact full suite and case name (repeatable; requires both expected hashes)",
    )
    args = parser.parse_args(argv)
    result = read_saved_evidence(
        args.run_dir, include_record_evidence=args.include_record_evidence,
        expected_run_sha256=args.expected_run_sha256, expected_verify_sha256=args.expected_verify_sha256,
        required_cases=args.require_case,
    )
    print(json.dumps(result))
    if result["status"] == "verified":
        return 0
    return 2 if result.get("reason") == "invalid_arguments" else 1


if __name__ == "__main__":
    raise SystemExit(main())
