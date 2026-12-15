# 0002 Seven planted failures and four clean controls

## Context

A detector that never fires looks green. A detector that always fires also looks busy. Either would pass a run that only lists the failures it caught.

## Choice

`python3 evaluate.py` plants seven failures (regressed version, latency, cost, drift, judge drift, streaming shift, tampered log) and runs four controls (clean upgrade, stable window, judge agreement, untouched log). The last line must read `7/7 planted failures caught, 4/4 controls passed`, and the run exits non-zero otherwise. `mutants.py` then breaks each detector in a scratch copy and requires the tests to go red (`mutants killed 25/25`).

## Option turned down

A run that reports only caught failures. It cannot tell a blind detector from a good one, and it cannot tell a jumpy one either, because false alarms are never exercised.

## Cost

The planted cases are written by the same author as the detectors, so catching them shows the detectors work on those shapes only. Thresholds (gate tolerance 0.01, quality drop 0.03, p95 1.25x, cost 1.30x, PSI 0.20, kappa 0.70) are illustrative and need real baselines before use.
