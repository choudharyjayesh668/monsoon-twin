# PR tests without organiser inputs

`python3.12 scripts/ci.py portable` runs every project-owned synthetic test and
needs no organiser wheel, dataset, stats.json, credentials or network at test time.
`requirements-ci.txt` pins the Apple Silicon test environment. CI installs it
on a cache miss and caches the entire virtual environment by OS, architecture,
Python patch version and lockfile hash. Dependencies are saved before candidate
tests execute; a failed test cannot publish a modified environment cache.
It exercises the real PyTorch model, FastAPI server, MLX equivalence, rain-cutoff
selection, NetCDF loader and calendar/climatology functions. The NetCDF file is
generated under pytest's temporary directory, never sourced from organiser data.

| Suite | Cases | Inputs |
|---|---:|---|
| Portable PR tests | 23 | Generated synthetic fixtures |
| Organiser comparisons | 8 | Actual kit and climate dataset |
| Full pre-merge validation | 31 | Both groups |

All 29 original cases and their assertions are retained. Two independent cases
were added for physical-field/calendar preservation through a NetCDF file and
hand-calculated leap/calendar smoothing. Organiser-dependent cases moved under
`tests/organizer/`; their old skip gates were removed so missing inputs fail.
No fake `monsoon_r1` package or replacement scoring oracle is introduced.

PR events run `portable`; merge groups, main and manual full validation run
`full`. The fixed GitHub check name is now **Tests**. Administrators must update
any old **Full suite** required-check entry to **Tests**, preserving every other
required check. These YAML changes do not configure branch protection themselves.
Until the full environment exists, merging remains blocked under the original
full-suite safety rule. The portable job cannot attest organiser equivalence.

Both modes log their expected file inventory, collected/executed cases, random
file-order seed and file durations. Skips, xfail, missing execution and missing
expected files still fail. New tests outside `tests/organizer/` automatically join
portable feedback. `scripts/ci.py all` remains the full local gate; the pre-push
hook now runs `scripts/ci.py pr` for the same portable feedback as PR CI.

The Docker build is independent of organiser inputs. Its execution budget was
raised to 60 seconds with explicit user approval. The build's pre-upload work
envelope is 75 seconds (15 seconds setup plus 60 seconds execution), with a
two-minute outer job timeout for evidence upload/cleanup. Setup, tests and local
pre-push budgets are unchanged. Exceeding the new build budget still fails.

## Validate existing open PRs

The CI workflow accepts a `source_pr` manual input. Dispatch it from the reviewed
CI branch to validate a PR's GitHub merge snapshot without pushing to its fork
or changing main. The helper applies the exact portable-test split only if the
patch applies cleanly or is already present; conflicting candidate test edits
fail preparation. Candidate production code and added tests are retained.
No organiser assets are fetched. Workflow permissions remain read-only.

For example:

```sh
gh workflow run ci.yml --ref ci/portable-pr-tests --field source_pr=1 --repo choudharyjayesh668/monsoon-twin
```

Each PR has an independent concurrency group. Manual validation runs belong to
the CI branch; link their results to the tested PR head separately rather than
claiming they were native pull_request events. This path runs portable tests;
ordinary merge_group/main events still require full validation.
