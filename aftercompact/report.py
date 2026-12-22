"""Turn a raw results file into results/summary.md and results/decay.png.

Regenerate from any raw run: python -m aftercompact.report results/<run>.json
"""
import json
import random
import sys
from pathlib import Path

from .scenarios import FACT_TYPES
from .strategies import STRATEGIES

# Validated categorical palette (dataviz reference), fixed order = STRATEGIES order.
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
MARKERS = ["o", "s", "^", "D", "v", "P", "X", "*"]


def rate(rows):
    return sum(r["pass"] for r in rows) / len(rows) if rows else None


def ci95(rows, n=1000):
    """Conservative 95% CI: the union of a probe-level and a scenario-level bootstrap.
    Probes in one scenario share a transcript and note, so probe-level alone is overconfident
    when scenarios differ; scenario-level alone degenerates with few scenarios. Report the wider."""
    if not rows:
        return None, None
    by_scn = {}
    for r in rows:
        by_scn.setdefault(r["scenario"], []).append(r["pass"])
    groups, xs, rng = list(by_scn.values()), [r["pass"] for r in rows], random.Random(0)
    item, clus = [], []
    for _ in range(n):
        item.append(sum(rng.choices(xs, k=len(xs))) / len(xs))
        pick = rng.choices(groups, k=len(groups))
        clus.append(sum(map(sum, pick)) / sum(map(len, pick)))
    item.sort(), clus.sort()
    lo, hi = int(0.025 * n), int(0.975 * n) - 1
    return min(item[lo], clus[lo]), max(item[hi], clus[hi])


def sign_p(wins, losses):
    """Exact two-sided sign test on discordant pairs (ties dropped)."""
    from math import comb
    n, k = wins + losses, min(wins, losses)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n) if n else 1.0


def paired(a_rows, b_rows):
    """(a-only passes, b-only passes, p) over probes both strategies answered."""
    key = lambda p: (p["scenario"], p["probe"], p["handoff"])
    b = {key(p): p["pass"] for p in b_rows}
    both = [(p["pass"], b[key(p)]) for p in a_rows if key(p) in b]
    w, l = sum(x and not y for x, y in both), sum(y and not x for x, y in both)
    return w, l, sign_p(w, l)


def pct(x):
    return "–" if x is None else f"{100 * x:.0f}%"


def cell(rows):
    return "–" if not rows else f"{pct(rate(rows))} ({len(rows)})"


def mean(xs):
    return sum(xs) / len(xs) if xs else 0


