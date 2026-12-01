"""Check setup/work envelope; upload and runner post-actions are audited later."""

import argparse
import json
from pathlib import Path
import time


def main():
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument("phase", choices=("setup", "work", "build-work"))
    parser.add_argument("started", type=Path)
    args = parser.parse_args()
    seconds = time.time() - float(args.started.read_text())
    budget = {"setup": 15, "work": 35, "build-work": 75}[args.phase]
    result = {"phase": args.phase, "seconds": seconds, "budget": budget}
    print(json.dumps(result))
    output = Path(".ci-results")
    output.mkdir(exist_ok=True)
    (output / f"{args.phase}.json").write_text(json.dumps(result) + "\n")
    return int(seconds < 0 or seconds >= budget)


if __name__ == "__main__":
    raise SystemExit(main())
