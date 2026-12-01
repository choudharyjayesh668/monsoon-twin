# CI audit and first change

Repository: `choudharyjayesh668/monsoon-twin`. Baseline commit: `985a282`.
Audit date: 2026-12-01. This proposed pipeline still needs the prerequisites below.
PR tests now run without organiser inputs; see [portable tests](portable-tests.md).

## Measured baseline

GitHub's Actions runs API returned `total_count: 0`. There are no workflows in
the baseline checkout. Requesting the last 150 runs therefore yields zero runs,
not 150 samples with zero duration. Waiting/setup/running p50 and p95, cache hit
rate and the biggest time bucket are **unknown**. No optimization ranking or
before/after hosted speedup can honestly be claimed yet.

`baseline.json` preserves the API result and source. `audit.json` records the
empty sample distributions. Once runs exist:

```sh
python3 scripts/ci_audit.py --repo choudharyjayesh668/monsoon-twin
```

The audit retains raw runs and all job attempts, paginates both endpoints, and
separates event types. Steps named `Run:` delimit execution. Old jobs without
that marker have unknown phase times. When GitHub omits job creation time,
waiting is explicitly an upper bound from workflow creation, including any
dependency delay. Workflow completion uses `updated_at`, also an upper bound;
it is not claimed to be an exact check-result timestamp. Failed/cancelled runs
remain visible. No API or test retry is requested.

## What this first change does

- Runs `Checks`, `Tests`, and `Build` independently on standard GitHub-hosted
  runners (`ubuntu-24.04` and Apple Silicon `macos-15`); no `needs`
  graph, path filters, selection, retries, or `continue-on-error`.
- Handles PRs, merge groups, pushes to main and manual baseline runs. New PR
  commits cancel superseded PR runs; merge-group and main runs are not cancelled.
- Uses blobless checkout and does not persist checkout credentials.
- Combines syntax validation, whole-tree whitespace checks and CI-script tests
  into a parallel small-check job that reports every result. This is not a
  Python type checker or a replacement for a language-aware linter.
- Builds the real production Dockerfile, preserving its conda-forge/OpenBLAS
  dependency choice. Uses the runner's default Docker builder. Cross-run layer
  caching is not configured. Nothing is published.
- Runs all portable application tests on PRs and the complete suite on merge
  groups, main and manual full validation. Both use random file order, log the seed,
  JUnit results, collected/executed cases and per-file durations on every run.
  Missing files, deselection, skips, xfail/xpass and incomplete execution fail.
  All 29 original cases are retained with unchanged assertions; eight organiser
  comparisons are isolated under `tests/organizer/`. Two new synthetic cases
  bring portable PR coverage to 23 cases and full coverage to 31.
- Fails test execution at 30 seconds and test files at 20 seconds. The Docker
  execution budget is 60 seconds, explicitly approved by the user. Setup remains
  15 seconds; pre-upload work is 35 seconds for checks/tests and 75 seconds for
  build. Build's outer job timeout is two minutes; other jobs retain one minute.
  These are failure thresholds, not measured speedups.
- Provides hk 2.14.0 configuration: pre-commit fixes staged whitespace/newlines
  and validates Python syntax; pre-push runs the same checks, full tests and
  Docker build through `python3.12 scripts/ci.py pr`, in parallel, with nine
  seconds per command. This hook intentionally fails if the complete environment
  is absent or the budget cannot be met. Language formatting/linting is pending.

hk 2.14.0 was downloaded from its immutable release, its SHA-256 matched the
release asset digest, configuration validation passed, and both hooks were
installed in this clone's Git configuration. Other clones must install hk and
run `hk install`. This is not a global hook installation.

The 35-second check runs before artifact upload and runner post-actions. It
cannot enforce whole-job duration or a queue wait before a runner starts.
End-to-end queue/teardown enforcement needs external completed-run monitoring;
it is not implemented or claimed here. A workflow YAML trigger alone also does
**not** require the merge queue or protect main.

## Why the requested JavaScript switches are not made

The application and all 29 parametrized test cases are Python. There is no
`package.json`, lockfile, TypeScript, `.oxlintrc.json`, Prettier, ESLint, oxlint,
Vitest or Jest in the baseline. There is nothing to remove from that list.

Installed Bun 1.4.5 side-by-side probes:

| Command | Actual result | Coverage missing |
|---|---|---|
| `bun test` | exits 1, “No tests found” | all 29 Python cases |
| `bun lint --help` | exits 1, “Script not found lint” | all Python syntax/lint coverage |
| `python3 -m pytest --version` | no pytest installed | baseline cannot execute locally |

Retain pytest; replacing it with Bun loses the entire suite. Do not convert the
application's language to satisfy a tool preference. TypeScript 7, node_modules
caching, Vitest imports and module isolation are not applicable to these Python
tests. Python module-state isolation/reset has not been proved: file randomization
is present, but must not be described as module isolation.

