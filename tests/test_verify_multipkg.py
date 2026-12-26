import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bench import verify


def package(root, name):
    directory = root / "src" / name
    directory.mkdir(parents=True)
    (directory / "package.xml").write_text(f"<package><name>{name}</name></package>")
    return directory


class MultiPackageTests(unittest.TestCase):
    def test_topological_build_and_selected_tests(self):
        command = verify.build_command_for("controller", ["adapter", "messages"])
        self.assertIn("--packages-up-to controller adapter messages", command)
        self.assertIn("colcon test --packages-select controller adapter messages", command)
        self.assertIn("source install/setup.bash", command)

    def test_copy_routing_clean_build_and_unchanged_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            package(workspace, "a")
            package(workspace, "b")
            (workspace / "build").mkdir()
            (workspace / "build" / "stale.xml").write_text("stale")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            before = verify.sha256_tree(workspace)
            copy = verify.prepare_workspace(workspace, "a", None, ["b"], [("b", grader)])
            self.assertEqual((copy / "src/b/test/grade.cpp").read_bytes(), grader.read_bytes())
            self.assertFalse((copy / "src/a/test/grade.cpp").exists())
            self.assertFalse((copy / "build").exists())
            self.assertEqual(verify.sha256_tree(workspace), before)

    def test_invalid_selection_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            grader = root / "grader.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            for extras, graders in ((["../b"], []), (["a"], []), (["missing"], []),
                                    ([], [("b", grader)])):
                with self.subTest(extras=extras, graders=graders), self.assertRaises((verify.UsageError, verify.InfraError)):
                    verify.prepare_workspace(workspace, "a", None, extras, graders)
            link = root / "link.cpp"
            link.symlink_to(grader)
            with self.assertRaises(verify.UsageError):
                verify.prepare_workspace(workspace, "a", None, [], [("a", link)])
            malformed = root / "grader.xml"
            malformed.write_text("<testsuite")
            with self.assertRaises(verify.InfraError):
                verify.prepare_workspace(workspace, "a", None, [], [("a", malformed)])

    def test_cli_grader_identity_and_package_scoped_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "out.json"
            argv = ["--image", "test", "--workspace", str(workspace), "--package", "a",
                    "--extra-package", "b", "--grader-test", "b:" + str(grader), "--out", str(out)]
            def container(args, timeout):
                source = next(arg.split("source=", 1)[1].split(",target=")[0]
                              for arg in args if arg.startswith("type=bind,source="))
                for name in ("a", "b"):
                    path = Path(source) / "build" / name / "test_results/test_hidden.gtest.xml"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text('<testsuite><testcase classname="Hidden" name="Exact"/></testsuite>')
                return mock.Mock(returncode=0, stdout=b"ok", stderr=b"")
            with mock.patch.object(verify, "run_in_docker", side_effect=container):
                self.assertEqual(verify.main(argv), 0)
            record = json.loads(out.read_text())
            self.assertEqual(record["packages"], ["a", "b"])
            self.assertEqual(record["counts"]["total"], 2)
            self.assertEqual(len(record["grader_inputs"][0]["sha256"]), 64)
            self.assertEqual(record["grader_inputs"][0]["package"], "b")
            self.assertEqual({item["package"] for item in record["tests"]}, {"a", "b"})

    def test_wrong_package_cannot_satisfy_grader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "out.json"
            result = dict(exit_code=0, stdout="ok", stderr="", timed_out=False,
                          tests=[dict(package="a", suite="Hidden", name="Exact", status="pass")])
            with mock.patch.object(verify, "run_verification", return_value=result):
                code = verify.main(["--image", "test", "--workspace", str(workspace), "--package", "a",
                                    "--extra-package", "b", "--grader-test", "b:" + str(grader),
                                    "--out", str(out)])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.read_text())["status"], "invalid_submission")

    def test_grader_skip_in_one_package_is_not_hidden_by_another_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "out.json"
            base = ["--image", "test", "--workspace", str(workspace), "--package", "a",
                    "--extra-package", "b", "--out", str(out)]
            graders = ["--grader-test", "a:" + str(grader), "--grader-test", "b:" + str(grader)]
            for skipped, argv, expected in (
                    ("b", graders, "b:Hidden.Exact"),
                    ("a", graders, "a:Hidden.Exact"),
                    ("b", ["--require-suite", "Hidden", "--require-suite", "b:Hidden"], "b:Hidden")):
                result = dict(exit_code=0, stdout="ok", stderr="", timed_out=False,
                              tests=[dict(package=name, suite="Hidden", name="Exact",
                                          status="skip" if name == skipped else "pass")
                                     for name in ("a", "b")])
                with self.subTest(skipped=skipped, argv=argv), \
                        mock.patch.object(verify, "run_verification", return_value=result):
                    self.assertEqual(verify.main(base + argv), 1)
                    record = json.loads(out.read_text())
                    self.assertEqual(record["status"], "invalid_submission")
                    self.assertEqual(record["note"], "required grader tests were skipped: " + expected)

    def test_grader_digest_covers_every_copied_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("build", "install", "log", ".git"):
                path = root / name / "grade.cpp"
                path.parent.mkdir()
                path.write_text("TEST(Hidden, First) {}")
                before = verify.grader_input_digest(root)
                path.write_text("TEST(Hidden, Changed) {}")
                self.assertNotEqual(before, verify.grader_input_digest(root))

    def test_grader_duplicate_destinations_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "workspace"
            package(workspace, "a")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            with self.assertRaises(verify.UsageError):
                verify.prepare_workspace(workspace, "a", None, [], [("a", grader), ("a", grader)])

    def test_result_root_and_ancestor_symlinks_cannot_forge_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            results = root / "real" / "test_results"
            results.mkdir(parents=True)
            (results / "a.xml").write_text('<testsuite><testcase classname="Hidden" name="Exact"/></testsuite>')
            alias = root / "alias"
            alias.symlink_to(root / "real", target_is_directory=True)
            self.assertEqual(verify.collect_tests(alias / "test_results"), [])
            direct = root / "direct"
            direct.symlink_to(results, target_is_directory=True)
            self.assertEqual(verify.collect_tests(direct), [])

    def test_primary_suite_cannot_be_satisfied_by_extra_package(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            workspace=root/"ws"
            package(workspace,"a")
            package(workspace,"b")
            out=root/"result.json"
            result=dict(exit_code=0,stdout="ok",stderr="",timed_out=False,
                        tests=[dict(package="b",suite="Hidden",name="Exact",status="pass")])
            base=["--image","test","--workspace",str(workspace),"--package","a",
                  "--extra-package","b","--out",str(out)]
            with mock.patch.object(verify,"run_verification",return_value=result):
                self.assertEqual(verify.main(base+["--require-suite","Hidden"]),1)
                self.assertEqual(verify.main(base+["--require-suite","b:Hidden"]),0)

    def test_timeout_requires_all_selected_packages_built(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            workspace=root/"ws"
            package(workspace,"a")
            package(workspace,"b")
            out=root/"result.json"
            base=["--image","test","--workspace",str(workspace),"--package","a",
                  "--extra-package","b","--out",str(out)]
            for output,status in (("Finished <<< a", "infra_error"),
                                  ("Finished <<< a\nFinished <<< b", "task_fail")):
                with self.subTest(output=output), mock.patch.object(verify,"run_verification",return_value=dict(
                        exit_code=None,stdout=output,stderr="",tests=[],timed_out=True)):
                    verify.main(base)
                    self.assertEqual(json.loads(out.read_text())["status"],status)

    def test_invalid_utf8_grader_writes_structured_usage_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            workspace=root/"ws"
            package(workspace,"a")
            grader=root/"grader.cpp"
            grader.write_bytes(bytes([255]))
            out=root/"result.json"
            with mock.patch.object(verify,"run_in_docker") as docker:
                self.assertEqual(verify.main(["--image","test","--workspace",str(workspace),
                    "--package","a","--grader-test",str(grader),"--out",str(out)]),2)
                docker.assert_not_called()
            self.assertEqual(json.loads(out.read_text())["status"],"infra_error")

    def test_grader_oserrors_write_structured_infra_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            tests = root / "tests"
            tests.mkdir()
            grader = tests / "grader.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "result.json"
            base = ["--image", "test", "--workspace", str(workspace),
                    "--package", "a", "--out", str(out)]
            scenarios = [
                ("workspace copy", "copytree", []),
                ("read", "read_bytes", ["--grader-test", str(grader)]),
                ("grader copy", "copy2", ["--grader-test", str(grader)]),
                ("tests copy", "copy2", ["--tests", str(tests)]),
            ]
            original_copy = verify.shutil.copy2
            for label, operation, options in scenarios:
                def copy(source, destination, **kwargs):
                    if Path(source) == grader:
                        raise OSError("simulated copy failure")
                    return original_copy(source, destination, **kwargs)
                patch = (mock.patch.object(Path, "read_bytes", side_effect=PermissionError("unreadable"))
                         if operation == "read_bytes" else
                         mock.patch.object(verify.shutil, "copytree", side_effect=OSError("copy failed"))
                         if operation == "copytree" else
                         mock.patch.object(verify.shutil, "copy2", side_effect=copy))
                with self.subTest(label=label), patch, mock.patch.object(verify, "run_in_docker") as docker:
                    self.assertEqual(verify.main(base + options), 3)
                    docker.assert_not_called()
                    record = json.loads(out.read_text())
                    self.assertEqual(record["status"], "infra_error")
                    self.assertEqual(record["phase"], "infra")
                    self.assertIn("could not be", record["note"])

    def test_tests_ancestor_symlink_writes_structured_usage_record(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            tests = root / "real" / "tests"
            tests.mkdir(parents=True)
            (tests / "grader.cpp").write_text("TEST(Hidden, Exact) {}")
            alias = root / "alias"
            alias.symlink_to(root / "real", target_is_directory=True)
            out = root / "result.json"
            with mock.patch.object(verify, "run_in_docker") as docker:
                self.assertEqual(verify.main(["--image", "test", "--workspace", str(workspace),
                    "--package", "a", "--tests", str(alias / "tests"), "--out", str(out)]), 2)
                docker.assert_not_called()
            record = json.loads(out.read_text())
            self.assertEqual(record["status"], "infra_error")
            self.assertIn("symlink", record["note"])

    def test_unreadable_tests_write_structured_record_in_all_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            tests = root / "tests"
            tests.mkdir()
            grader = tests / "grader.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "result.json"
            base = ["--image", "test", "--workspace", str(workspace),
                    "--package", "a", "--out", str(out)]
            original_open = Path.open
            def unreadable(path, *args, **kwargs):
                if path == grader:
                    raise PermissionError("simulated unreadable grader")
                return original_open(path, *args, **kwargs)
            for options in ([], ["--extra-package", "b"],
                            ["--grader-test", str(grader)],
                            ["--extra-package", "b", "--grader-test", "b:" + str(grader)]):
                with self.subTest(options=options), mock.patch.object(Path, "open", unreadable), \
                        mock.patch.object(verify, "run_in_docker", return_value=mock.Mock(
                            returncode=0, stdout=b"ok", stderr=b"")) as docker:
                    self.assertEqual(verify.main(base + ["--tests", str(tests)] + options), 3)
                    if options:
                        docker.assert_not_called()
                    record = json.loads(out.read_text())
                    self.assertEqual(record["status"], "infra_error")
                    self.assertEqual(record["phase"], "infra")
                    self.assertIsNone(record["tests_sha256"])
                    self.assertIn("tests_sha256", record["note"])

    def test_record_generation_hash_failure_overrides_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            tests = root / "tests"
            tests.mkdir()
            out = root / "result.json"
            original_hash = verify.sha256_tree
            def unreadable(path):
                if path == tests:
                    raise PermissionError("unreadable tests")
                return original_hash(path)
            result = dict(exit_code=0, stdout="ok", stderr="", timed_out=False,
                          tests=[dict(suite="Visible", name="Exact", status="pass")])
            for options in ([], ["--grader-test", str(tests)]):
                with self.subTest(options=options), \
                        mock.patch.object(verify, "sha256_tree", side_effect=unreadable), \
                        mock.patch.object(verify, "run_verification", return_value=result):
                    self.assertEqual(verify.main(["--image", "test", "--workspace", str(workspace),
                        "--package", "a", "--tests", str(tests), "--out", str(out)] + options), 3)
                    record = json.loads(out.read_text())
                    self.assertIsNone(record["tests_sha256"])
                    self.assertEqual(record["status"], "infra_error")

    def test_early_errors_return_infra_code_when_record_hashing_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            out = root / "result.json"
            for error in (verify.UsageError("bad options"),
                          verify.InvalidSubmissionError("bad submission")):
                with self.subTest(error=type(error).__name__), \
                        mock.patch.object(verify, "sha256_tree", side_effect=PermissionError("unreadable")), \
                        mock.patch.object(verify, "run_verification", side_effect=error):
                    self.assertEqual(verify.main(["--image", "test", "--workspace", str(workspace),
                        "--package", "a", "--out", str(out)]), 3)
                    self.assertEqual(json.loads(out.read_text())["status"], "infra_error")

    def test_unreadable_directory_enumeration_records_infra_in_all_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            tests = root / "tests"
            (tests / "nested").mkdir(parents=True)
            (tests / "nested/grade.cpp").write_text("TEST(Hidden, Exact) {}")
            out = root / "result.json"
            base = ["--image", "test", "--workspace", str(workspace),
                    "--package", "a", "--out", str(out)]
            original = Path.rglob
            original_scandir = verify.os.scandir
            def unreadable(path, *args, **kwargs):
                if path == tests:
                    raise PermissionError("unreadable nested directory")
                return original(path, *args, **kwargs)
            def scandir(path):
                if Path(path) == tests / "nested":
                    raise PermissionError("unreadable nested directory")
                return original_scandir(path)
            for operation, failure in (("rglob", unreadable), ("scandir", scandir)):
                for options in (["--tests", str(tests)],
                                ["--tests", str(tests), "--extra-package", "b"],
                                ["--grader-test", str(tests)],
                                ["--extra-package", "b", "--grader-test", "b:" + str(tests)]):
                    patch = (mock.patch.object(Path, operation, failure) if operation == "rglob"
                             else mock.patch.object(verify.os, operation, failure))
                    with self.subTest(operation=operation, options=options), patch, \
                            mock.patch.object(verify, "run_in_docker") as docker:
                        self.assertEqual(verify.main(base + options), 3)
                        docker.assert_not_called()
                        record = json.loads(out.read_text())
                        self.assertEqual(record["status"], "infra_error")
                        self.assertEqual(record["phase"], "infra")
                        self.assertTrue(record["hash_errors"])
                        if "--tests" in options:
                            self.assertIsNone(record["tests_sha256"])
                        else:
                            self.assertIsNone(record["grader_inputs"][0]["sha256"])

    def test_record_write_failure_falls_back_to_stdout(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package(root / "ws", "a")
            blocked = root / "blocked"
            blocked.write_text("file instead of directory")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), mock.patch.object(
                    verify, "run_verification", side_effect=verify.UsageError("bad input")):
                code = verify.main(["--image", "test", "--workspace", str(root / "ws"),
                                    "--package", "a", "--out", str(blocked / "out.json")])
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(output.getvalue())["status"], "infra_error")

    def test_extra_package_build_failure_stays_build_phase(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "result.json"
            argv = ["--image", "test", "--workspace", str(workspace), "--package", "a",
                    "--extra-package", "b", "--grader-test", "b:" + str(grader), "--out", str(out)]
            result = dict(exit_code=1, stdout="Finished <<< a\nCMake Error in b\nFailed <<< b", stderr="",
                          tests=[], timed_out=False)
            with mock.patch.object(verify, "run_verification", return_value=result):
                self.assertEqual(verify.main(argv), 1)
            record = json.loads(out.read_text())
            self.assertEqual(record["status"], "task_fail")
            self.assertEqual(record["phase"], "build")

    def test_extra_packages_all_built_without_tests_still_checks_grader(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workspace = root / "ws"
            package(workspace, "a")
            package(workspace, "b")
            grader = root / "grade.cpp"
            grader.write_text("TEST(Hidden, Exact) {}")
            out = root / "result.json"
            argv = ["--image", "test", "--workspace", str(workspace), "--package", "a",
                    "--extra-package", "b", "--grader-test", "b:" + str(grader), "--out", str(out)]
            result = dict(exit_code=0, stdout="Finished <<< a\nFinished <<< b", stderr="",
                          tests=[], timed_out=False)
            with mock.patch.object(verify, "run_verification", return_value=result):
                self.assertEqual(verify.main(argv), 1)
            self.assertEqual(json.loads(out.read_text())["status"], "invalid_submission")
