# llmops-release-monitor

Shows: LLMOps release safety: eval-gated promotion, canary rollback, drift and cost monitoring, with a tamper-evident audit log. Run it in 60s: `python3 evaluate.py`.

<!-- if-then:begin sha=1966b2d9 -->
Rolls back, blocks or alerts on a regressed LLM release; detects an edited audit entry.

| if | then | expect |
|---|---|---|
| you want to see seven planted release failures caught and four clean controls pass | run `python3 evaluate.py` | exit 0, last lines below |

```text
clean upgrade promoted          control  promoted          promoted          OK
stable production window        control  stable            stable            OK
judge agrees with humans        control  stable            stable            OK
untouched audit log             control  intact            intact            OK
7/7 planted failures caught, 4/4 controls passed
```

| caught | limit |
|---|---|
| regressed version blocked; latency regression rolls back; cost blow-up rolls back; injected drift alerts; judge drift alerts; streaming error-rate shift alerts; tampered audit entry detected; 7/7 planted failures caught, 4/4 controls passed | Thresholds are illustrative. The hash chain cannot show newest entries were cut off, the canary runs once on a fixed sample, and drift covers one score distribution. |

Exit 0 means these checks passed on this repo's own cases. It does not grade any other result.
<!-- if-then:end -->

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

## Selftest

`make selftest` runs the planted-bug check: each planted bug must make the tests fail.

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
| Last verified | 2026-12-13, `7/7 planted failures caught, 4/4 controls passed` and `mutants killed 25/25` |
| Oracle | `python3 evaluate.py`, last line `7/7 planted failures caught, 4/4 controls passed`; `python3 mutants.py`, last line `mutants killed 25/25` |
| Dependencies | Runtime: Python 3 standard library only. Test: unittest for the suite; pytest for mutants.py. |
| Supported platforms | macOS (both oracles measured here, rc=0); Linux through the ubuntu-latest runner in .github/workflows/ci.yml (not measured here). |

## Quick start

```bash
python3 -m pip install --require-hashes -r requirements-dev.txt
make test      # unit tests, offline
make mutants   # break each detector in a scratch copy, the tests must go RED
make regen     # rebuild the generated tables below from code
```

## Business problem

A bank, drugmaker, utility or logistics firm changes its LLM app: a new prompt, a new model id, a vendor update. In a regulated setting, someone must later show that the change was tested before release, watched while live and rolled back when it got worse. They must also show that nobody edited the record afterward. Quality, speed and cost can each get worse on their own. The inputs can shift. The automated judge that scores outputs can slowly stop agreeing with human reviewers. This repo is a small pipeline that checks all of these. It shows each check works by planting a failure and requiring it to be caught.

## Run

```
python3 evaluate.py
make test
```

In a container: `docker build -t llmops-release-monitor . && docker run --rm llmops-release-monitor`. The entrypoint is `python3 evaluate.py`, so the last line should be `7/7 planted failures caught, 4/4 controls passed`. The container path was not run for this README, it is Linux, and the image build downloads packages unpinned.

`evaluate.py` prints this block (exit code 1 if any planted failure is missed or any control fails). The block is generated by `make regen`, and a test fails if it drifts from the code:

<!-- regen:results -->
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
<!-- /regen:results -->

The suite in `tests/` runs with unittest. Some tests are mutants. Each one breaks a detector (gate, SLO check, PSI, judge drift, streaming test, chain check), asserts `evaluate.py` goes RED, then restores it and asserts GREEN.

## Design decisions and trade-offs

- **Gate first, canary second.** The offline gate is cheap and blocks an obvious regression before any traffic sees it. The canary then catches what an offline score cannot see (latency, cost). The trade-off is that a candidate can pass both and still be worse on traffic the sample did not cover.
- **Hash-chained audit log in the registry file.** Each entry stores the hash of the one before it. So an edit or deletion in the middle breaks the chain. It needs no service. It cannot show that the newest entries were cut off, because nothing outside the file anchors the head (see Limitations).
- **PSI for a window, Page-Hinkley for a stream.** PSI needs a whole window and so reacts late. Page-Hinkley reads one value at a time and alarms sooner, but detects an upward shift only and its settings are tuned on synthetic data.
- **Cohen's kappa for the judge.** An automated judge that drifts from human reviewers makes every other score suspect. So the repo monitors agreement as well as quality. Kappa corrects for chance agreement, which raw agreement does not.
- **Planted failures plus clean controls.** A detector that never fires looks green. Seven planted failures must be caught and four controls must be left alone, so both a blind detector and a jumpy one fail the run.
- **Mutation check on the detectors.** `mutants.py` breaks each decision in a scratch copy and requires the tests to go RED. So the tests are shown able to fail.
- **Standard library and fixed seeds.** Every run is reproducible and offline. The cost is that nothing here has seen real traffic.

## Latency, throughput and the release objectives

