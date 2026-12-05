# llmops-release-monitor

Proves: LLMOps release safety: eval-gated promotion, canary rollback, drift and cost monitoring, with a tamper-evident audit log. Verify in 60s: `python3 evaluate.py`.

Where this fits: NIST AI RMF function MANAGE. Sources in SOURCES.md.

## Architecture

```mermaid
flowchart LR
    EVAL["evaluate.py: run"] --> REG["releasemon.py: Registry, audit log"]
    EVAL --> GATE["releasemon.py: gate"]
    EVAL --> CAN["releasemon.py: canary, slo_breaches"]
    EVAL --> PSI["releasemon.py: psi"]
    EVAL --> KAP["releasemon.py: cohen_kappa, judge_drifted"]
    EVAL --> PH["releasemon.py: page_hinkley"]
    REG --> CHAIN["releasemon.py: verify_chain"]
    GATE --> OUT["evaluate.py: render"]
    CAN --> OUT
    PSI --> OUT
    KAP --> OUT
    PH --> OUT
    CHAIN --> OUT
    MUT["mutants.py"] -. edits copies, needs red .-> TST["tests/test_release_monitor.py"]
```

## Ticket

| Field | Value |
|---|---|
| Ticket | llmops-release-monitor 2026-10-25 |
| Status | LIVE |
| Severity of a false pass | A regressed version is promoted, or a latency or cost breach stays live, or a drifted window or lenient judge goes unflagged, or an edited audit entry reads as intact, because the check printed OK, so the release record shown to a reviewer is wrong. |
| Scope (in) | A seeded simulation of an eval-gated release: registry with a hash-chained audit log, promotion gate, canary SLO checks, drift and judge-agreement monitors, seven planted failures and four clean controls. |
| Out of scope | Real traffic, real models, staged ramps, sequential tests, confidence intervals, input drift, multi-class labels, multiple judges and any external anchor for the audit log (see Limitations). |
| Owner | Michael Puodziukas, michael@puodziukas.dev |
| Opened | 2026-10-10 |
| Last verified | 2026-12-04, `7/7 planted failures caught, 4/4 controls passed` |
| Oracle | `python3 evaluate.py`, last line `7/7 planted failures caught, 4/4 controls passed`; `python3 mutants.py`, last line `mutants killed 25/25` |
| Dependencies | Runtime: Python 3 standard library only. Test: unittest for the suite; pytest for mutants.py. |
| Supported platforms | macOS (both oracles measured here, rc=0); Linux through the ubuntu-latest runner in .github/workflows/ci.yml (not measured here). |

## Quick start

```bash
python3 evaluate.py
python3 mutants.py
```

## Business problem

A bank, drugmaker, utility or logistics firm changes its LLM app: a new prompt, a new model id, a vendor update. In a regulated setting, someone must later show that the change was tested before release, watched while live, rolled back when it got worse, and that nobody edited the record afterward. Quality, speed and cost can each get worse on their own. The inputs can shift. The automated judge that scores outputs can slowly stop agreeing with human reviewers. This repo is a small pipeline that checks all of these and proves each check works by planting a failure and requiring it to be caught.

## Run

```
python3 evaluate.py
python3 -m unittest discover -s tests
```

In a container: `docker build -t llmops-release-monitor . && docker run --rm llmops-release-monitor`

`evaluate.py` prints this (exit code 1 if any planted failure is missed or any control fails):

```
case                            kind     expected          observed          result
regressed version blocked       planted  blocked           blocked           OK
latency regression rolls back   planted  rollback:latency  rollback:latency  OK
cost blow-up rolls back         planted  rollback:cost     rollback:cost     OK
injected drift window           planted  alert             alert             OK
judge drifts from human labels  planted  alert             alert             OK
streaming error-rate shift      planted  alert             alert             OK
tampered audit entry            planted  tampered          tampered          OK
clean upgrade promoted          control  promoted          promoted          OK
stable production window        control  stable            stable            OK
judge agrees with humans        control  stable            stable            OK
untouched audit log             control  intact            intact            OK
7/7 planted failures caught, 4/4 controls passed
```

