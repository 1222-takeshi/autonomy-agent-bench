"""Keep ported language units consistent with docs/language-matrix.md."""
import hashlib
import json
import re
import shutil
import tempfile
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = {"cpp": "cpp17", "rust": "rust2021"}


def topic_table(root):
    text = (root / "docs/language-matrix.md").read_text(encoding="utf-8")
    section = text.split("\n## 8.", 1)[1].split("\n## 9.", 1)[0]
    return re.findall(r"^\| `([^`]+)` \| ([a-z-]+) \|", section, re.MULTILINE)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unit_errors(root):
    drafts = root / "cases/drafts"
    groups = dict(topic_table(root))
    errors = []
    for unit in sorted(drafts.iterdir()):
        topic, _, suffix = unit.name.rpartition("_")
        if suffix not in LANGUAGES:
            continue
        original = drafts / topic
        if groups.get(topic) != "reviewed":
            errors.append(f"{unit.name}: topic is not reviewed in the matrix")
        if not original.is_dir():
            errors.append(f"{unit.name}: Python original is missing")
            continue
        meta = json.loads((unit / "meta/meta.json").read_text(encoding="utf-8"))
        identity = (meta.get("id"), meta.get("unit_id"), meta.get("language"))
        if identity != (topic, unit.name, LANGUAGES[suffix]):
            errors.append(f"{unit.name}: id, unit_id or language mismatch")
        if meta.get("dependencies") != []:
            errors.append(f"{unit.name}: dependencies must be empty")
        if meta.get("generator", {}).get("runtime") != "CPython 3.12.3":
            errors.append(f"{unit.name}: generator interpreter is not pinned")
        for folder in ("generator", "samples"):
            ours, theirs = (
                {p.relative_to(base): p.read_bytes() for p in (base / folder).rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts}
                for base in (unit, original))
            if not theirs or ours != theirs:
                errors.append(f"{unit.name}: {folder}/ differs from the Python original")
        recorded = dict(meta.get("file_sha256", {}))
        recorded.update({s["path"]: s["sha256"] for s in meta.get("samples", [])})
        required = set(meta["readonly_paths"])
        required.update(
            p.relative_to(unit).as_posix()
            for folder in ("generator", "samples") for p in (unit / folder).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts)
        for name in sorted(required - recorded.keys()):
            errors.append(f"{unit.name}: no hash record for {name}")
        for name, expected in recorded.items():
            if not (unit / name).is_file() or digest(unit / name) != expected:
                errors.append(f"{unit.name}: hash mismatch for {name}")
    return errors


class LanguageMatrixTests(unittest.TestCase):
    def test_table_covers_new_topics_and_ready_cases(self):
        rows = topic_table(ROOT)
        self.assertEqual(len({topic for topic, _ in rows}), len(rows))
        counts = Counter(group for _, group in rows)
        self.assertEqual(set(counts), {"reviewed", "fix-first", "redesign", "ready-cpp"})
        self.assertEqual(len(rows) - counts["ready-cpp"], 32)
        catalog = json.loads((ROOT / "cases/catalog.json").read_text(encoding="utf-8"))
        self.assertEqual({topic for topic, group in rows if group == "ready-cpp"},
                         {c["id"] for c in catalog["cases"] if c["status"] == "ready"})

    def test_ported_units_follow_the_contract(self):
        self.assertEqual(unit_errors(ROOT), [])

    def test_both_readmes_link_the_matrix(self):
        for name, link in (("README.md", "(docs/language-matrix.md)"),
                           ("docs/README.ja.md", "(language-matrix.md)")):
            self.assertIn(link, (ROOT / name).read_text(encoding="utf-8"), name)


class LanguageMatrixViolationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name in ("docs/language-matrix.md", "cases/drafts/lqr_ackermann",
                     "cases/drafts/lqr_ackermann_cpp"):
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            (shutil.copytree if (ROOT / name).is_dir() else shutil.copy)(ROOT / name, target)
        self.unit = self.root / "cases/drafts/lqr_ackermann_cpp"

    def assert_reports(self, fragment):
        errors = unit_errors(self.root)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def append(self, path):
        path.write_bytes(path.read_bytes() + b"\n")

    def test_unchanged_copy_passes(self):
        self.assertEqual(unit_errors(self.root), [])

    def test_diverged_generator_and_sample(self):
        self.append(self.unit / "generator/generate.py")
        self.append(self.unit / "samples/practice_seed_7.json")
        self.assert_reports("generator/ differs")
        self.assert_reports("samples/ differs")

    def test_extra_sample(self):
        (self.unit / "samples/extra.json").write_text("{}")
        self.assert_reports("samples/ differs")

    def test_stale_starter_hash(self):
        self.append(self.unit / "starter/lqr.hpp")
        self.assert_reports("hash mismatch for starter/lqr.hpp")

    def edit_meta(self, change):
        path = self.unit / "meta/meta.json"
        meta = json.loads(path.read_text(encoding="utf-8"))
        change(meta)
        path.write_text(json.dumps(meta))

    def test_missing_hash_record(self):
        path = self.unit / "meta/meta.json"
        original = path.read_bytes()
        for name, drop in (
                ("starter/lqr.hpp", lambda m: m["file_sha256"].pop("starter/lqr.hpp")),
                ("generator/generate.py",
                 lambda m: m["file_sha256"].pop("generator/generate.py")),
                ("samples/practice_seed_7.json", lambda m: m["samples"].pop())):
            with self.subTest(name):
                path.write_bytes(original)
                self.edit_meta(drop)
                self.assert_reports(f"no hash record for {name}")

    def test_wrong_sample_hash(self):
        self.edit_meta(lambda m: m["samples"][0].update(sha256="0" * 64))
        self.assert_reports("hash mismatch for samples/practice_seed_7.json")

    def test_recorded_file_missing(self):
        (self.unit / "starter/test_smoke.cpp").unlink()
        self.assert_reports("hash mismatch for starter/test_smoke.cpp")

    def test_wrong_identity(self):
        for key in ("id", "unit_id"):
            with self.subTest(key):
                shutil.copy(ROOT / "cases/drafts/lqr_ackermann_cpp/meta/meta.json",
                            self.unit / "meta/meta.json")
                self.edit_meta(lambda m: m.update({key: "other"}))
                self.assert_reports("id, unit_id or language mismatch")

    def test_wrong_metadata(self):
        path = self.unit / "meta/meta.json"
        meta = json.loads(path.read_text(encoding="utf-8"))
        meta.update(language="rust2021", dependencies=["eigen"])
        meta["generator"]["runtime"] = "CPython 3.13"
        path.write_text(json.dumps(meta))
        for fragment in ("language mismatch", "dependencies", "not pinned"):
            self.assert_reports(fragment)

    def test_topic_ported_before_its_gate(self):
        doc = self.root / "docs/language-matrix.md"
        doc.write_text(doc.read_text(encoding="utf-8").replace(
            "| `lqr_ackermann` | reviewed |", "| `lqr_ackermann` | fix-first |"), encoding="utf-8")
        self.assert_reports("not reviewed")

    def test_missing_python_original(self):
        self.unit.rename(self.unit.with_name("grid_astar_cpp"))
        self.assert_reports("Python original is missing")


if __name__ == "__main__":
    unittest.main()
