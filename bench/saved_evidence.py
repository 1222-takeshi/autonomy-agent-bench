"""Verify one explicitly selected directory of saved grading evidence."""

import argparse
import hashlib
import json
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


def _read_object(path: Path) -> tuple[dict[str, object], bytes]:
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError
    raw = path.read_bytes()
    record = json.loads(raw.decode("utf-8"))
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
) -> dict[str, str]:
    """Return verified identity, optional record evidence, or a fixed hold reason."""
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
    if include_record_evidence:
        result.update(
            run_sha256=hashlib.sha256(run_raw).hexdigest(),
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
    args = parser.parse_args(argv)
    result = read_saved_evidence(args.run_dir, include_record_evidence=args.include_record_evidence)
    print(json.dumps(result))
    return 0 if result["status"] == "verified" else 1


if __name__ == "__main__":
    raise SystemExit(main())
