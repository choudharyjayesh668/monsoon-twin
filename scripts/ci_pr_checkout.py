"""Validate a PR snapshot with the reviewed CI/test harness, without editing it."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def prepare(number):
    if not number.isdecimal() or int(number) < 1:
        raise ValueError("source_pr must be a positive PR number")
    root = Path.cwd()
    with tempfile.TemporaryDirectory(dir=os.environ.get("RUNNER_TEMP")) as directory:
        saved = Path(directory)
        shutil.copytree(root / "scripts", saved / "scripts")
        shutil.copyfile(root / "requirements-ci.txt", saved / "requirements-ci.txt")
        subprocess.run(["git", "fetch", "--no-tags", "--filter=blob:none", "origin",
                        f"refs/pull/{int(number)}/merge"], check=True)
        subprocess.run(["git", "checkout", "--detach", "FETCH_HEAD"], check=True)
        patch = saved / "scripts/portable-tests.patch"
        applicable = subprocess.run(["git", "apply", "--check", str(patch)],
                                    capture_output=True).returncode == 0
        if applicable:
            subprocess.run(["git", "apply", str(patch)], check=True)
        else:
            # A PR already carrying this exact split needs no second application.
            subprocess.run(["git", "apply", "--reverse", "--check", str(patch)], check=True)
        shutil.copytree(saved / "scripts", root / "scripts", dirs_exist_ok=True)
        shutil.copyfile(saved / "requirements-ci.txt", root / "requirements-ci.txt")
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    print(f"Validating PR #{int(number)} merge snapshot {sha}; canonical CI harness applied.")


if __name__ == "__main__":
    prepare(os.environ["SOURCE_PR"])
