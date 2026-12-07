import contextlib, io, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import evaluate, releasemon as rm


def run_main():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = evaluate.main()
    return code, buf.getvalue()


class Mutant:
    """Break one detector inside the block, restore on exit."""
    def __init__(self, name, value):
        self.name, self.value = name, value

    def __enter__(self):
        self.orig = getattr(rm, self.name)
        setattr(rm, self.name, self.value)

    def __exit__(self, *a):
        setattr(rm, self.name, self.orig)


class Units(unittest.TestCase):
    def test_kappa_by_hand(self):
        # po=0.8, pa=pb=0.6 -> pe=0.52 -> kappa=(0.8-0.52)/0.48
        a = [1] * 6 + [0] * 4
        b = [1] * 5 + [0, 1] + [0] * 3
        self.assertAlmostEqual(rm.cohen_kappa(a, b), (0.8 - 0.52) / 0.48, places=9)
        self.assertEqual(rm.cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]), 1.0)

    def test_psi_identical_is_zero(self):
        x = rm.score_window(8, 2, 2000, 1)
        self.assertAlmostEqual(rm.psi(x, x), 0.0, places=6)

    def test_gate_tolerance_boundary(self):
        self.assertTrue(rm.gate({"quality": 0.90}, {"quality": 0.895}))
        self.assertFalse(rm.gate({"quality": 0.90}, {"quality": 0.88}))

    def test_chain_detects_edit_and_delete(self):
        a = evaluate.fresh().state["audit"]
        self.assertEqual(rm.verify_chain(a), (True, None))
        self.assertFalse(rm.verify_chain(a[:1] + a[2:])[0])
        a[1]["data"]["model"] = "other"
        self.assertEqual(rm.verify_chain(a), (False, 1))

    def test_deterministic(self):
        self.assertEqual(run_main(), run_main())

    def test_subprocess_under_60s(self):
        r = subprocess.run([sys.executable, "evaluate.py"], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.strip().endswith("7/7 planted failures caught, 4/4 controls passed"))

    def test_readme_matches_output(self):
        readme = (ROOT / "README.md").read_text()
        self.assertIn(run_main()[1].rstrip("\n"), readme)


class Regen(unittest.TestCase):
    def test_readme_generated_blocks_are_a_fixed_point(self):
        import regen
        readme = (ROOT / "README.md").read_text()
        self.assertEqual(regen.render(readme, regen.blocks()), readme)


class PageHinkley(unittest.TestCase):
    def stream(self, seed, *segs):
        return rm.gauss_stream(list(segs), seed)

    def test_catches_shift_within_50(self):
        i = rm.page_hinkley(self.stream(11, (200, 0.20, 0.03), (200, 0.35, 0.03)), 0.05, 0.3, 30)
        self.assertIsNotNone(i)
        self.assertTrue(200 <= i < 250, i)

    def test_stable_stream_no_alarm(self):
        for seed in (1, 2, 3):
            self.assertIsNone(rm.page_hinkley(self.stream(seed, (1000, 0.20, 0.03)), 0.05, 0.3, 30))

    def test_empty_and_min_n(self):
        self.assertIsNone(rm.page_hinkley([], 0.05, 0.3, 30))
        early = [0.2] * 5 + [0.9] * 10
        self.assertIsNotNone(rm.page_hinkley(early, 0.05, 0.3, 1))
        self.assertIsNone(rm.page_hinkley(early, 0.05, 0.3, 100))

    def test_by_hand(self):
        # xs=[1,1,3], delta .5: i0 m=-.5, i1 m=-1 (M=-1), i2 mean=5/3, m=-1+(3-5/3-.5)=-1/6, m-M=5/6
        self.assertEqual(rm.page_hinkley([1, 1, 3], 0.5, 0.8, 1), 2)
        self.assertIsNone(rm.page_hinkley([1, 1, 3], 0.5, 0.84, 1))


class Mutants(unittest.TestCase):
    def missed(self, name, value):
        with Mutant(name, value):
            code, out = run_main()
        self.assertEqual(code, 1, out)
        self.assertEqual(run_main()[0], 0)  # restored, GREEN again
        return [l for l in out.splitlines() if l.endswith("MISS")]

    def test_gate_always_promotes(self):
        self.assertTrue(any("regressed" in r for r in self.missed("gate", lambda *a, **k: True)))

    def test_slo_never_breaches(self):
        rows = self.missed("slo_breaches", lambda *a: [])
        self.assertTrue(any("latency" in r for r in rows) and any("cost" in r for r in rows))

    def test_psi_blind(self):
        self.assertTrue(any("drift window" in r for r in self.missed("psi", lambda *a, **k: 0.0)))

    def test_kappa_blind(self):
        self.assertTrue(any("judge drifts" in r for r in self.missed("judge_drifted", lambda *a: False)))

    def test_chain_blind(self):
        self.assertTrue(any("tampered" in r for r in self.missed("verify_chain", lambda e: (True, None))))

    def test_false_alarm_fails_control(self):
        self.assertTrue(any("stable production" in r for r in self.missed("psi", lambda *a, **k: 9.9)))

    def test_page_hinkley_blind(self):
        self.assertTrue(any("streaming" in r for r in self.missed("page_hinkley", lambda *a, **k: None)))

    def test_page_hinkley_always_alarms(self):
        self.assertTrue(any("streaming" in r for r in self.missed("page_hinkley", lambda *a, **k: 0)))

    def test_exit_code_one_in_subprocess(self):
        code = "import sys, evaluate, releasemon as rm; rm.psi = lambda *a, **k: 0.0; sys.exit(evaluate.main())"
        r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)


if __name__ == "__main__":
    unittest.main()