Tests: 20 in `tests/`, run with unittest. Nine are mutants: each one breaks a detector (gate, SLO check, PSI, judge drift, streaming test, chain check), asserts `evaluate.py` goes RED, then restores it and asserts GREEN.

## How it works

- Registry (`releasemon.py`): a JSON file holds versions with a prompt hash, a model id string and offline eval scores. An audit log lives in the same file. Each entry stores the hash of the previous entry, so editing or deleting any entry breaks the chain from that point.
- Eval-gated promotion: a candidate moves on only if its offline quality is at least the baseline minus a 0.01 tolerance.
- Canary: 10% of simulated traffic goes to the candidate. A seeded generator makes labelled requests with latency and token counts. The pipeline computes quality, p95 latency, cost per 1k requests and token totals. A breach rolls back and writes the reason to the audit log. SLOs: quality drop over 0.03, p95 over 1.25x baseline, cost over 1.30x baseline.
- Drift monitor: population stability index (PSI, 10 bins from the reference window) on output scores. Above 0.20 is an alert. Judge-to-human agreement uses Cohen's kappa written by hand (observed agreement minus chance agreement, over one minus chance). It alerts if kappa falls under 0.70 or drops more than 0.15 from the reference.
- Streaming drift: the Page-Hinkley test reads one value at a time and returns the index of the first upward shift in the mean. It is built for live traffic, where PSI needs a whole window. A quality drop is watched as an error rate, so it is an upward shift. The planted case steps an error rate from 0.20 to 0.35 and must alarm within 50 samples. A stable stream of 1000 values raises no alarm in the tests. The settings (delta 0.05, threshold 0.3, minimum 30 samples) are illustrative.
- Planted failures: a regressed version, a latency regression, a cost blow-up, an injected drift window, a judge that grows lenient, a streaming error-rate shift, and a tampered audit entry. Four clean controls must pass.

Everything is Python 3 standard library, seeded, with no network and no model calls. It runs in well under a second.

## Normal procedure

1. From the repo root run `python3 evaluate.py`. It runs every planted failure and every control, prints one row each, and exits with code zero only when every planted failure is caught and every control passes.
2. Read the rows. The columns are case, kind, expected, observed and result. A planted row is OK when the observed outcome equals the expected one, such as `blocked` or `rollback:latency`. A control row is OK when the clean case is left alone, such as `promoted` or `intact`.
3. PASS means every row reads `OK` and the last line reads as quoted here:

```text
7/7 planted failures caught, 4/4 controls passed
```

4. Run `python3 mutants.py` to prove the tests can fail. It copies the repo to a temporary directory, applies each planted edit to `releasemon.py` or `evaluate.py`, and requires the tests to go red. PASS ends with `mutants killed 25/25`.

## Abnormal procedure

| Symptom | Cause | Action | Oracle |
|---|---|---|---|
| `evaluate.py` exits with code one and a planted row shows an observed value unlike the expected one | A detector in `releasemon.py` (gate, SLO check, PSI, judge drift or chain check) stopped catching its failure | Compare the expected and observed cells of that row, then inspect the detector it names | `python3 evaluate.py` |
| `evaluate.py` exits with code one and a control row reads a failure | A detector became too strict and flags a clean case | Compare the expected and observed cells of that control row and loosen the detector only if the clean case is truly clean | `python3 evaluate.py` |
| The unittest run fails on the README or the output block | The block under Run no longer equals the printed output | Paste the current output of `python3 evaluate.py` into the Run block | `python3 -m unittest discover -s tests` |
| `mutants.py` prints a LIVE line | A flipped decision or weakened detector that the tests do not detect, which is a gap in the tests | Add or tighten a test until that line prints RED | `python3 mutants.py` |
| `mutants.py` prints `control FAIL` or `pattern matched` | The unmodified tests fail in the copy (for example pytest is missing), or the source line a mutant targets has moved | Run `python3 -m pip install pytest`, or update the pattern in `mutants.py` | `python3 mutants.py` |

## Emergency procedure

