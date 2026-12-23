"""読めない run.json が 1 件あっても、bench.report が incomplete として残りを集計することを固定する。"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
DEEP = {"array": "[" * 100000 + "]" * 100000, "object": '{"a":' * 100000 + "1" + "}" * 100000}
UNREADABLE = {
    **{f"deep {name}": text.encode() for name, text in DEEP.items()},
    "deep field": ('{"schema_version": 1, "usage": ' + DEEP["array"] + "}").encode(),
    "not utf-8": b'{"schema_version": 1, "note": "\xff"}',
    "5000 digit integer": b'{"schema_version": 1, "duration_seconds": ' + b"9" * 5000 + b"}",
}


def manifest(**changes):
    record = {"schema_version": 1, "status": "pass", "duration_seconds": 60,
              "agent": {"name": "alpha"}, "usage": {"output_tokens": 10}}
    record.update(changes)
    return json.dumps(record).encode()


class UnreadableRunTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runs = Path(tmp.name)
        self.put("A", "r1", manifest())
        self.put("A", "r2", manifest(status="task_fail"))
        self.put("B", "r1", manifest())

    def put(self, case, run_id, payload):
        run_dir = self.runs / case / run_id
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "run.json").write_bytes(payload)

    def report(self, fmt):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(
            [sys.executable, "-m", "bench.report", "--runs-dir", str(self.runs), "--format", fmt],
            cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        return result.stdout

    def test_one_unreadable_record_is_incomplete_and_the_rest_are_reported(self):
        for text in DEEP.values():
            with self.assertRaises(RecursionError):
                json.loads(text)  # 前提: この深さは読込みで再帰上限に達する
        for name, payload in UNREADABLE.items():
            with self.subTest(name):
                self.put("A", "r3", payload)
                rows = {(r["case_id"], r["agent"]): (r["runs"], r["pass"], r["task_fail"], r["incomplete"])
                        for r in json.loads(self.report("json"))}
                self.assertEqual(rows, {("A", "?"): (1, 0, 0, 1), ("A", "alpha"): (2, 1, 1, 0),
                                        ("B", "alpha"): (1, 1, 0, 0)})
                self.assertIn("| A | alpha | - | - | 2 | 1 | 1 |", self.report("md"))

    def test_output_matches_that_of_a_syntactically_broken_record(self):
        self.put("A", "r3", b"{")
        expected = {fmt: self.report(fmt) for fmt in ("md", "json")}
        for name, payload in UNREADABLE.items():
            with self.subTest(name):
                self.put("A", "r3", payload)
                self.assertEqual({fmt: self.report(fmt) for fmt in ("md", "json")}, expected)

    def test_nesting_that_can_be_parsed_stays_complete(self):
        self.put("B", "r1", manifest(extra=json.loads("[" * 500 + "]" * 500)))
        rows = json.loads(self.report("json"))
        self.assertEqual([(r["case_id"], r["pass"], r["incomplete"]) for r in rows],
                         [("A", 1, 0), ("B", 1, 0)])


if __name__ == "__main__":
    unittest.main()
