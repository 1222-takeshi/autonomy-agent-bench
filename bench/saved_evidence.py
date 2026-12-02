"""Verify one explicitly selected directory of saved grading evidence."""

import argparse
import hashlib
import json
import math
import re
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


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        print(json.dumps(_held("invalid_arguments")))
        self.exit(2)


def read_saved_evidence(
    run_dir: str | Path, *, include_record_evidence: bool = False,
    expected_run_sha256: str | None = None, expected_verify_sha256: str | None = None,
) -> dict[str, str]:
    """Verify saved records against an optional pair of lowercase SHA-256 hashes."""
    expected_digests = (expected_run_sha256, expected_verify_sha256)
    if expected_digests != (None, None) and any(
        not isinstance(value, str) or not re.fullmatch(catalog.HEX64, value)
        for value in expected_digests
    ):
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
    args = parser.parse_args(argv)
    result = read_saved_evidence(
        args.run_dir, include_record_evidence=args.include_record_evidence,
        expected_run_sha256=args.expected_run_sha256, expected_verify_sha256=args.expected_verify_sha256,
    )
    print(json.dumps(result))
    if result["status"] == "verified":
        return 0
    return 2 if result.get("reason") == "invalid_arguments" else 1


if __name__ == "__main__":
    raise SystemExit(main())
