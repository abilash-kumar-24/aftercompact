"""Ours: a typed handoff note, merged by code, plus a survival check.

The model never rewrites the old note. It returns a small JSON *delta* (new rules,
decisions, failures, exact details, changed facts, ids to remove, new current state).
Code merges the delta, so carried-over items can't drift or get reworded across
repeated handoffs. Rules are kept verbatim and never removed.

Survival check: before the old turns are dropped, the model writes a quiz from those
turns; any rule / exact detail / changed fact whose answer is missing from the note
triggers one retry with feedback.
"""
import copy
import re

from ..grader import contains, norm, parse_json
from ..models import complete, est_tokens
from .baselines import render as render_turns

# (state key, id prefix, heading). Render order.
SECTIONS = [("rules", "R", "Rules (verbatim, always in force)"),
            ("changes", "C", "Changed Facts (use the NEW value; old values are superseded)"),
            ("exact", "E", "Exact Details (verbatim)"),
            ("failed", "F", "Tried & Failed (do not retry)"),
            ("decisions", "D", "Decisions (+ reason)")]
# Over budget: drop oldest items from these sections, in this order.
EVICT = ("decisions", "failed", "exact", "changes", "rules")


def empty():
    return {"rules": [], "changes": [], "exact": [], "failed": [], "decisions": [], "state": ""}


def render(st):
    out = []
    for key, prefix, title in SECTIONS:
        if key == "changes" and st["state"]:
            out += ["## Current State", st["state"]]
        if st[key]:
            out.append(f"## {title}")
            for i, it in enumerate(st[key], 1):
                text = f"{it['what']}: {it['new']} (was {it['old']}: SUPERSEDED, do not use)" if key == "changes" else it
                out.append(f"- {prefix}{i}: {text}")
    return "\n".join(out)


def _strs(x):
    x = [x] if isinstance(x, str) else x if isinstance(x, list) else []
    return [s.strip() for s in x if isinstance(s, str) and s.strip()]


def _items(x):
    """Small models echo existing items back with their ids ("R3: R1: never ..."); strip them so dedupe works."""
    return [s for s in (re.sub(r"^(?:[RCEFD]\d+\s*:\s*)+", "", s) for s in _strs(x)) if s]


def merge(st, d):
    st = copy.deepcopy(st)
    drop = {s.upper() for s in _strs(d.get("remove"))}
    for key, prefix, _ in SECTIONS:
        if key != "rules":  # ponytail: rules are permanent; add "lift rule" when a scenario needs it
            st[key] = [it for i, it in enumerate(st[key], 1) if f"{prefix}{i}" not in drop]

    for key, src in (("rules", "new_rules"), ("decisions", "new_decisions"),
                     ("failed", "new_failed"), ("exact", "new_exact")):
        dedupe = lambda s: norm(s).strip(" .:-")
        have = {dedupe(x) for x in st[key]}
        for x in _items(d.get(src)):
            if dedupe(x) not in have:
                st[key].append(x)
                have.add(dedupe(x))

    for c in d.get("changes") if isinstance(d.get("changes"), list) else []:
        if not isinstance(c, dict):
            continue
        what, old, new = (str(c.get(k) or "").strip() for k in ("what", "old", "new"))
        if not (what and new):
            continue
        prev = next((x for x in st["changes"] if norm(x["what"]) == norm(what)), None)
        if prev:
            if norm(prev["new"]) != norm(new):
                old = prev["new"]
                prev.update(old=old, new=new)
        else:
            st["changes"].append({"what": what, "old": old or "?", "new": new})
        if len(norm(old)) >= 3:  # mark stale copies elsewhere; short values like "8" would over-match
            for key in ("rules", "exact", "decisions", "failed"):
                st[key] = [f"{it} [SUPERSEDED: {what} is now {new}]"
                           if contains(it, old) and "[SUPERSEDED" not in it else it for it in st[key]]

    if isinstance(d.get("current_state"), str) and d["current_state"].strip():
        st["state"] = d["current_state"].strip()
    return st


def fit(st, budget):
    while est_tokens(render(st)) > budget:
        key = next((k for k in EVICT if st[k]), None)
        if key:
            st[key].pop(0)
        elif st["state"]:
            st["state"] = st["state"][:-200]
        else:
            break
    return st


