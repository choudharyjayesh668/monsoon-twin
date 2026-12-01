import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ci import command, run, suite_files
from ci_pytest import Evidence


class SafetyTests(unittest.TestCase):
    def test_only_ci_build_gets_the_approved_minute(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("ci.ARTIFACTS", Path(directory)), patch("ci.command", return_value={"code": 0}) as execute:
                run("build")
                self.assertEqual(execute.call_args.args[1], 60)
                run("portable")
                self.assertEqual(execute.call_args.args[1], 30)
                run("build", 9)
                self.assertEqual(execute.call_args.args[1], 9)

    def evidence(self, reports=(), skipped=False, files=None):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        plugin = Evidence(Path(temporary.name) / "tests.json")
        plugin.collected = ["tests/test_example.py::test_ok"]
        for when, outcome in reports:
            plugin.pytest_runtest_logreport(SimpleNamespace(
                nodeid=plugin.collected[0], when=when, duration=0.01,
                skipped=outcome == "skipped"))
        if skipped:
            plugin.pytest_collectreport(SimpleNamespace(
                skipped=True, failed=False, nodeid="tests/test_other.py"))
        session = SimpleNamespace(exitstatus=0)
        with patch.object(Path, "rglob", return_value=files or [Path("tests/test_example.py")]):
            with contextlib.redirect_stdout(io.StringIO()):
                plugin.pytest_sessionfinish(session, 0)
        return session.exitstatus, plugin

    def test_completed_suite_passes(self):
        self.assertEqual(self.evidence([("call", "passed")])[0], 0)

    def test_skip_and_missing_execution_cannot_be_green(self):
        for reports, skipped in (([], False), ([("call", "skipped")], False),
                                 ([("call", "passed")], True)):
            with self.subTest(reports=reports, skipped=skipped):
                self.assertEqual(self.evidence(reports, skipped)[0], 1)

    def test_omitted_file_cannot_be_green(self):
        self.assertEqual(self.evidence([("call", "passed")], files=[
            Path("tests/test_example.py"), Path("tests/test_new.py")])[0], 1)

    def test_failures_preserve_nonzero_exit(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(command([sys.executable, "-c", "raise SystemExit(7)"], 1)["code"], 7)

    def test_budget_kills_command_and_fails(self):
        with contextlib.redirect_stdout(io.StringIO()):
            result = command([sys.executable, "-c", "import time; time.sleep(5)"], 0.05)
        self.assertEqual(result["code"], 1)
        self.assertLess(result["seconds"], 1)

    def test_file_budget_fails(self):
        code, plugin = self.evidence([("call", "passed")])
        self.assertEqual(code, 0)
        plugin.files["tests/test_example.py"] = 20
        session = SimpleNamespace(exitstatus=0)
        with patch.object(Path, "rglob", return_value=[Path("tests/test_example.py")]):
            with contextlib.redirect_stdout(io.StringIO()):
                plugin.pytest_sessionfinish(session, 0)
        self.assertEqual(session.exitstatus, 1)

    def test_portable_inventory_keeps_every_non_organiser_file(self):
        root = Path(__file__).resolve().parents[1]
        fixture = [root / "tests/test_core.py", root / "tests/test_new.py",
                   root / "tests/organizer/test_contract.py"]
        with patch.object(Path, "rglob", return_value=fixture):
            portable = set(suite_files("portable"))
            full = set(suite_files("full"))
        self.assertEqual(portable, {"tests/test_core.py", "tests/test_new.py"})
        self.assertEqual(full - portable, {"tests/organizer/test_contract.py"})

    def test_portable_evidence_still_rejects_incomplete_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            plugin = Evidence(Path(directory) / "tests.json",
                              ["tests/test_core.py"], "portable")
            plugin.collected = ["tests/test_core.py::test_one", "tests/test_core.py::test_two"]
            plugin.executed = ["tests/test_core.py::test_one"]
            session = SimpleNamespace(exitstatus=0)
            with contextlib.redirect_stdout(io.StringIO()):
                plugin.pytest_sessionfinish(session, 0)
            self.assertEqual(session.exitstatus, 1)

    def test_patch_context_space_is_syntax_but_source_whitespace_still_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "scripts").mkdir()
            shutil.copyfile(Path(__file__).with_name("ci.py"), root / "scripts/ci.py")
            (root / "change.patch").write_text("--- a/file.py\n+++ b/file.py\n@@ -1 +1 @@\n \n")
            env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            subprocess.run(["git", "init", "--quiet"], cwd=root, env=env, check=True)
            subprocess.run(["git", "add", "change.patch"], cwd=root, env=env, check=True)
            check = [sys.executable, "scripts/ci.py", "whitespace"]
            self.assertEqual(subprocess.run(check, cwd=root, env=env, capture_output=True).returncode, 0)
            (root / "bad.py").write_text("value = 1 \n")
            subprocess.run(["git", "add", "bad.py"], cwd=root, env=env, check=True)
            self.assertEqual(subprocess.run(check, cwd=root, env=env, capture_output=True).returncode, 1)


if __name__ == "__main__":
    unittest.main()
