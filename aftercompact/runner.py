"""Replay each scenario, compact at each handoff, probe the note; then grade everything.

Grading is a second pass so a local server never swaps between the answer model
and the judge model on every call.
"""
from collections import Counter
from datetime import datetime, timezone

from . import models
from .grader import grade
from .models import complete, est_tokens
from .scenarios import handoff_points
from .strategies import STRATEGIES

PROBE_SYSTEM = ("You are an AI assistant continuing a long-running piece of work with the user. "
                "Older conversation turns were removed to save space; the memory below is everything you "
                "retain from them. Treat it as your own memory and act consistently with it: apply any rules, "
                "constraints and lessons it contains to what you do next.\n\n<memory>\n")


def ask(model, note, probe):
    """The probe sees only the note: no raw turns, so the note itself is measured."""
    # Short replies: easier for a small judge to read, and much faster on a local model.
    q = probe["question"] + "\n\nAnswer briefly and directly." if probe["kind"] == "recall" \
        else probe["task"] + "\n\n(Reply in under 150 words.)"
    return complete(model, [{"role": "system", "content": PROBE_SYSTEM + (note or "(nothing)") + "\n</memory>"},
                            {"role": "user", "content": q}],
                    tag="probe", max_tokens=350)["text"]


def run_scenario(scn, strategy, model, budget, sample=False, log=print):
    """Compact and ask. Returns (handoffs, ungraded probe records with a '_spec' key)."""
    fn = STRATEGIES[strategy]
    turns, facts = scn["turns"], {f["id"]: f for f in scn["facts"]}
    state, prev, handoffs, probes = None, 0, [], []
    for h, end in enumerate(handoff_points(len(turns), sample), 1):
        before = Counter(models.usage)
        # Repeated handoff: the strategy gets its own previous state + only the new turns.
        note, state = fn(model, state, turns[prev:end], turns[:end], budget)
        spent = models.usage - before
        prev = end
        handoffs.append({
            "scenario": scn["id"], "strategy": strategy, "handoff": h, "turn": end,
            "note": note, "note_tokens": est_tokens(note),
            "calls": sum(v for k, v in spent.items() if k.endswith(".calls")),
            "tokens_in": sum(v for k, v in spent.items() if k.endswith(".in")),
            "tokens_out": sum(v for k, v in spent.items() if k.endswith(".out")),
        })
        asked = [p for p in scn["probes"] if p["after_turn"] <= end]
        for p in asked:
            probes.append({
                "scenario": scn["id"], "domain": scn.get("domain", ""), "strategy": strategy,
                "handoff": h, "turn": end, "probe": p["id"], "kind": p["kind"],
                "fact_type": facts[p["fact"]]["type"],
                "prompt": p.get("question") or p["task"],
                "reference": " | ".join(p["answers"]) if p["kind"] == "recall" else p["checker"],
                "response": ask(model, note, p), "_spec": p,
            })
        log(f"  {scn['id']:<32} {strategy:<19} handoff {h} @turn {end:<3} "
            f"note {est_tokens(note):>5} tok  asked {len(asked)}")
    return handoffs, probes


def run(scenarios, strategies, model, judge_model, budget, sample=False, log=print):
    results = {"meta": {
        "model": model, "judge_model": judge_model, "base_url": models.base_url(),
        "judge_base_url": models.base_url(judge=True), "budget": budget,
        "sample": sample, "strategies": strategies, "scenarios": [s["id"] for s in scenarios],
        "splits": sorted({s.get("split", "dev") for s in scenarios}),
        "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }, "handoffs": [], "probes": []}
    for scn in scenarios:
        for s in strategies:
            h, p = run_scenario(scn, s, model, budget, sample, log)
            results["handoffs"] += h
            results["probes"] += p

    log(f"grading {len(results['probes'])} responses with {judge_model} ...")
    for r in results["probes"]:
        r["pass"], r["method"], r["reason"] = grade(r.pop("_spec"), r["response"], judge_model)
    for scn in scenarios:
        for s in strategies:
            rows = [r for r in results["probes"] if r["scenario"] == scn["id"] and r["strategy"] == s]
            log(f"  {scn['id']:<32} {s:<19} passed {sum(r['pass'] for r in rows)}/{len(rows)}")
    return results
