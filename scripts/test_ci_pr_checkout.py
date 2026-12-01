import contextlib
import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from ci_pr_checkout import prepare


class CheckoutTests(unittest.TestCase):
    def test_rejects_invalid_pr_before_touching_git_or_files(self):
        for number in ("", "0", "-1", "1; echo unsafe", "1/merge", "1.5"):
            with self.subTest(number=number), patch("ci_pr_checkout.subprocess.run") as run:
                with self.assertRaises(ValueError):
                    prepare(number)
                run.assert_not_called()

    def test_real_overlay_preserves_candidate_changes_and_handles_existing_split(self):
        source = Path(__file__).resolve().parents[1]
        real_run = subprocess.run
        git_env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        for already_split in (False, True):
            with self.subTest(already_split=already_split), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for file in (source / "tests").rglob("*.py"):
                    target = root / file.relative_to(source)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(file, target)
                (root / "scripts").mkdir()
                shutil.copyfile(source / "scripts/portable-tests.patch", root / "scripts/portable-tests.patch")
                (root / "scripts/marker.txt").write_text("reviewed harness\n")
                (root / "requirements-ci.txt").write_text("reviewed pins\n")
                (root / "model.py").write_text("weather = 'baseline'\n")

                def git(*args):
                    return subprocess.check_output(["git", "-C", str(root), *args],
                                                   text=True, stderr=subprocess.STDOUT,
                                                   env=git_env).strip()

                def commit(message):
                    git("add", "--all")
                    git("-c", "user.name=CI fixture", "-c", "user.email=ci@example.invalid",
                        "commit", "--quiet", "-m", message)
                    return git("rev-parse", "HEAD")

                git("init", "--quiet")
                split = commit("portable split")
                git("apply", "--reverse", "scripts/portable-tests.patch")
                baseline = commit("original tests")
                if already_split:
                    git("checkout", "--quiet", "--detach", split)
                (root / "model.py").write_text("weather = 'candidate'\n")
                with (root / "tests/test_serve.py").open("a") as file:
                    file.write("\n\ndef test_candidate_added_case():\n    assert True\n")
                (root / "scripts/marker.txt").write_text("candidate harness\n")
                candidate = commit("candidate change")
                git("checkout", "--quiet", "--detach", baseline)

                def run(args, **kwargs):
                    if args[:2] == ["git", "fetch"]:
                        self.assertEqual(args[-1], "refs/pull/17/merge")
                        (root / ".git/FETCH_HEAD").write_text(candidate + "\n")
                        return subprocess.CompletedProcess(args, 0)
                    if not kwargs.get("capture_output"):
                        kwargs.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    kwargs["env"] = git_env
                    return real_run(args, **kwargs)

                old_directory = Path.cwd()
                try:
                    os.chdir(root)
                    with patch("ci_pr_checkout.subprocess.run", side_effect=run):
                        with contextlib.redirect_stdout(io.StringIO()):
                            prepare("17")
                finally:
                    os.chdir(old_directory)

                self.assertEqual(git("rev-parse", "HEAD"), candidate)
                self.assertEqual((root / "model.py").read_text(), "weather = 'candidate'\n")
                self.assertIn("test_candidate_added_case", (root / "tests/test_serve.py").read_text())
                self.assertTrue((root / "tests/organizer/test_calendar.py").is_file())
                self.assertTrue((root / "tests/organizer/test_evaluate.py").is_file())
                self.assertFalse((root / "tests/test_evaluate.py").exists())
                self.assertEqual((root / "scripts/marker.txt").read_text(), "reviewed harness\n")
                self.assertEqual((root / "requirements-ci.txt").read_text(), "reviewed pins\n")


if __name__ == "__main__":
    unittest.main()