All latency, token and cost figures here are **simulated**. A seeded generator draws each request's latency from a log-normal distribution around the profile's median, and token counts from a normal distribution. No model was called and no request was timed. The table shows what the canary computes for each candidate against the `v1` baseline. The values follow from the profiles in `evaluate.py`. The canary tests whether the detector reacts, not what a real service would do. No throughput figure is claimed.

The objectives the canary enforces are a per-release tolerance, not a rolling error budget (a rolling budget needs real traffic over time). Quality may drop at most 0.03 against baseline. The p95 latency may be at most 1.25x baseline. Cost per 1k requests may be at most 1.30x baseline. Any breach rolls the candidate back and writes the reason to the audit log. Cost is in synthetic dollars at a flat price per token.

<!-- regen:canary -->
| candidate | p95 ms base | p95 ms canary | cost per 1k base | cost per 1k canary | quality base | quality canary | outcome |
|---|---|---|---|---|---|---|---|
| v2 | 1201 | 1221 | 4.79 | 4.85 | 0.903 | 0.908 | promoted |
| v3-regressed | 1201 | 1191 | 4.79 | 4.77 | 0.903 | 0.801 | rollback: quality |
| v4-slow | 1201 | 1935 | 4.79 | 4.77 | 0.903 | 0.908 | rollback: latency |
| v5-costly | 1201 | 1191 | 4.79 | 10.74 | 0.903 | 0.908 | rollback: cost |
<!-- /regen:canary -->

The table above calls the canary directly and skips the offline gate, so each row shows the SLO check on its own. In a real release `v3-regressed` never reaches canary: its offline quality 0.80 is below the gate floor of 0.90 minus 0.01. So the planted row `regressed version blocked` stops it first (`evaluate.py`, function `release`).

## How it works

- Registry (`releasemon.py`): a JSON file holds versions with a prompt hash, a model id string and offline eval scores. An audit log lives in the same file. Each entry stores the hash of the previous entry, so editing or deleting any entry breaks the chain from that point.
- Eval-gated promotion: a candidate moves on only if its offline quality is at least the baseline minus a 0.01 tolerance.
- Canary: 10% of simulated traffic goes to the candidate. A seeded generator makes labelled requests with latency and token counts. The pipeline computes quality, p95 latency, cost per 1k requests and token totals. A breach rolls back and writes the reason to the audit log. SLOs: quality drop over 0.03, p95 over 1.25x baseline, cost over 1.30x baseline.
- Drift monitor: population stability index (PSI, 10 bins from the reference window) on output scores. Above 0.20 is an alert. Judge-to-human agreement uses Cohen's kappa written by hand (observed agreement minus chance agreement, over one minus chance). It alerts if kappa falls under 0.70 or drops more than 0.15 from the reference.
- Streaming drift: the Page-Hinkley test reads one value at a time and returns the index of the first upward shift in the mean. It is built for live traffic, where PSI needs a whole window. A quality drop is watched as an error rate, so it is an upward shift. The planted case steps an error rate from 0.20 to 0.35 and must alarm within 50 samples. A stable stream of 1000 values raises no alarm in the tests. The settings (delta 0.05, threshold 0.3, minimum 30 samples) are illustrative.
- Planted failures: a regressed version, a latency regression, a cost blow-up and an injected drift window. Others are a judge that grows lenient, a streaming error-rate shift, and a tampered audit entry. Four clean controls must pass.

Everything is Python 3 standard library, seeded, with no network and no model calls. It runs in well under a second.

## Normal procedure

1. From the repo root run `python3 evaluate.py`. It runs every planted failure and every control and prints one row each. It exits with code zero only when every planted failure is caught and every control passes.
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
| `mutants.py` prints `control FAIL` or `pattern matched` | The unmodified tests fail in the copy (for example pytest is missing), or the source line a mutant targets has moved | Run `python3 -m pip install --require-hashes -r requirements-dev.txt`, or update the pattern in `mutants.py` | `python3 mutants.py` |

## Emergency procedure

The gate printed PASS but a real release went wrong. A version that this kind of check should have blocked or rolled back stayed live, or an edited record read as intact.

1. Freeze: stop promoting versions on the strength of this check. Hold the live version where it is. Record the repo commit and what the live system did.
2. Replay: express the missed case as a new planted failure in `evaluate.py`. Make the detector in `releasemon.py` catch it. Add a test and a mutant in `mutants.py`. Then run `python3 evaluate.py` and `python3 mutants.py` and expect the last lines quoted under Test and mutation evidence.
3. Tell: the owner (michael@puodziukas.dev) and everyone who relied on the check. Name the missed detector and the Limitations item that covers it.

## Honesty statement

The traffic is synthetic. Latency, tokens, prices and quality labels come from seeded random generators. Nothing here is production data, nothing came from customers, and no real model was called. The pipeline is a simulation of the release process, not a deployed system. The numbers prove the detectors work on planted cases. They do not predict real traffic.

## Prior art

- MLflow Model Registry: stores model versions with stage transitions and lineage.
- Evidently: computes data and model drift reports, including population stability checks.
- Argo Rollouts: runs canary releases for services and rolls back on a failed metric analysis.

