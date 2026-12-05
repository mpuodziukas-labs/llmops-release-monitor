# SPEC: Page-Hinkley streaming drift detector

Goal: cover drift on live traffic, one value at a time, next to the batch PSI and kappa monitors.

Direction: the test detects an upward shift in the mean. A quality drop is monitored as `1 - score` so it is an upward shift. A downward shift is not detected.

Illustrative parameters: delta 0.05, threshold 0.3, min_n 30. Real values need your own baselines.

| Row | Binary win condition | Oracle |
|---|---|---|
| R1 | `page_hinkley(stream, delta, threshold, min_n)` in `releasemon.py`, stdlib only, under 30 lines, returns the index of the first alarm or None. Running mean, `m_t = sum(x_i - mean_i - delta)`, `M_t = min m_t`, alarm when `m_t - M_t > threshold` and `n >= min_n`. | unit tests, line count |
| R2 | Seeded stream of 200 values at N(0.20, 0.03) then 200 at N(0.35, 0.03) (error rate, a quality drop of 0.15) alarms at an index in [200, 250). | unit test |
| R3 | A seeded stable stream of 1000 values at N(0.20, 0.03) returns None. | unit test |
| R4 | An empty stream returns None. A shift that ends before `min_n` returns None. | unit tests |
| R5 | `evaluate.py` has one new planted row, expected `alert`, observed `alert`, and stays GREEN. The summary becomes `7/7 planted failures caught, 4/4 controls passed`. | `python3 evaluate.py` |
| R6 | `mutants.py` has at least 2 new mutants (flip the comparison, drop delta). Each turns the tests RED. The 21 old mutants stay killed. | `python3 mutants.py` |
| R7 | README: one short paragraph in the drift monitor bullet, one detector row, the test count true, the summary line and mutant count true. No claim beyond the tests. | unit tests, dewatermark |
| R8 | Change log entry, commits `type: what` max 72 chars, specific files, no co-author or tool lines, author Michael Puodziukas. | `git log` |

Ripple of R5: the summary line is quoted in `AGENTS.md`, `PROOF.json`, `README.md` and the test. All move to 7/7 in the same commit.

Out of scope: downward shift, two-sided test, automatic parameter choice, real traffic.
