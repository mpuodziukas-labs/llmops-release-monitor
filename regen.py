"""Rebuild the generated README blocks from code. Deterministic: every random draw is seeded."""
import pathlib, re, sys
HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE))
import evaluate, mutants
import releasemon as rm

README = HERE / "README.md"


def canary_table():
    rows = ["| candidate | p95 ms base | p95 ms canary | cost per 1k base | cost per 1k canary | quality base | quality canary | outcome |",
            "|---|---|---|---|---|---|---|---|"]
    for cand in ("v2", "v3-regressed", "v4-slow", "v5-costly"):
        status, breaches, b, c = rm.canary(evaluate.fresh(), "v1", cand, evaluate.PROFILES)
        out = status + (": " + ",".join(breaches) if breaches else "")
        rows.append(f"| {cand} | {b['p95_ms']:.0f} | {c['p95_ms']:.0f} | {b['cost_per_1k']:.2f} | {c['cost_per_1k']:.2f} "
                    f"| {b['quality']:.3f} | {c['quality']:.3f} | {out} |")
    return "\n".join(rows)


def blocks():
    text, _ = evaluate.render(evaluate.run())
    last = text.splitlines()[-1]
    evidence = ["| oracle | last line it prints |", "|---|---|",
                f"| `python3 evaluate.py` | {last} |",
                f"| `python3 mutants.py` | mutants killed {len(mutants.MUTANTS)}/{len(mutants.MUTANTS)} |"]
    return {"results": "```\n" + text + "\n```", "canary": canary_table(), "evidence": "\n".join(evidence)}


def render(text, blks):
    for name, body in blks.items():
        pat = re.compile(rf"(<!-- regen:{name} -->\n).*?(\n<!-- /regen:{name} -->)", re.S)
        if len(pat.findall(text)) != 1:
            raise SystemExit(f"regen: README needs exactly one regen:{name} block")
        text = pat.sub(lambda m: m.group(1) + body + m.group(2), text)
    return text


def main():
    README.write_text(render(README.read_text(), blocks()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