## One consolidated activation list

1. **GitHub administrative access:** existing rulesets returned `[]`; reading
   main's legacy protection returned HTTP 403 through the connector. GitHub CLI
   authentication works outside the network sandbox. Configure a required merge queue on main, require
   all three checks (`Checks`, `Tests`, `Build`), require PRs, block direct
   pushes and bypasses, and retain any existing required checks. An admin must
   verify legacy protection first. This cannot be enforced by committing YAML.
   No additional runner charge; any GitHub plan charge must be confirmed for the
   account. This repository is personally owned. GitHub's native merge queue
   requires an organization-owned repository, so ownership transfer (explicit
   authorization required) or an approved alternative queue is a prerequisite.
   A public organization-owned repository is eligible without Enterprise.
2. **GitHub-hosted runners:** no additional runner account is needed. Standard
   hosted runner usage is free for this public repository. Queue delay and cold
   setup must be measured; machines are fresh VMs and warm capacity is not
   configurable here. Artifact storage beyond the included allowance may cost
   extra. No paid runner service has been activated.
3. **Test environment and full-validation inputs:** provide Python 3.12 with
   numpy, torch, MLX, xarray, netCDF4, fastapi, uvicorn, httpx, pytest and the
   organisers' `monsoon_r1` wheel only for full validation. Put its authorised climate dataset at
   `../yug-monsoon-kit-main/release/india_climate_train.nc`. Set repository
   variable `CI_PYTHON` to the executable in that environment. Do not put the
   wheel/data into Git or expose private assets to untrusted PR code without
   permission. Obtain hashes and record exact dependency versions from a working
   environment before publishing an image; no fabricated lock is supplied.
   Storage/transfer cost depends on the actual dataset size and storage provider.
   The hosted macOS runner starts fresh, so its dependencies and external inputs
   still need a reproducible setup/cache step before the full suite can run.
4. **GitHub publication:** publish on a review branch without the organisers'
   wheel or climate data. Publication does not provision the full-suite environment
   or enforce main's merge queue. Portable PR tests do not require organiser inputs;
   complete full-suite before/after results still need items 1–3.

Sources checked during this audit:
[GitHub-hosted runner specifications and public-repository usage](https://docs.github.com/en/actions/reference/runners/github-hosted-runners),
[hk configuration and installation](https://hk.jdx.dev/getting_started.html),
[GitHub merge queue eligibility](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue).

## Next small PRs, gated on evidence

1. Provision the complete environment; collect the first full-run timings and
   resolve actual failures. Confirm every case executes, including the five
   climate-data cases. The largest measured bucket determines the next change.
2. Benchmark Python lint/format/type options against the existing behavior and
   list missed diagnostics before a switch. Add rules without weakening checks.
3. Compare core counts first; split files over 20 seconds, then add shards only
   if needed. Balance from main's timing artifacts and verify disjoint union of
   collected cases. This application has no test database to provision.
4. Add conservative reachability selection only after a passing full baseline.
   Until then **every PR input runs every portable test**, and merge groups run
   the full suite. Future full-run triggers include
   tests/fixtures, dependency and toolchain manifests, CI/selector config, model
   weights, external-input hashes, unknown paths, missing timing/dependency
   metadata and merge groups. Deliberately hide a reachable mutation and require
   the selector safety check to go red before enabling selection. That experiment
   has not been run on GitHub.
5. Record every fixed test failure for 14 days in `failure-ledger.md`. Delete no
   tests before that observation window ends. Review evidence per file; preserve
   authorization, privacy, migration and concurrency tests regardless. Only then
   document and ban demonstrated change-detector patterns in AGENTS.md.

Main-to-PR dependency-cache seeding, >95% cache-hit proof, completed-job budget
enforcement, module-state isolation, a <9s complete local run, and the PR p50/p95
targets remain unverified. A cold Docker build is likely to breach the strict
budget and correctly fail until its environment/cache is provisioned.

## Before and after

| Metric | Before | After this local change |
|---|---|---|
| GitHub runs | 0 | 0; unpublished |
| Queue/setup/run p50, p95 | unavailable | unavailable |
| Full-suite duration | unavailable | unavailable; prerequisites missing |
| CI-script checks | absent | 11 passing tests; 0.080s test execution locally |
| Real pytest safety experiment | absent | pass succeeds; assertion/skip/xfail/collection skip fail |
| Actions runner spend attributable to recorded runs | $0 (no runs) | $0 (no runs) |
| Enabled standard runner usage for this public repository | no pipeline | $0; storage beyond allowances may cost extra |

No savings or achieved CI latency is claimed without real hosted runs.
