#!/usr/bin/env python3
"""AfterCompact: measure what survives repeated context compaction.

  python run.py --model qwen2.5:7b-instruct --strategies all
  python run.py --model qwen2.5:7b-instruct --sample      # 2 scenarios, 1 handoff
  python run.py --model fake --sample                     # offline smoke test
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()

from aftercompact import models, report, runner, scenarios  # noqa: E402
from aftercompact.strategies import STRATEGIES  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default=os.getenv("AFTERCOMPACT_MODEL"),
                    help="model that compacts and answers probes (env AFTERCOMPACT_MODEL); 'fake' runs offline")
    ap.add_argument("--judge-model", default=os.getenv("AFTERCOMPACT_JUDGE_MODEL"),
                    help="model that grades free-text answers (env AFTERCOMPACT_JUDGE_MODEL; default: --model)")
    ap.add_argument("--strategies", default="all", help=f"comma list or 'all': {','.join(STRATEGIES)}")
    ap.add_argument("--scenarios", default="all", help="comma list of scenario ids or 'all'")
    ap.add_argument("--split", choices=["dev", "test", "all"], default="all",
                    help="dev = tuning set, test = frozen set to report on (default all)")
    ap.add_argument("--sample", action="store_true", help="cheap check: first 2 scenarios, first handoff only")
    ap.add_argument("--budget", type=int, default=int(os.getenv("AFTERCOMPACT_BUDGET", "400")),
                    help="max note size in tokens, same for every strategy (default 400)")
    ap.add_argument("--out", help="output dir (default results/, or results/sample/ with --sample)")
    a = ap.parse_args()

    if not a.model:
        ap.error("--model is required (or set AFTERCOMPACT_MODEL in .env)")
    strategies = list(STRATEGIES) if a.strategies == "all" else a.strategies.split(",")
    unknown = set(strategies) - set(STRATEGIES)
    if unknown:
        ap.error(f"unknown strategies: {sorted(unknown)}")
    scns = scenarios.load_all("scenarios", None if a.scenarios == "all" else a.scenarios.split(","))
    if a.split != "all":
        scns = [s for s in scns if s.get("split", "dev") == a.split]
    if a.sample:
        scns = scns[:2]
    out = a.out or ("results/sample" if a.sample else "results")
    judge = a.judge_model or a.model

    print(f"model={a.model} judge={judge} budget={a.budget} scenarios={len(scns)} strategies={len(strategies)}")
    res = runner.run(scns, strategies, a.model, judge, a.budget, a.sample)

    os.makedirs(out, exist_ok=True)
    raw = os.path.join(out, f"{datetime.now():%Y%m%d-%H%M%S}_{re.sub(r'[^A-Za-z0-9.-]+', '-', a.model)}.json")
    with open(raw, "w") as f:
        json.dump(res, f, indent=1)
    report.write(res, out)
    print(f"\nraw: {raw}\nsummary: {out}/summary.md\nchart: {out}/decay.png")
    if models.usage["errors"]:
        print(f"WARNING: {models.usage['errors']} model call(s) errored and were recorded as empty answers")


if __name__ == "__main__":
    sys.exit(main())