DELTA = """You maintain a typed handoff note for an AI assistant. Older conversation turns are about to be deleted; the note will be the assistant's only memory of them.
You get the CURRENT NOTE (items have ids like R1, E3) and the NEW TURNS. Return ONLY a JSON object with the changes:

{"new_rules": [], "new_decisions": [], "new_failed": [], "new_exact": [], "changes": [{"what": "", "old": "", "new": ""}], "remove": [], "current_state": ""}

- new_rules: standing instructions or constraints the user gave. Copy the user's words VERBATIM. Never reword.
- new_decisions: "<decision> - because <reason>".
- new_failed: "<what was tried> - <why it failed / the error>".
- new_exact: values that may be needed later, verbatim, with a short label: "<label>: <value>". Numbers, amounts, dates, times, names, IDs, codes, file paths, commands, error messages.
- changes: an earlier fact that now has a new value. Give the old and new value.
- remove: ids of note items the user explicitly retracted or that are no longer true. Rules cannot be removed.
- current_state: 2-4 sentences on where the work stands now and the next steps. Replaces the previous state.
Only add things from the NEW TURNS that are not already in the note. Write each item without its id. Skip small talk, raw logs (keep key values and error lines), and ideas the user dropped.
current_state is overwritten every time, so it must never be the only place an exact value lives: put every ID, number, name, file, host, flag or error string into new_exact as its own item, including any that only appear in the current note's Current State.

Example of a good answer (different project):
{"new_rules": ["never deploy on Fridays"], "new_decisions": ["use Postgres over MongoDB - because reporting needs joins"], "new_failed": ["upgrading to Node 22 - broke the image library build"], "new_exact": ["ticket: WEB-311", "error: ERR_TLS_CERT_ALTNAME_INVALID", "staging host: stg-web-04:8443"], "changes": [{"what": "launch date", "old": "March 3", "new": "March 17"}], "remove": ["D2"], "current_state": "Checkout redesign is in QA; next step is the accessibility review."}

The whole note must stay under {budget} tokens; it is ~{used} now. Be selective."""

QUIZ = """Some conversation turns are about to be deleted. Write a quiz to check that a handoff note kept what matters from them.
Pick up to 8 items a successor would need: rules or constraints the user set, exact values (numbers, IDs, names, codes, error messages), failed attempts, and facts that changed.
Return ONLY JSON: {"items": [{"type": "rule|exact_detail|failed_attempt|changed_fact", "question": "...", "answer": "<short span copied verbatim from the turns>"}]}"""


def _extract(model, st, new_turns, budget, feedback=()):
    user = f"CURRENT NOTE:\n{render(st) or '(empty)'}\n\nNEW TURNS:\n{render_turns(new_turns)}"
    if feedback:
        user += "\n\nYOUR PREVIOUS ATTEMPT LOST THESE ITEMS. Include each one with its exact value:\n" + \
                "\n".join(f"- {q['question']} -> {q['answer']}" for q in feedback)
    r = complete(model, [{"role": "system", "content": DELTA.replace("{budget}", str(budget))
                                                             .replace("{used}", str(est_tokens(render(st))))},
                         {"role": "user", "content": user}],
                 tag="delta", max_tokens=budget * 2, json_mode=True)
    return fit(merge(st, parse_json(r["text"])), budget)


def _quiz(model, new_turns):
    r = complete(model, [{"role": "system", "content": QUIZ},
                         {"role": "user", "content": render_turns(new_turns)}],
                 tag="quiz", max_tokens=800, json_mode=True)
    items = parse_json(r["text"]).get("items")
    return [q for q in items if isinstance(q, dict) and isinstance(q.get("answer"), str)
            and isinstance(q.get("question"), str)][:8] if isinstance(items, list) else []


def _missing(quiz, note):
    return [q for q in quiz if q.get("type") in ("rule", "exact_detail", "changed_fact")
            and not contains(note, q["answer"])]


def compact(model, state, new_turns, turns_so_far, budget, survival_check=True):
    st = state or empty()
    new = _extract(model, st, new_turns, budget)
    if survival_check:
        quiz = _quiz(model, new_turns)
        missing = _missing(quiz, render(new))
        if missing:
            # Patch on top of the first attempt: the retry can add what was lost, never drop what was kept.
            new = _extract(model, new, new_turns, budget, feedback=missing)
    return render(new), new


def compact_nocheck(model, state, new_turns, turns_so_far, budget):
    """Ablation: same note, no survival check. Shows what the extra calls buy."""
    return compact(model, state, new_turns, turns_so_far, budget, survival_check=False)
