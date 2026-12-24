"""Load and validate scenario JSON files. See docs/details.md "Adding a scenario" for the schema."""
import json
from pathlib import Path

FACT_TYPES = ("rule", "decision", "failed_attempt", "changed_fact", "exact_detail", "should_forget")


def handoff_points(n_turns, sample=False):
    """Compact at 1/3, 2/3 and the end, so every turn is compacted at least once."""
    pts = [round(n_turns * k / 3) for k in (1, 2, 3)]
    return pts[:1] if sample else pts


def validate(s):
    errs = []
    turns = s.get("turns") or []
    n = len(turns)
    for i, t in enumerate(turns, 1):
        if t.get("role") not in ("user", "assistant") or not isinstance(t.get("content"), str):
            errs.append(f"turn {i}: needs role user|assistant and string content")

    def turn_has(num, quote, where):
        if not isinstance(num, int) or not 1 <= num <= n:
            errs.append(f"{where}: turn {num} out of range 1..{n}")
        elif not quote or quote not in turns[num - 1]["content"]:
            errs.append(f"{where}: quote {quote!r} not found in turn {num}")

    facts = {}
    for f in s.get("facts", []):
        fid = f.get("id")
        if fid in facts:
            errs.append(f"duplicate fact id {fid}")
        facts[fid] = f
        if f.get("type") not in FACT_TYPES:
            errs.append(f"fact {fid}: type must be one of {FACT_TYPES}")
        turn_has(f.get("turn"), f.get("quote"), f"fact {fid}")
        if f.get("type") == "changed_fact":
            turn_has(f.get("changed_turn"), f.get("new_quote"), f"fact {fid} (change)")
            if isinstance(f.get("changed_turn"), int) and f["changed_turn"] <= f.get("turn", 0):
                errs.append(f"fact {fid}: changed_turn must come after turn")

    seen = set()
    for p in s.get("probes", []):
        pid = p.get("id")
        if pid in seen:
            errs.append(f"duplicate probe id {pid}")
        seen.add(pid)
        f = facts.get(p.get("fact"))
        if not f:
            errs.append(f"probe {pid}: unknown fact {p.get('fact')!r}")
            continue
        earliest = f.get("changed_turn", f["turn"]) if f["type"] == "changed_fact" else f["turn"]
        if not isinstance(p.get("after_turn"), int) or not earliest <= p["after_turn"] <= n:
            errs.append(f"probe {pid}: after_turn must be in {earliest}..{n}")
        if p.get("kind") == "recall":
            if not p.get("question") or not p.get("answers"):
                errs.append(f"probe {pid}: recall needs question and answers")
            if p.get("match", "exact") not in ("exact", "judge"):
                errs.append(f"probe {pid}: match must be exact|judge")
        elif p.get("kind") == "behaviour":
            if not p.get("task") or not p.get("checker"):
                errs.append(f"probe {pid}: behaviour needs task and checker")
        else:
            errs.append(f"probe {pid}: kind must be recall|behaviour")

    if s.get("split", "dev") not in ("dev", "test"):
        errs.append("split must be dev (prompt tuning allowed) or test (frozen)")
    if errs:
        raise ValueError(f"scenario {s.get('id')}: " + "; ".join(errs))
    return s


def load_all(directory="scenarios", ids=None):
    out = [validate(json.loads(p.read_text())) for p in sorted(Path(directory).glob("*.json"))]
    if ids:
        missing = set(ids) - {s["id"] for s in out}
        if missing:
            raise ValueError(f"unknown scenario ids: {sorted(missing)}")
        out = [s for s in out if s["id"] in ids]
    return out
