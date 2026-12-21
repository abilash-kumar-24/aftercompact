"""v2: the strong_baseline summary, plus a ledger of rules and failed attempts kept by code.

Why (from the v1 results): the 7B model writes good free-text summaries, but it misses or
rewrites away rules and failed attempts, and a two-part output format is too much for it.
So a second, narrow call lists only rules (verbatim) and things that were tried and failed.
Code accumulates that ledger across handoffs and never rewords or drops it. Any ledger item
the summary doesn't already cover goes on top of the note, phrased as an instruction.
Two model calls per handoff (strong_baseline: 1, structured: 3).

Tried on dev and dropped: a summary that leaves rules and failures entirely to the ledger
(kept fewer decisions and exact details).
"""
import re

from ..grader import norm, parse_json
from ..models import complete, est_tokens
from .baselines import BUDGET_LINE, STRONG, cap, render

LEDGER = """Read these conversation turns and list exactly two kinds of things:
1. "rules": standing rules or constraints the user set for the work (never / always / must / only / don't). Copy the user's exact words.
2. "failed": approaches that were actually tried and did not work, each with why. Not ideas the user dropped before trying them.
Return only JSON: {"rules": ["..."], "failed": [{"tried": "...", "why": "..."}]}. Use empty lists if there are none."""

HEADING = "## Always apply (rules, and approaches that already failed)"
STOP = set("that this with from they them were have will been would should into only just than then what when "
           "your ours their about after before every never always because tried failed".split())


def _tokens(s):
    return [t.strip(".:-/") for t in re.findall(r"[\w.\-/:@]+", norm(s))]


def _words(s):
    return [w for w in _tokens(s) if len(w) > 3 and w not in STOP]


def covered(item, text):
    """Most of the item's content words already appear in text."""
    w, t = _words(item), set(_tokens(text))
    return bool(w) and sum(x in t for x in w) / len(w) >= 0.6


def _items(d, min_rule_words=0, why_words=0):
    rules = [f"RULE: {r.strip()}" for r in d.get("rules") or []
             if isinstance(r, str) and r.strip() and len(_words(r)) >= min_rule_words]
    ok = [f for f in d.get("failed") or [] if isinstance(f, dict) and isinstance(f.get("tried"), str) and f["tried"].strip()]
    if why_words:  # short form: "DON'T RETRY: X - first few words of why"
        failed = [f"DON'T RETRY: {f['tried'].strip()} - {' '.join(str(f.get('why') or '').split()[:why_words]) or 'failed'}"
                  for f in ok]
    else:
        failed = [f"DON'T RETRY: {f['tried'].strip()} (it failed: {str(f.get('why') or '').strip() or 'see summary'})"
                  for f in ok]
    return rules + failed


def _block(items):
    return "\n".join([HEADING] + [f"- {x}" for x in items]) if items else ""


def compact(model, state, new_turns, turns_so_far, budget, min_rule_words=0, why_words=0):
    st = state or {"ledger": [], "summary": "", "shown": []}
    r = complete(model, [{"role": "system", "content": LEDGER}, {"role": "user", "content": render(new_turns)}],
                 tag="ledger", max_tokens=600, json_mode=True)
    ledger, have = list(st["ledger"]), {norm(x) for x in st["ledger"]}
    for x in _items(parse_json(r["text"]), min_rule_words, why_words):
        if norm(x) not in have:
            ledger.append(x)
            have.add(norm(x))

    # Leave room for the block, guessing it'll be about as big as last time's.
    room = max(budget - est_tokens(_block(st["shown"])) - 4, budget // 2)
    # Only the summary goes back in, never the block, or the model copies the block into the summary.
    user = (f"PREVIOUS SUMMARY:\n{st['summary']}\n\n" if st["summary"] else "") + f"NEW TURNS:\n{render(new_turns)}"
    s = complete(model, [{"role": "system", "content": STRONG + BUDGET_LINE.format(budget=room, words=room * 3 // 4)},
                         {"role": "user", "content": user}], tag="compact", max_tokens=budget * 2)["text"].strip()

    missing = [x for x in ledger if not covered(x.split(": ", 1)[1], s)]
    # ponytail: if the backfill alone is over budget, the oldest failed attempts go first, then oldest rules
    while missing and est_tokens(_block(missing)) > budget - budget // 4:
        missing.pop(next((i for i, x in enumerate(missing) if x.startswith("DON'T")), 0))
    block = _block(missing)
    s = cap(s, budget - est_tokens(block) - 2)
    return (f"{block}\n\n{s}" if block else s), {"ledger": ledger, "summary": s, "shown": missing}


def compact_v2(model, state, new_turns, turns_so_far, budget):
    """guarded, minus junk rules. llama 8B echoes the prompt's keyword list back as rules
    ("RULE: never", "RULE: must"); they're never "covered", so they sat in half its notes for good
    and pushed exact values out. A rule needs at least 2 content words."""
    return compact(model, state, new_turns, turns_so_far, budget, min_rule_words=2)


def compact_v3(model, state, new_turns, turns_so_far, budget):
    """guarded_v2 with a smaller block: "why it failed" was 41% of it, so keep its first 6 words."""
    return compact(model, state, new_turns, turns_so_far, budget, min_rule_words=2, why_words=6)
