"""Audit Actions timings without guessing where uninstrumented jobs did work."""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
import math
from pathlib import Path
import subprocess


def api(path):
    result = subprocess.run(
        ["gh", "api", path], capture_output=True, text=True, check=False
    )
    if result.returncode:
        raise RuntimeError("GitHub read failed; check gh authentication and repository access")
    return json.loads(result.stdout)


def pages(path, key, limit=None, request=api):
    rows = []
    page = 1
    separator = "&" if "?" in path else "?"
    while True:
        batch = request(f"{path}{separator}per_page=100&page={page}")[key]
        rows.extend(batch)
        if len(batch) < 100 or (limit is not None and len(rows) >= limit):
            return rows if limit is None else rows[:limit]
        page += 1


def fetch(repo, limit=150, request=api):
    base = f"repos/{repo}/actions/runs"
    runs = pages(base, "workflow_runs", limit, request)
    jobs = []
    for run in runs:
        for job in pages(f"{base}/{run['id']}/jobs?filter=all", "jobs", request=request):
            jobs.append({"run_id": run["id"], "job": job})
    return {"repository": repo, "runs": runs, "jobs": jobs}


def seconds(start, end):
    if not start or not end:
        return None
    elapsed = (datetime.fromisoformat(end.replace("Z", "+00:00")) -
               datetime.fromisoformat(start.replace("Z", "+00:00"))).total_seconds()
    return elapsed if elapsed >= 0 else None


def distribution(values):
    values = sorted(value for value in values if value is not None)
    return {
        "samples": len(values),
        "p50_s": values[math.ceil(len(values) * .50) - 1] if values else None,
        "p95_s": values[math.ceil(len(values) * .95) - 1] if values else None,
    }


def summarize(raw):
    runs = {run["id"]: run for run in raw["runs"]}
    grouped = defaultdict(list)
    for entry in raw["jobs"]:
        job = entry["job"]
        run = runs[entry["run_id"]]
        grouped[(run.get("name", "unknown"), run.get("event", "unknown"), job["name"])].append((run, job))
    jobs = []
    for (workflow, event, name), entries in sorted(grouped.items()):
        phases = {name: [] for name in ("waiting", "setup", "running", "teardown")}
        waiting_sources = Counter()
        conclusions = Counter()
        for run, job in entries:
            conclusions[job.get("conclusion") or job.get("status", "unknown")] += 1
            if job.get("created_at"):
                created = job["created_at"]
                waiting_sources["job_created_at"] += 1
            else:
                created = run.get("created_at")
                waiting_sources["run_start_upper_bound_includes_dependencies"] += 1
            phases["waiting"].append(seconds(created, job.get("started_at")))
            work = [step for step in job.get("steps", [])
                    if step["name"].startswith("Run:") and step.get("started_at")
                    and step.get("completed_at") and step.get("conclusion") != "skipped"]
            if not work:
                continue
            first = min(step["started_at"] for step in work)
            last = max(step["completed_at"] for step in work)
            phases["setup"].append(seconds(job.get("started_at"), first))
            phases["running"].append(seconds(first, last))
            phases["teardown"].append(seconds(last, job.get("completed_at")))
        jobs.append({
            "workflow": workflow, "event": event, "job": name, "attempts": len(entries),
            "conclusions": dict(conclusions), "waiting_sources": dict(waiting_sources),
            "phases": {phase: dict(distribution(values), missing=len(entries) -
                      sum(value is not None for value in values))
                       for phase, values in phases.items()},
        })
    completed = [run for run in runs.values() if run.get("status") == "completed"]
    return {
        "runs": len(runs), "job_attempts": len(raw["jobs"]),
        "run_conclusions": dict(Counter(run.get("conclusion") or run.get("status", "unknown")
                                        for run in runs.values())),
        "workflow_e2e_upper_bound": distribution(
            seconds(run.get("created_at"), run.get("updated_at")) for run in completed
        ),
        "pr_e2e_upper_bound": distribution(
            seconds(run.get("created_at"), run.get("updated_at")) for run in completed
            if run.get("event") == "pull_request"
        ),
        "jobs": jobs,
        "method": {
            "percentiles": "nearest rank; seconds; missing samples never become zero",
            "phases": "setup ends at first Run: step; running ends at last Run: step; remainder is teardown",
            "unknown": "without a timed Run: step, setup/running/teardown are unknown",
            "waiting": "job creation preferred; workflow start fallback includes dependency delay",
            "workflow_e2e": "created_at to updated_at for completed runs; updated_at can include later metadata updates",
            "attempts": "all job attempts; no reruns requested",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default="choudharyjayesh668/monsoon-twin")
    parser.add_argument("--input", type=Path, help="Offline raw JSON, or a previous audit output")
    parser.add_argument("--output", type=Path, default=Path("ci-audit.json"))
    args = parser.parse_args()
    if args.input:
        raw = json.loads(args.input.read_text())
        raw = raw.get("raw", raw)
    else:
        raw = fetch(args.repo)
    summary = summarize(raw)
    args.output.write_text(json.dumps({"raw": raw, "summary": summary}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Audit failed: {error}")
