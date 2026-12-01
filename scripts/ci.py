"""The same fail-closed entry points for local hooks and GitHub Actions."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / ".ci-results"


def command(args, budget):
    started = time.monotonic()
    process = subprocess.Popen(args, cwd=ROOT, start_new_session=True)
    try:
        code = process.wait(timeout=budget)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        code = 1
        print(f"FAIL: command exceeded {budget}s: {args[0]}", flush=True)
    seconds = time.monotonic() - started
    return {"command": args, "seconds": seconds,
            "code": code if seconds < budget else 1, "budget": budget}


def checks():
    # Keep each result: a syntax failure must not suppress the other checks.
    commands = [
        ([sys.executable, "-m", "unittest", "discover", "-s", "scripts", "-p", "test_*.py"], 5),
        ([sys.executable, __file__, "syntax"], 5),
        ([sys.executable, __file__, "whitespace"], 1),
    ]
    with ThreadPoolExecutor(max_workers=len(commands)) as pool:
        results = list(pool.map(lambda pair: command(*pair), commands))
    for result in results:
        print(json.dumps(result), flush=True)
    return int(any(result["code"] for result in results))


def run(mode, budget=None):
    if mode == "checks":
        return checks()
    if budget is None:
        budget = 60 if mode == "build" else 30
    args = ([sys.executable, __file__, f"_{mode}"] if mode in ("full", "portable") else
            ["docker", "buildx", "build", "--load", "--tag", "monsoon-twin-ci", "."])
    result = command(args, budget)
    (ARTIFACTS / f"{mode}.json").write_text(json.dumps(result) + "\n")
    return result["code"]


def suite_files(suite):
    all_files = {str(p.relative_to(ROOT)) for p in (ROOT / "tests").rglob("test_*.py")}
    external = {path for path in all_files if path.startswith("tests/organizer/")}
    return sorted(all_files - external if suite == "portable" else all_files)


def full(suite="full"):
    missing = []
    if sys.version_info[:2] != (3, 12):
        missing.append("Python 3.12 (use the provisioned CI environment)")
    for module in ("numpy", "torch", "mlx", "xarray", "netCDF4", "fastapi",
                   "uvicorn", "httpx", "pytest") + (("monsoon_r1",) if suite == "full" else ()):
        if importlib.util.find_spec(module) is None:
            missing.append(module)
    data = ROOT.parent / "yug-monsoon-kit-main/release/india_climate_train.nc"
    if suite == "full" and not data.is_file():
        missing.append("organisers' india_climate_train.nc at the documented sibling path")
    if missing:
        print(f"FAIL: {suite} suite prerequisites missing:\n- " + "\n- ".join(missing))
        return 1
    import pytest
    from ci_pytest import Evidence
    files = suite_files(suite)
    print(f"CI suite: {suite}; files: {files}", flush=True)
    if suite == "portable":
        print("Organiser comparisons are not part of portable feedback; retained for full validation.", flush=True)
    return int(pytest.main([*files, "--strict-config", "--strict-markers",
                            "--durations=0", f"--junitxml={ARTIFACTS / (suite + '-junit.xml')}"],
                           plugins=[Evidence(ARTIFACTS / (suite + '-tests.json'), files, suite)]))


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("mode", choices=("checks", "syntax", "whitespace", "full", "portable", "build", "all", "pr", "_full", "_portable"))
    args = parser.parse_args()
    os.chdir(ROOT)
    ARTIFACTS.mkdir(exist_ok=True)
    if args.mode == "whitespace":
        failed = False
        # Inspect committed contents too: git diff is empty on an Actions checkout.
        paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).split(b"\0")
        for name in filter(None, paths):
            path = ROOT / os.fsdecode(name)
            try:
                content = path.read_text()
            except (UnicodeError, FileNotFoundError):
                continue
            for number, line in enumerate(content.splitlines(), 1):
                # Unified diffs encode an unchanged empty line as one space.
                if path.suffix == ".patch" and line == " ":
                    continue
                # Markdown's two-space hard break is meaningful formatting.
                trailing = line[len(line.rstrip(" \t")):]
                if trailing and not (path.suffix == ".md" and trailing == "  "):
                    print(f"{path.relative_to(ROOT)}:{number}: trailing whitespace")
                    failed = True
        return int(failed)
    if args.mode == "syntax":
        failed = False
        paths = list(ROOT.glob("*.py"))
        for directory in ("demo", "tests", "scripts"):
            paths.extend((ROOT / directory).rglob("*.py"))
        for path in sorted(paths):
            try:
                compile(path.read_bytes(), str(path.relative_to(ROOT)), "exec")
            except SyntaxError as error:
                print(error)
                failed = True
        return int(failed)
    if args.mode in ("_full", "_portable"):
        return full(args.mode[1:])
    if args.mode not in ("all", "pr"):
        return run(args.mode)
    test_mode = "portable" if args.mode == "pr" else "full"
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(lambda mode: run(mode, 9), ("checks", test_mode, "build")))
    return int(any(results))


if __name__ == "__main__":
    raise SystemExit(main())
