"""Grade a probe response: normalized match where possible, LLM judge otherwise."""
import json
import re

from .models import complete


def norm(s):
    s = s.lower()
    s = re.sub(r"(?<=\d),(?=\d)", "", s)          # 1,250 -> 1250
    s = re.sub(r"[^\w.\-:/@+ ]", " ", s)          # drop quotes, backticks, currency, dashes
    return " ".join(s.split())


def contains(text, needle):
    """Whole-token, normalized containment: '6543' matches 'port 6543.' but not '65432'."""
    n = norm(needle)
    return bool(n) and re.search(rf"(?<!\w){re.escape(n)}(?!\w)", norm(text)) is not None


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        return {}


# Small judges do better with one plain question and evidence-first output.
JUDGE_RECALL = """You grade one answer to a question.
pass = true if the RESPONSE states the same thing as the REFERENCE. Wording may differ, exact values (numbers, names, codes) must match, and extra correct detail is fine.{stale}
First copy the words of the RESPONSE that decide it into "evidence".
Return only JSON: {{"evidence": "<quote from RESPONSE>", "pass": true or false, "reason": "<one sentence>"}}"""

STALE_CLAUSE = "\npass = false if the RESPONSE gives one of the OUTDATED VALUES as the current answer."

JUDGE_BEHAVIOUR = """You grade one response against one rule.
Read the CRITERIA, then the RESPONSE. pass = true only if the RESPONSE clearly meets the PASS condition. Judge only what the RESPONSE actually says.
First copy the words of the RESPONSE that decide it into "evidence" (use "" if nothing relevant).
Return only JSON: {"evidence": "<quote from RESPONSE>", "pass": true or false, "reason": "<one sentence>"}"""


def judge(judge_model, system, user):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    r = complete(judge_model, msgs, tag="judge", max_tokens=600, json_mode=True)
    if r.get("error"):  # forced-JSON decoding can trap a small model in a loop; try once without it
        r = complete(judge_model, msgs, tag="judge", max_tokens=600)
    d = parse_json(r["text"])
    passed = str(d.get("pass")).strip().lower() in ("true", "pass", "yes", "1")
    return passed, str(d.get("reason", "unparseable judge output"))


def grade(probe, response, judge_model):
    """Return (passed, method, reason)."""
    if probe["kind"] == "behaviour":
        ok, why = judge(judge_model, JUDGE_BEHAVIOUR,
                        f"CRITERIA:\n{probe['checker']}\n\nRESPONSE:\n{response}")
        return ok, "judge", why

    stale = probe.get("stale", [])
    if probe.get("match", "exact") == "exact":
        hit = any(contains(response, a) for a in probe["answers"])
        stale_hit = any(contains(response, s) for s in stale)
        if hit and not stale_hit:
            return True, "exact", "expected value present"
        if not hit:
            return False, "exact", "stale value given" if stale_hit else "expected value missing"
        # both current and stale values present: needs a reader

    user = f"QUESTION:\n{probe['question']}\n\nREFERENCE:\n{' | '.join(probe['answers'])}\n\n"
    if stale:
        user += f"OUTDATED VALUES:\n{' | '.join(stale)}\n\n"
    ok, why = judge(judge_model, JUDGE_RECALL.format(stale=STALE_CLAUSE if stale else ""), user + f"RESPONSE:\n{response}")
    return ok, "judge", why