What this adds: one small standard-library pipeline with an offline eval gate and a canary with rollback rules. It also has drift and judge-agreement checks and a hash-chained audit log. It carries planted failures and clean controls so each detector is shown to fire and to stay quiet.

## Failure modes

Limits first: all traffic, latency and cost here are simulated, so none of this predicts a real release.

| How this breaks | How the repo notices | What it does not catch |
|---|---|---|
| A detector goes blind or always fires | `python3 evaluate.py` planted rows and controls (`7/7 planted failures caught, 4/4 controls passed`); `make mutants` (`mutants killed 25/25`) | Failure shapes that are not planted |
| An audit entry is edited or deleted in the middle | `test_chain_detects_edit_and_delete` and the `tampered audit entry` row | Newest entries cut off, or the whole file rewritten with fresh hashes |
| A regression passes the gate and the canary | the canary SLO checks (quality 0.03, p95 1.25x, cost 1.30x) | Traffic the fixed sample did not cover; there is no staged ramp or interval on the SLO checks |
| A downward shift in the streaming metric | none: `page_hinkley` detects upward shifts only (`tests/test_release_monitor.py::PageHinkley`) | Any drop in the mean |
| The README tables drift from the code | `test_readme_matches_output` and `test_readme_generated_blocks_are_a_fixed_point` | Prose outside the generated blocks |

## Limitations

- Thresholds (0.01, 0.03, 1.25x, 1.30x, PSI 0.20, kappa 0.70) are illustrative. Real values need your own baselines.
- The hash chain shows edits and deletions in the middle. It cannot show that the newest entries were cut off, because there is no external anchor or signature.
- Canary runs once on a fixed sample. There is no staged ramp, no sequential test and no confidence interval on the SLO checks.
- Drift covers one score distribution and one binary judge. Input drift, multi-class labels and multiple judges are not covered.
- The streaming test detects upward shifts only. A drop in the mean is not detected. Its settings were tuned on synthetic Gaussian data.
- Cost uses a flat synthetic price per token.

Agent verification contract: [AGENTS.md](AGENTS.md)

## File map

| Path | Role |
|---|---|
| `releasemon.py` | Registry, hash-chained audit log, promotion gate, canary SLO checks, PSI, kappa and Page-Hinkley monitors |
| `evaluate.py` | The oracle: runs seven planted failures and four controls and prints one row each plus a summary |
| `mutants.py` | Mutation check: edits copies of the source and requires red tests |
| `regen.py` | Rewrites the generated README blocks from code |
| `scrub.py` | Fails if a tracked file holds a dotted-quad address |
| `SPEC.md` | One row per claim, each with its proving command |
| `Makefile` | `test`, `mutants`, `regen`, `scrub` |
| `tests/test_release_monitor.py` | Tests: detectors, exit code, output block, mutants of the detectors |
| `PROOF.json` | Machine-readable proof record kept beside the code |

Data flow:

1. `evaluate.py` builds a registry of versions and seeded canary traffic with `releasemon.py`.
2. Each planted failure and each control runs through the matching detector: gate, SLO check, PSI, judge drift or chain check.
3. The observed outcome is compared with the expected one and printed as one row.
4. The summary line counts planted failures caught and controls passed, and the exit code is one if any row fails.
5. `mutants.py` edits copies of `releasemon.py` and `evaluate.py` and requires the tests to go red.

## Test and mutation evidence

The last line each oracle prints on a passing run, generated by `make regen` from the code. `python3 mutants.py` exits 0 only when every mutant is caught, so its line reads as below only on a pass.

<!-- regen:evidence -->
| oracle | last line it prints |
|---|---|
| `python3 evaluate.py` | 7/7 planted failures caught, 4/4 controls passed |
| `python3 mutants.py` | mutants killed 25/25 |
<!-- /regen:evidence -->

## Change log

| Date | Change | Oracle after |
|---|---|---|
| 2026-12-13 | Re-verified on the current tree, Docker path marked unmeasured, canary table scope stated | `python3 evaluate.py` last line `7/7 planted failures caught, 4/4 controls passed`; `python3 mutants.py` last line `mutants killed 25/25` |
| 2026-12-07 | Added SPEC.md, a Makefile (`test`, `mutants`, `regen`), generated README tables, pinned test dependency and CI on `make` | `make test`, `make mutants`, `make regen` all exit 0 |
| 2026-12-04 | Added a Page-Hinkley streaming drift detector, one planted row, four mutants and tests (spec in SPEC-PAGE-HINKLEY.md) | `python3 evaluate.py` last line `7/7 planted failures caught, 4/4 controls passed`; `python3 mutants.py` last line `mutants killed 25/25` |
| 2026-10-25 | Additive restructuring to the README standard: sections added, no old line altered | `python3 evaluate.py` last line `6/6 planted failures caught, 4/4 controls passed`; `python3 mutants.py` last line `mutants killed 21/21` |
| 2026-10-10 | First commits: registry, detectors, planted failures, tests (date from the repo git log) | none: no oracle output was recorded for those commits |

## License

MIT, see [LICENSE](LICENSE).
