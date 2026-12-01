import unittest

from ci_audit import distribution, fetch, summarize


class AuditTests(unittest.TestCase):
    def test_nearest_rank_and_no_samples(self):
        self.assertEqual(distribution(range(1, 101)), {"samples": 100, "p50_s": 50, "p95_s": 95})
        self.assertEqual(distribution([None]), {"samples": 0, "p50_s": None, "p95_s": None})

    def test_empty_history(self):
        result = summarize({"runs": [], "jobs": []})
        self.assertEqual(result["runs"], 0)
        self.assertEqual(result["jobs"], [])
        self.assertIsNone(result["workflow_e2e_upper_bound"]["p50_s"])

    def fixture(self, steps):
        return {
            "runs": [{"id": 1, "name": "CI", "status": "completed", "conclusion": "failure",
                      "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:20Z"}],
            "jobs": [{"run_id": 1, "job": {
                "name": "Tests", "created_at": "2026-01-01T00:00:01Z",
                "started_at": "2026-01-01T00:00:03Z", "completed_at": "2026-01-01T00:00:19Z",
                "conclusion": "failure", "steps": steps,
            }}],
        }

    def test_partition_and_failure_are_preserved(self):
        result = summarize(self.fixture([{
            "name": "Run: tests", "started_at": "2026-01-01T00:00:08Z",
            "completed_at": "2026-01-01T00:00:17Z", "conclusion": "failure",
        }]))["jobs"][0]
        self.assertEqual([result["phases"][p]["p50_s"] for p in
                          ("waiting", "setup", "running", "teardown")], [2, 5, 9, 2])
        self.assertEqual(result["conclusions"], {"failure": 1})

    def test_uninstrumented_phases_are_unknown_and_waiting_fallback_is_labeled(self):
        fixture = self.fixture([])
        del fixture["jobs"][0]["job"]["created_at"]
        result = summarize(fixture)["jobs"][0]
        self.assertEqual(result["waiting_sources"], {"run_start_upper_bound_includes_dependencies": 1})
        self.assertEqual(result["phases"]["setup"], {
            "samples": 0, "p50_s": None, "p95_s": None, "missing": 1,
        })

    def test_runs_and_jobs_paginate_and_keep_all_attempts(self):
        paths = []

        def request(path):
            paths.append(path)
            if "/jobs?" in path:
                self.assertIn("filter=all", path)
                return {"jobs": [{"id": n} for n in range(100)] if "&page=1" in path else [{"id": 101}]}
            return {"workflow_runs": [{"id": n} for n in range(100)] if "&page=1" in path
                    else [{"id": n} for n in range(100, 180)]}

        result = fetch("owner/repo", request=request)
        self.assertEqual(len(result["runs"]), 150)
        self.assertEqual(len(result["jobs"]), 150 * 101)
        self.assertEqual(len(paths), 302)


if __name__ == "__main__":
    unittest.main()
