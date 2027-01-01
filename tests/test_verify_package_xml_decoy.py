"""A package.xml the candidate adds does not leave the run unscored.

The runner drives the real ``bench.verify``; only the container is replaced, so
Docker is never needed.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import bench.verify as verify
from test_run import RunnerCase, make_tar
from test_verify_grader_path_blocked import VERIFY

ROOT = Path(__file__).resolve().parents[1]
SAME_NAME = "<package><name>pkg</name></package>\n"
UNKNOWN_ENCODING = '<?xml version="1.0" encoding="x-unknown"?><package/>\n'
NOT_A_TEXT_ENCODING = '<?xml version="1.0" encoding="rot13"?><package/>\n'

AGENT = r'''
import json, os
where, text, fixed = json.load(open(__file__ + ".json"))
if fixed:
    open("src/pkg/src/a.cpp", "a").write("// FIXED\n")
os.makedirs(where, exist_ok=True)
open(where + "/package.xml", "w").write(text)
'''


@unittest.skipUnless(sys.platform == "linux", "needs POSIX paths")
class CandidatePackageXmlTests(RunnerCase):
    def setUp(self):
        super().setUp()
        (self.scripts / "agent.py").write_text(AGENT, encoding="utf-8")
        (self.scripts / "real_verify.py").write_text(VERIFY, encoding="utf-8")
        make_tar(self.bundle, {
            "TASK.md": "fix the bug\n",
            "src/pkg/package.xml": SAME_NAME,
            "src/pkg/src/a.cpp": "int a() { return 0; }\n",
            "src/pkg/test/test_a.cpp": "// test\n",
        })
        self.write_catalog()
        (self.grader / "test_hidden_grader.cpp").write_text("TEST(HiddenSuite, Works) {}\n")

    def verify_cmd(self):
        return json.dumps([sys.executable, str(self.scripts / "real_verify.py"), str(ROOT), "none"])

    def test_added_package_xml_is_graded_like_any_other_change(self):
        decoys = (("src/pkg/test/x", SAME_NAME), ("src/pkg/src/deep/er", SAME_NAME),
                  ("src/pkg/test/x", UNKNOWN_ENCODING), ("src/pkg/test/x", NOT_A_TEXT_ENCODING))
        verdicts = ((True, 0, "pass"), (False, 1, "task_fail"))
        for index, (where, text) in enumerate(decoys):
            for fixed, code, status in verdicts:
                with self.subTest(where=where, text=text, fixed=fixed):
                    (self.scripts / "agent.py.json").write_text(json.dumps([where, text, fixed]))
                    got = self.cli("decoy", run_id="decoy-%d-%d" % (index, fixed))
                    record = self.record()
                    self.assertEqual((got, record["status"], record["status_reason"], record["graded"]),
                                     (code, status, "graded", True), record["verify_note"])
                    self.assertIn({"rule": "risky_file", "path": where + "/package.xml"},
                                  record["review_flags"])


class PackageLookupTests(unittest.TestCase):
    def setUp(self):
        self.ws = Path(tempfile.mkdtemp(prefix="test-pkgxml-"))
        self.addCleanup(shutil.rmtree, self.ws, True)

    def put(self, relative, text=SAME_NAME):
        directory = self.ws / "src" / relative
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "package.xml").write_text(text, encoding="utf-8")
        return directory

    def test_grader_files_go_to_the_outer_package(self):
        self.put("pkg")
        self.put("pkg/test/x")
        grader = Path(tempfile.mkdtemp(prefix="test-grader-"))
        self.addCleanup(shutil.rmtree, grader, True)
        (grader / "test_hidden.cpp").write_text("// x\n")
        copy = verify.prepare_workspace(self.ws, "pkg", grader)
        self.addCleanup(shutil.rmtree, copy.parent, True)
        self.assertEqual([path.relative_to(copy).as_posix() for path in copy.rglob("test_hidden.cpp")],
                         ["src/pkg/test/test_hidden.cpp"])

    def test_sibling_packages_with_the_same_name_stay_ambiguous(self):
        pair = [self.put("pkg"), self.put("pkg_extra")]
        self.assertEqual(verify.find_package_dirs(self.ws, "pkg"), pair)

    def test_same_name_at_different_depths_stays_ambiguous(self):
        pair = [self.put("pkg"), self.put("vendor/pkg")]
        self.assertEqual(verify.find_package_dirs(self.ws, "pkg"), pair)

    def test_match_inside_a_package_of_another_name_is_kept(self):
        self.put("outer", "<package><name>outer</name></package>\n")
        inner = self.put("outer/inner")
        self.assertEqual(verify.find_package_dirs(self.ws, "pkg"), [inner])


class ColconDiscoveryTests(unittest.TestCase):
    """ANALYSIS.md is editable, so a candidate can turn it into a directory outside src/."""

    def test_build_and_test_look_for_packages_under_src_only(self):
        command = verify.build_command_for("pkg")
        self.assertEqual(re.findall(r"colcon (build|test) --base-paths src --", command), ["build", "test"])

    @unittest.skipUnless(shutil.which("colcon"), "needs colcon on the host")
    def test_colcon_ignores_a_package_under_analysis_md(self):
        ws = Path(tempfile.mkdtemp(prefix="test-colcon-"))
        self.addCleanup(shutil.rmtree, ws, True)
        manifest = ('<package format="3"><name>pkg</name><version>0.0.0</version><description>d</description>'
                    '<maintainer email="a@b.invalid">a</maintainer><license>Apache-2.0</license>'
                    '<export><build_type>ament_cmake</build_type></export></package>\n')
        paths = re.search(r"colcon build --base-paths (\S+)", verify.build_command_for("pkg"))
        args = ["--base-paths", paths.group(1)] if paths else []
        for name, text in (("package.xml", manifest), ("CMakeLists.txt", "project(pkg NONE)\n"),
                           ("colcon.pkg", '{"name": "pkg", "type": "cmake"}\n')):
            with self.subTest(file=name):
                root = ws / name
                for directory, filename, content in (("src/pkg", "package.xml", manifest),
                                                     ("ANALYSIS.md", name, text)):
                    (root / directory).mkdir(parents=True)
                    (root / directory / filename).write_text(content, encoding="utf-8")
                listed = subprocess.run(["colcon", "list", "--paths-only"] + args, cwd=root, check=True,
                                        capture_output=True, text=True, timeout=60,
                                        env=dict(os.environ, COLCON_LOG_PATH=os.devnull))
                self.assertEqual(listed.stdout.split(), ["src/pkg"])


if __name__ == "__main__":
    unittest.main()