The gate printed PASS but a real release went wrong: a version that this kind of check should have blocked or rolled back stayed live, or an edited record read as intact.

1. Freeze: stop promoting versions on the strength of this check, hold the live version where it is, and record the repo commit and what the live system did.
2. Replay: express the missed case as a new planted failure in `evaluate.py`, make the detector in `releasemon.py` catch it, add a test and a mutant in `mutants.py`. Then run `python3 evaluate.py` and `python3 mutants.py` and expect the last lines quoted under Test and mutation evidence.
3. Tell: the owner (michael@puodziukas.dev) and everyone who relied on the check. Name the missed detector and the Limitations item that covers it.

## Honesty statement

The traffic is synthetic. Latency, tokens, prices and quality labels come from seeded random generators. Nothing here is production data, nothing came from customers, and no real model was called. The pipeline is a simulation of the release process, not a deployed system. The numbers prove the detectors work on planted cases. They do not predict real traffic.

## Limitations

- Thresholds (0.01, 0.03, 1.25x, 1.30x, PSI 0.20, kappa 0.70) are illustrative. Real values need your own baselines.
- The hash chain shows edits and deletions in the middle. It cannot show that the newest entries were cut off, because there is no external anchor or signature.
- Canary runs once on a fixed sample. There is no staged ramp, no sequential test and no confidence interval on the SLO checks.
- Drift covers one score distribution and one binary judge. Input drift, multi-class labels and multiple judges are not covered.
- The streaming test detects upward shifts only. A drop in the mean is not detected. Its settings were tuned on synthetic Gaussian data.
- Cost uses a flat synthetic price per token.

Agent verification contract: [AGENTS.md](AGENTS.md)

## File map

| Path | Role | Lines |
|---|---|---|
| `releasemon.py` | Registry, hash-chained audit log, promotion gate, canary SLO checks, PSI, kappa and Page-Hinkley monitors | 185 |
| `evaluate.py` | The oracle: runs seven planted failures and four controls and prints one row each plus a summary | 116 |
| `mutants.py` | Mutation check: edits copies of the source and requires red tests | 78 |
| `tests/test_release_monitor.py` | Tests: detectors, exit code, output block, nine mutants of the detectors | 128 |
| `PROOF.json` | Machine-readable proof record kept beside the code | 11 |

Data flow:

1. `evaluate.py` builds a registry of versions and seeded canary traffic with `releasemon.py`.
2. Each planted failure and each control runs through the matching detector: gate, SLO check, PSI, judge drift or chain check.
3. The observed outcome is compared with the expected one and printed as one row.
4. The summary line counts planted failures caught and controls passed, and the exit code is one if any row fails.
5. `mutants.py` edits copies of `releasemon.py` and `evaluate.py` and requires the tests to go red.

## Test and mutation evidence

Measured on 2026-12-04 on macOS by running both oracles from the repo root. Each exited with code zero (rc=0). Last line of `python3 evaluate.py`:

```text
7/7 planted failures caught, 4/4 controls passed
```

Last line of `python3 mutants.py`:

```text
mutants killed 25/25
```

Both last lines side by side, copied from the two blocks above:

```text
| oracle | last line |
|---|---|
| python3 evaluate.py | 7/7 planted failures caught, 4/4 controls passed |
| python3 mutants.py | mutants killed 25/25 |
```

## Change log

| Date | Change | Oracle after |
|---|---|---|
| 2026-12-04 | Added a Page-Hinkley streaming drift detector, one planted row, four mutants and tests (spec in SPEC-PAGE-HINKLEY.md) | `python3 evaluate.py` last line `7/7 planted failures caught, 4/4 controls passed`; `python3 mutants.py` last line `mutants killed 25/25` |
| 2026-10-25 | Additive restructuring to the README standard: sections added, no old line altered | `python3 evaluate.py` last line `6/6 planted failures caught, 4/4 controls passed`; `python3 mutants.py` last line `mutants killed 21/21` |
| 2026-10-10 | First commits: registry, detectors, planted failures, tests (date from the repo git log) | none: no oracle output was recorded for those commits |

## License

MIT, see [LICENSE](LICENSE).
