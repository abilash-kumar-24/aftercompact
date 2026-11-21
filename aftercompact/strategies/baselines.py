"""Reference points (none, full) and rival strategies (truncate, naive, strong_baseline).

Every strategy: fn(model, state, new_turns, turns_so_far, budget) -> (note, state).
It sees conversation turns only - never facts or probes.
"""
from ..models import complete, est_tokens


def render(turns):
    return "\n\n".join(f"{t['role'].upper()}: {t['content']}" for t in turns)


def cap(text, budget):
    """Hard size limit, applied to every strategy alike so bigger notes can't win by size."""
    # ponytail: cut at chars, not tokens; fine while est_tokens is chars/4 too
    return text if est_tokens(text) <= budget else text[: budget * 4]


def none(model, state, new_turns, turns_so_far, budget):
    """Floor: no memory at all. Catches probes answerable by guessing."""
    return "", None


def full(model, state, new_turns, turns_so_far, budget):
    """Ceiling: the whole transcript, no budget. A probe that fails here is a broken probe."""
    return render(turns_so_far), None


def truncate(model, state, new_turns, turns_so_far, budget):
    """Keep the most recent turns that fit the budget."""
    kept, size = [], 0
    for t in reversed(turns_so_far):
        size += est_tokens(render([t])) + 1
        if size > budget:
            break
        kept.insert(0, t)
    return cap(render(kept or turns_so_far[-1:]), budget), None


BUDGET_LINE = "\n\nKeep it under {budget} tokens (about {words} words)."

NAIVE = "Summarize this conversation."

STRONG = """You are writing the handoff memory for an AI assistant whose conversation history is about to be deleted. Afterwards the assistant will see ONLY what you write, and must continue the work as if it remembered everything.

You get the previous summary (if any) and the new turns since then. Write one updated, self-contained summary that replaces the previous one.

Preserve, in priority order:
1. Standing rules and constraints the user set. Keep their exact wording, including never/always/must conditions and exceptions. They stay in force until the user lifts them.
2. The current state of the work and the next steps.
3. Facts that changed: give the latest value as current, and name the outdated value explicitly as outdated so it is never reused.
4. Exact details, verbatim: numbers, amounts, dates, times, names, IDs, codes, file paths, commands, URLs, error messages.
5. Approaches that were tried and failed, and why, so they are not retried.
6. Decisions made, each with its reason.

Drop: small talk, raw logs (keep only the key lines and values), ideas the user abandoned or retracted, and resolved items with no future relevance.
Carry forward everything still relevant from the previous summary; older items do not lose importance just because the new turns don't mention them.
Be dense: short bullet points under headings, no filler."""


def _summarize(system, model, state, new_turns, budget):
    user = (f"PREVIOUS SUMMARY:\n{state}\n\n" if state else "") + f"NEW TURNS:\n{render(new_turns)}"
    r = complete(model, [{"role": "system", "content": system + BUDGET_LINE.format(budget=budget, words=budget * 3 // 4)},
                         {"role": "user", "content": user}],
                 tag="compact", max_tokens=budget * 2)
    note = cap(r["text"], budget)
    return note, note


def naive(model, state, new_turns, turns_so_far, budget):
    return _summarize(NAIVE, model, state, new_turns, budget)


def strong_baseline(model, state, new_turns, turns_so_far, budget):
    return _summarize(STRONG, model, state, new_turns, budget)
