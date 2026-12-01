# PR tests without organiser inputs

`python3.12 scripts/ci.py portable` runs every project-owned synthetic test and
needs no organiser wheel, dataset, stats.json, credentials or network at test time.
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

The Docker build is independent of organiser inputs. Its observed cold-build
budget failure remains a separate issue; this test split neither hides that
failure nor changes its deadline.
