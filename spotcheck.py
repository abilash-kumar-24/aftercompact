#!/usr/bin/env python3
"""Check the LLM judge against a human.

  python spotcheck.py export results/<run>.json        # writes results/spotcheck.csv
  # open the CSV, fill the human_pass column with y or n
  python spotcheck.py score results/spotcheck.csv      # agreement + Cohen's kappa
"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

COLS = ["scenario", "strategy", "handoff", "probe", "kind", "fact_type", "prompt", "reference",
        "response", "judge_pass", "judge_reason", "human_pass"]


def export(raw, n, out):
    judged = [p for p in json.loads(Path(raw).read_text())["probes"] if p["method"] == "judge"]
    groups = defaultdict(list)
    for p in judged:
        groups[(p["strategy"], p["kind"])].append(p)
    rng = random.Random(0)
    for g in groups.values():
        rng.shuffle(g)
    picked, keys = [], sorted(groups)
    while len(picked) < n and any(groups.values()):  # round-robin so every strategy x kind shows up
        for k in keys:
            if groups[k] and len(picked) < n:
                picked.append(groups[k].pop())
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, COLS)
        w.writeheader()
        for p in picked:
            w.writerow({c: p.get(c, "") for c in COLS} | {"judge_pass": "y" if p["pass"] else "n", "judge_reason": p["reason"]})
    print(f"wrote {len(picked)} items to {out}; fill human_pass with y/n, then: python spotcheck.py score {out}")


def kappa(pairs):
    """pairs: list of (judge_bool, human_bool) -> (agreement, cohen_kappa)."""
    n = len(pairs)
    po = sum(j == h for j, h in pairs) / n
    pj, ph = sum(j for j, _ in pairs) / n, sum(h for _, h in pairs) / n
    pe = pj * ph + (1 - pj) * (1 - ph)
    return po, (po - pe) / (1 - pe) if pe < 1 else float("nan")


def score(path):
    yes = lambda v: v.strip().lower() in ("y", "yes", "1", "true", "pass")
    rows = [r for r in csv.DictReader(open(path)) if r["human_pass"].strip()]
    if not rows:
        raise SystemExit("no human_pass values filled in yet")
    agree, k = kappa([(yes(r["judge_pass"]), yes(r["human_pass"])) for r in rows])
    print(f"{len(rows)} items  agreement {agree:.0%}  Cohen's kappa {k:.2f}")
    for r in rows:
        if yes(r["judge_pass"]) != yes(r["human_pass"]):
            print(f"  disagree: {r['scenario']}/{r['probe']} {r['strategy']} h{r['handoff']}: judge={r['judge_pass']} human={r['human_pass']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("raw")
    e.add_argument("--n", type=int, default=20)
    e.add_argument("--out")
    s = sub.add_parser("score")
    s.add_argument("csv")
    a = ap.parse_args()
    if a.cmd == "export":
        export(a.raw, a.n, a.out or str(Path(a.raw).parent / "spotcheck.csv"))
    else:
        score(a.csv)
