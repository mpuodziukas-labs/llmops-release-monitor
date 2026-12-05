"""Mutation check: flip each decision in a scratch copy, the matching tests must go RED.
A control copy must pass first. A mutant that hangs past TIMEOUT counts as killed.
Usage: python3 mutants.py [repo_dir]   (default: the directory holding this file)"""
import pathlib, shutil, subprocess, sys, tempfile
ROOT = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent
TIMEOUT = 180                                           # seconds per test run
T = "tests/test_release_monitor.py"
R = "releasemon.py"
E = "evaluate.py"
# (name, file, text to remove, text to put in, test file that must fail)
MUTANTS = [
    ("gate: the tolerance is ten points", R, "GATE_TOL = 0.01", "GATE_TOL = 0.1", T),
    ("gate: the candidate may beat the baseline by the tolerance", R, '>= baseline_eval["quality"] - tol', '>= baseline_eval["quality"] + tol', T),
    ("slo: a quality gain counts as a breach", R, 'canary["quality"] < base["quality"] - SLO["quality_drop"]', 'canary["quality"] > base["quality"] - SLO["quality_drop"]', T),
    ("slo: the latency ratio is 2.5", R, '"p95_ratio": 1.25', '"p95_ratio": 2.5', T),
    ("slo: the cost ratio is 13", R, '"cost_ratio": 1.30', '"cost_ratio": 13.0', T),
    ("canary: a breach does not roll back", R, "    if breaches:", "    if False:", T),
    ("drift: the PSI limit is 20", R, "PSI_LIMIT = 0.20", "PSI_LIMIT = 20.0", T),
    ("drift: the PSI log ratio is inverted", R, "math.log(qi / ri)", "math.log(ri / qi)", T),
    ("judge: kappa omits the chance term for the negative class", R, "pe = pa * pb + (1 - pa) * (1 - pb)", "pe = pa * pb", T),
    ("judge: the kappa drop test is inverted", R, "ref_kappa - cur_kappa > KAPPA_DROP", "ref_kappa - cur_kappa < KAPPA_DROP", T),
    ("judge: drift is never reported", R, "return cur_kappa < KAPPA_FLOOR or ref_kappa - cur_kappa > KAPPA_DROP", "return False", T),
    ("judge: drift fires above the floor", R, "cur_kappa < KAPPA_FLOOR or", "cur_kappa > KAPPA_FLOOR or", T),
    ("stream: the Page-Hinkley comparison is flipped", R, "m - low > threshold", "m - low < threshold", T),
    ("stream: the Page-Hinkley delta is dropped", R, "m += x - total / (i + 1) - delta", "m += x - total / (i + 1)", T),
    ("stream: the Page-Hinkley min_n is ignored", R, "i + 1 >= min_n and ", "", T),
    ("stream: the Page-Hinkley minimum is never tracked", R, "low = min(low, m)", "low = 0.0", T),
    ("chain: an edited entry body passes", R, 'e["prev"] != prev or e["hash"] != entry_hash(i, e["event"], e["data"], prev):', 'e["prev"] != prev:', T),
    ("chain: the first bad index is off by one", R, "return False, i", "return False, i + 1", T),
    ("chain: the genesis hash is 63 characters", R, 'prev = a[-1]["hash"] if a else "0" * 64', 'prev = a[-1]["hash"] if a else "0" * 63', T),
    ("chain: entries hash their keys unsorted", R, "sha(json.dumps([seq, event, data, prev], sort_keys=True))", "sha(json.dumps([seq, event, data, prev], sort_keys=False))", T),
    ("evaluate: a tampered log reads intact", E, '"tampered" if not ok else "intact"', '"tampered" if ok else "intact"', T),
    ("evaluate: drift alerts below the limit", E, "rm.psi(ref, cur) > rm.PSI_LIMIT", "rm.psi(ref, cur) < rm.PSI_LIMIT", T),
    ("evaluate: a missed plant still exits 0", E, "return 0 if ok else 1", "return 0", T),
    ("evaluate: either count passes the run", E, "c == len(pl) and p == len(ct)", "c == len(pl) or p == len(ct)", T),
    ("evaluate: the regressed version skips the gate", E, 'if not rm.gate(OFFLINE["v1"], OFFLINE[cand]):', "if False:", T),
]


def pytest_rc(tree, test):
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", test],
                           cwd=tree, capture_output=True, timeout=TIMEOUT,
                           env={"PYTHONDONTWRITEBYTECODE": "1", "PATH": "/usr/bin:/bin"})
    except subprocess.TimeoutExpired:
        return 124                                      # a mutant that hangs the tests is caught
    return r.returncode


def fresh(tmp, name):
    dst = pathlib.Path(tmp) / name
    shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
    return dst


def main():
    killed = 0
    tests = sorted({m[4] for m in MUTANTS})
    with tempfile.TemporaryDirectory() as tmp:
        for t in tests:
            if pytest_rc(fresh(tmp, "control-" + pathlib.Path(t).stem), t) != 0:
                print(f"control FAIL {t}"); return 1
        print(f"control {len(tests)}/{len(tests)} test files pass unmodified")
        for i, (name, f, old, new, test) in enumerate(MUTANTS):
            tree = fresh(tmp, f"m{i}")
            src = (tree / f).read_text()
            if src.count(old) != 1:
                print(f"mutant {name}: pattern matched {src.count(old)} times, want 1"); return 1
            (tree / f).write_text(src.replace(old, new, 1))
            red = pytest_rc(tree, test) != 0
            killed += red
            print(f"{'RED ' if red else 'LIVE'} {name}")
    print(f"mutants killed {killed}/{len(MUTANTS)}")
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