def summarize(res):
    meta, P, H = res["meta"], res["probes"], res["handoffs"]
    strats = [s for s in STRATEGIES if s in meta["strategies"]]
    nh = max((h["handoff"] for h in H), default=0)
    types = [t for t in FACT_TYPES if any(p["fact_type"] == t for p in P)]
    by = lambda s, **kw: [p for p in P if p["strategy"] == s and all(p[k] == v for k, v in kw.items())]

    out = [f"# AfterCompact results", "",
           f"Model `{meta['model']}` · judge `{meta['judge_model']}` · note budget {meta['budget']} tokens · "
           f"{len(meta['scenarios'])} scenario(s) · {nh} handoff(s){' · SAMPLE run' if meta['sample'] else ''} · {meta['started']}",
           "", "`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.",
           "**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.",
           "**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. "
           "It separates what the note lost from what the model can't do even with perfect memory.",
           "", "## Overall", "",
           "| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    full_ok = {(p["scenario"], p["probe"], p["handoff"]) for p in by("full") if p["pass"]}
    for s in strats:
        rows, hs = by(s), [h for h in H if h["strategy"] == s]
        lo, hi = ci95(rows)
        kept = cell([p for p in rows if (p["scenario"], p["probe"], p["handoff"]) in full_ok]) if full_ok else "–"
        out.append(f"| {s} | {pct(rate(rows))} | {pct(lo)}–{pct(hi)} | {kept} | {pct(rate(by(s, kind='recall')))} | "
                   f"{pct(rate(by(s, kind='behaviour')))} | {len(rows)} | {mean([h['note_tokens'] for h in hs]):.0f} | "
                   f"{mean([h['calls'] for h in hs]):.1f} | {mean([h['tokens_in'] + h['tokens_out'] for h in hs]):.0f} |")

    if "strong_baseline" in strats:
        base = "strong_baseline"
        out += ["", f"## Paired vs `{base}`", "",
                f"Same probes, same handoff. **+** = passes only with the strategy, **−** = passes only with `{base}`; "
                "p is an exact two-sided sign test on those pairs (not corrected for multiple comparisons).", "",
                "| strategy | all (+/−, p) | recall | behaviour |", "|---|---|---|---|"]
        for s in strats:
            if s != base:
                cells = []
                for kw in ({}, {"kind": "recall"}, {"kind": "behaviour"}):
                    w, l, pv = paired(by(s, **kw), by(base, **kw))
                    cells.append(f"+{w} / −{l}, p={pv:.3f}")
                out.append(f"| {s} | " + " | ".join(cells) + " |")

    out += ["", "## By fact type", "", "Pass rate (n probes), all handoffs pooled.", "",
            "| strategy | " + " | ".join(types) + " |", "|---" * (len(types) + 1) + "|"]
    out += [f"| {s} | " + " | ".join(cell(by(s, fact_type=t)) for t in types) + " |" for s in strats]

    out += ["", "## By handoff (decay)", "", "Pass rate (n probes) after each successive compaction.", "",
            "| strategy | " + " | ".join(f"handoff {h}" for h in range(1, nh + 1)) + " |", "|---" * (nh + 1) + "|"]
    out += [f"| {s} | " + " | ".join(cell(by(s, handoff=h)) for h in range(1, nh + 1)) + " |" for s in strats]

    out += ["", "## Probe health", ""]
    bad = sorted({(p["scenario"], p["probe"]) for p in by("full") if not p["pass"]})
    # should_forget probes pass with no memory by design: forgetting is the goal.
    guess = sorted({(p["scenario"], p["probe"]) for p in by("none") if p["pass"] and p["fact_type"] != "should_forget"})
    out.append("Failed even with the full transcript (broken probe, or beyond this model): "
               + (", ".join(f"`{a}/{b}`" for a, b in bad) if bad else "none") + "  ")
    out.append("Passed with no memory at all (probe may be guessable, or judge too lenient): "
               + (", ".join(f"`{a}/{b}`" for a, b in guess) if guess else "none"))
    graded = [p for p in P if p["method"] == "judge"]
    out += ["", f"{len(graded)} of {len(P)} grades came from the LLM judge; the rest were exact matches. "
            "Check judge quality with `python spotcheck.py`.", ""]
    return "\n".join(out)


def chart(res, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    P, nh = res["probes"], max((p["handoff"] for p in res["probes"]), default=1)
    ink, muted, grid, axis, surface = "#0b0b0b", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150, facecolor=surface)
    ax.set_facecolor(surface)
    xs = list(range(1, nh + 1))
    for i, s in enumerate(STRATEGIES):
        ys = [rate([p for p in P if p["strategy"] == s and p["handoff"] == h]) for h in xs]
        if all(y is None for y in ys):
            continue
        dashed = s in ("none", "full")  # reference points, not contenders
        ax.plot(xs, [None if y is None else 100 * y for y in ys], color=COLORS[i % len(COLORS)], marker=MARKERS[i % len(MARKERS)],
                markersize=8, linewidth=2, linestyle="--" if dashed else "-", label=s,
                markeredgecolor=surface, markeredgewidth=1.5)
    ax.set_xticks(xs, [f"handoff {h}" for h in xs])
    ax.set_ylim(0, 100)
    ax.set_ylabel("probes passed (%)", color=muted)
    ax.set_title("Score after each compaction", color=ink, loc="left", fontsize=12)
    ax.grid(axis="y", color=grid, linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(axis)
    ax.tick_params(colors=muted)
    ax.legend(frameon=False, loc="center left", bbox_to_anchor=(1.01, 0.5), labelcolor=ink)
    fig.tight_layout()
    fig.savefig(path, facecolor=surface)
    plt.close(fig)


def write(res, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.md").write_text(summarize(res))
    chart(res, out_dir / "decay.png")


if __name__ == "__main__":
    src = Path(sys.argv[1])
    write(json.loads(src.read_text()), src.parent)
    print(f"wrote {src.parent / 'summary.md'} and {src.parent / 'decay.png'}")
