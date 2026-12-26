"""Pins the public lqr_ackermann_cpp draft: shared inputs, recorded hashes, starter build."""
import hashlib
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

DRAFTS = Path(__file__).resolve().parents[1] / "cases/drafts"
CASE = DRAFTS / "lqr_ackermann_cpp"
PYTHON_CASE = DRAFTS / "lqr_ackermann"
META = json.loads((CASE / "meta/meta.json").read_text(encoding="utf-8"))
SAMPLE = "samples/practice_seed_7.json"
GENERATOR = "generator/generate.py"
# Calls the typed API on the practice sample's values; the unsolved starter returns 0.
PROBE = """
#include "lqr.hpp"
int main() {
    const lqr::Input data{{%r, %r}, %r, %r, %r, %d, {%r, %r}, {%r, %r}, %r, %r};
    return lqr::steer(data) == 0.0 ? 0 : 1;
}
"""


class SharedInputTest(unittest.TestCase):
    def test_generator_and_sample_match_python_original(self):
        for name in (GENERATOR, SAMPLE):
            with self.subTest(name):
                self.assertEqual((CASE / name).read_bytes(), (PYTHON_CASE / name).read_bytes())

    def test_seed_7_regenerates_the_sample(self):
        out = subprocess.run([sys.executable, "-B", str(CASE / GENERATOR), "--seed", "7"],
                             capture_output=True, check=True, timeout=60).stdout
        self.assertEqual(out, (CASE / SAMPLE).read_bytes())

    def test_recorded_hashes_match_files(self):
        recorded = dict(META["file_sha256"])
        for sample in META["samples"]:
            recorded[sample["path"]] = sample["sha256"]
        for name, expected in recorded.items():
            with self.subTest(name):
                self.assertEqual(hashlib.sha256((CASE / name).read_bytes()).hexdigest(), expected)
        self.assertTrue(set(META["readonly_paths"]) <= set(recorded))


@unittest.skipUnless(shutil.which("g++"), "g++ is not installed")
class StarterBuildTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)

    def build(self, *sources):
        """Compile with the flags of the public build command; return the binary path."""
        command = shlex.split(META["public_commands"]["build"])
        flags = [arg for arg in command if arg.startswith("-") and arg != "-o"]
        binary = self.temp / "out"
        done = subprocess.run(["g++", *flags, "-Istarter", *map(str, sources), "-o", str(binary)],
                              cwd=CASE, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return binary

    def run_binary(self, binary):
        return subprocess.run([str(binary)], capture_output=True, timeout=60).returncode

    def test_public_smoke_test_passes_on_starter(self):
        binary = self.build("starter/lqr.cpp", "starter/test_smoke.cpp")
        self.assertEqual(self.run_binary(binary), 0)

    def test_public_smoke_test_rejects_wrong_command(self):
        for value in ("0.1", "-0.1", "__builtin_nan(\"\")"):
            with self.subTest(value):
                wrong = self.temp / "wrong.cpp"
                wrong.write_text('#include "lqr.hpp"\n'
                                 f"double lqr::steer(const Input&) {{ return {value}; }}\n",
                                 encoding="utf-8")
                self.assertEqual(self.run_binary(self.build(wrong, "starter/test_smoke.cpp")), 1)

    def test_starter_is_unsolved_on_practice_sample(self):
        data = json.loads((CASE / SAMPLE).read_text(encoding="utf-8"))
        probe = self.temp / "probe.cpp"
        probe.write_text(PROBE % (
            *data["state"], data["speed_mps"], data["wheelbase_m"], data["dt_s"],
            data["horizon_steps"], *data["q"], *data["q_final"], data["r"],
            data["max_steer_rad"]), encoding="utf-8")
        self.assertEqual(self.run_binary(self.build("starter/lqr.cpp", probe)), 0)


if __name__ == "__main__":
    unittest.main()
