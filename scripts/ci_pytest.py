"""Full-suite evidence: random file order, no skipped or unexecuted cases."""

import json
import os
from pathlib import Path
import random
import secrets
import time


class Evidence:
    def __init__(self, output, expected_files=None, suite="full"):
        self.output = Path(output)
        self.expected_files = expected_files
        self.suite = suite
        self.seed = int(os.environ.get("CI_TEST_SEED", secrets.randbits(32)))
        self.collected = []
        self.executed = []
        self.files = {}
        self.incomplete = []
        self.started = time.monotonic()

    def pytest_collection_modifyitems(self, items):
        groups = {}
        for item in items:
            groups.setdefault(item.nodeid.split("::")[0], []).append(item)
        paths = list(groups)
        random.Random(self.seed).shuffle(paths)
        items[:] = [item for path in paths for item in groups[path]]
        self.collected = [item.nodeid for item in items]
        print(f"\nCI file-order seed: {self.seed}")

    def pytest_deselected(self, items):
        self.incomplete.extend(item.nodeid for item in items)

    def pytest_collectreport(self, report):
        if report.skipped or report.failed:
            self.incomplete.append(report.nodeid)

    def pytest_runtest_logreport(self, report):
        path = report.nodeid.split("::")[0]
        self.files[path] = self.files.get(path, 0) + report.duration
        if report.when == "call":
            self.executed.append(report.nodeid)
        if report.skipped or hasattr(report, "wasxfail"):
            self.incomplete.append(report.nodeid)

    def pytest_sessionfinish(self, session, exitstatus):
        expected_files = (set(self.expected_files) if self.expected_files is not None else
                          {str(p) for p in Path("tests").rglob("test_*.py")})
        actual_files = {node.split("::")[0] for node in self.collected}
        complete = (bool(self.collected) and not self.incomplete
                    and sorted(self.collected) == sorted(self.executed)
                    and expected_files == actual_files)
        slow_files = {p: t for p, t in self.files.items() if t >= 20}
        self.output.parent.mkdir(parents=True, exist_ok=True)
        self.output.write_text(json.dumps({
            "suite": self.suite, "expected_files": sorted(expected_files),
            "seed": self.seed, "collected": self.collected,
            "executed": self.executed, "incomplete": self.incomplete,
            "file_seconds": self.files, "files_over_budget": slow_files,
            "complete": complete, "exitstatus": int(exitstatus),
            "seconds": time.monotonic() - self.started,
        }, indent=2) + "\n")
        if not complete or slow_files:
            print("\nCI failed: incomplete suite or test file reached 20 seconds.")
            session.exitstatus = 1
