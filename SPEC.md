# SPEC

One row per claim. Run the command to check the claim. The streaming detector has its own spec in SPEC-PAGE-HINKLEY.md.

| # | claim | command |
|---|---|---|
| 1 | Every planted failure is caught and every clean control passes (regressed version, latency, cost, drift, judge drift, streaming shift, tampered log) | `python3 evaluate.py` |
| 2 | The offline gate blocks a regressed candidate, the canary rolls back on a latency or cost breach, and a clean upgrade is promoted | `make test` |
| 3 | An edited or deleted audit entry breaks the hash chain | `make test` |
| 4 | Every mutant that breaks one detector is caught by the tests | `make mutants` |
| 5 | The README output, canary table and evidence table are generated from code, never hand edited | `make regen` |
| 6 | The suite runs offline on seeded synthetic data with the standard library | `make test` |
| 7 | No IP literal appears in a tracked file | `make scrub` |
