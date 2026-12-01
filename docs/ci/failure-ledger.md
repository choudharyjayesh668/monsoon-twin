# Fourteen-day test-failure observation

The observation window starts with the first complete hosted full-suite run.
It has not started: the external kit/data and complete runner environment are
not available. No test file is eligible for deletion on current evidence.

For each failure actually fixed, append a row with the failing run URL, date,
test file/case, fix, and one classification: caught regression or change
detector. A regression means incorrect user-visible or contract behavior;
a change detector asserts implementation shape without catching such behavior.
Include a short justification and mark authorization/privacy/migration/concurrency
coverage as protected. Record flaky failures as bugs to diagnose; never rerun
them to obtain a passing check.

| Date | Run URL | Test file/case | Fix | Classification and evidence | Protected coverage |
|---|---|---|---|---|---|
