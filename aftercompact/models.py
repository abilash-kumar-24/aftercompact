"""One call for every model: complete().

Real models go through any OpenAI-compatible endpoint (Ollama by default, free and
local; Groq / Gemini / OpenRouter free tiers via OPENAI_BASE_URL). The model name
"fake" is an offline deterministic stand-in used by tests and smoke runs.

Every real response is cached on disk, keyed by a hash of the full request, so a
rerun is free and returns identical text.
"""
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

DEFAULT_BASE_URL = "http://localhost:11434/v1"  # Ollama

# Running totals per call tag ("compact.calls", "compact.in", ...). The runner
# diffs snapshots of this to attribute cost to a strategy and handoff.
usage = Counter()

# Tests can swap the fake's behaviour: fn(messages, tag, json_mode) -> str
fake_responder = None

# Settings each (endpoint, model) has rejected with a 400, learned from the error on first use.
# Current Claude models reject temperature=0 and json_object; OpenAI reasoning models reject
# max_tokens and temperature.
_rejected = {}
OPTIONAL = ("temperature", "response_format", "max_tokens")
# ponytail: fixed extra room so hidden reasoning doesn't eat the answer's limit; make it a setting
# if a model needs more (an answer that still comes back empty is recorded as an error).
THINKING_ROOM = 4096

_clients = {}  # one per endpoint: the judge may run elsewhere (AFTERCOMPACT_JUDGE_BASE_URL)


def est_tokens(text):
    # ponytail: chars/4 estimate, identical for every strategy; swap for a real
    # tokenizer if exact counts ever matter more than fair comparison.
    return (len(text) + 3) // 4


def base_url(judge=False):
    """Answer model endpoint, or the judge's (defaults to the same). Keeping the judge on local
    Ollama while the answer model is hosted holds the grader fixed across model comparisons."""
    return (judge and os.getenv("AFTERCOMPACT_JUDGE_BASE_URL")) or os.getenv("OPENAI_BASE_URL") or DEFAULT_BASE_URL


def complete(model, messages, *, tag, max_tokens=1024, json_mode=False):
    """Return {"text", "in_tokens", "out_tokens", "cached"}."""
    if model == "fake":
        text = (fake_responder or _fake)(messages, tag, json_mode)
        out = {"text": text, "in_tokens": est_tokens("".join(m["content"] for m in messages)),
               "out_tokens": est_tokens(text), "cached": False}
    else:
        req = {"model": model, "messages": messages, "max_tokens": max_tokens,
               "temperature": 0, "json": json_mode, "base_url": base_url(tag == "judge")}
        key = hashlib.sha256(json.dumps(req, sort_keys=True).encode()).hexdigest()
        path = Path(os.getenv("AFTERCOMPACT_CACHE", ".cache")) / f"{key}.json"
        if path.exists():
            out = {**json.loads(path.read_text()), "cached": True}
        else:
            out = _call_api(req)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(out))
            out = {**out, "cached": False}
    usage["errors"] += bool(out.get("error"))
    usage[f"{tag}.calls"] += 1
    usage[f"{tag}.in"] += out["in_tokens"]
    usage[f"{tag}.out"] += out["out_tokens"]
    return out


def _without(kwargs, rejected):
    """kwargs minus the settings this model rejected. Prompts already ask for JSON in words, so
    dropping response_format is safe: parse_json finds the object in plain text."""
    out = {k: v for k, v in kwargs.items() if k not in rejected}
    if rejected & {"temperature", "max_tokens"}:  # both mark a model that thinks before answering
        name = "max_completion_tokens" if "max_tokens" in rejected else "max_tokens"
        out[name] = kwargs["max_tokens"] + THINKING_ROOM
    return out


def _call_api(req):
    client = _clients.get(req["base_url"])
    if client is None:
        from openai import OpenAI
        # max_retries covers per-minute 429s on free tiers with the SDK's own backoff. A spent daily
        # quota still raises: rerun after the reset and the on-disk cache resumes where it stopped.
        local = req["base_url"].startswith("http://localhost")
        client = _clients[req["base_url"]] = OpenAI(
            base_url=req["base_url"], api_key="ollama" if local else os.getenv("OPENAI_API_KEY") or "unused",
            max_retries=8, timeout=900)
    from openai import BadRequestError, InternalServerError
    kwargs = {"model": req["model"], "messages": req["messages"],
              "max_tokens": req["max_tokens"], "temperature": 0}
    if req["json"]:
        kwargs["response_format"] = {"type": "json_object"}
    if "openrouter.ai" in req["base_url"]:
        # Reasoning models otherwise spend max_tokens thinking and return no content; off also
        # matches the non-reasoning qwen baseline.
        kwargs["extra_body"] = {"reasoning": {"enabled": False}}
    rejected = _rejected.setdefault((req["base_url"], req["model"]), set())
    try:
        while True:
            try:
                r = client.chat.completions.create(**_without(kwargs, rejected))
                break
            except BadRequestError as e:
                bad = next((p for p in OPTIONAL if p in kwargs and p not in rejected and p in str(e)), None)
                if bad is None:
                    raise
                rejected.add(bad)
                print(f"note: {req['model']} rejects {bad}; continuing without it")
    except InternalServerError as e:
        # e.g. Ollama aborting a repetition loop ("token repeat limit reached"). At temperature 0
        # a retry loops again, so record an empty answer (graded as a fail) instead of crashing.
        return {"text": "", "in_tokens": 0, "out_tokens": 0, "error": str(e)[:300]}
    text = r.choices[0].message.content or ""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # reasoning models
    u = r.usage
    if not text and rejected and r.choices[0].finish_reason == "length":
        return {"text": "", "in_tokens": getattr(u, "prompt_tokens", 0) or 0,
                "out_tokens": getattr(u, "completion_tokens", 0) or 0,
                "error": "output limit reached before any answer"}
    return {"text": text, "in_tokens": getattr(u, "prompt_tokens", 0) or 0,
            "out_tokens": getattr(u, "completion_tokens", 0) or 0}


def _fake(messages, tag, json_mode):
    """Deterministic, dumb, offline. Exercises every code path; scores mean nothing."""
    last = messages[-1]["content"]
    if tag == "judge":
        return '{"pass": true, "reason": "fake judge"}'
    if tag == "quiz":
        return '{"items": []}'
    if tag == "delta":
        lines = [ln.strip() for ln in last.split("NEW TURNS:")[-1].splitlines() if ln.strip()]
        return json.dumps({
            "new_rules": [ln for ln in lines if re.search(r"\b(never|always|must)\b", ln, re.I)][:3],
            "new_exact": [ln[:120] for ln in lines if re.search(r"\d", ln)][:3],
            "current_state": lines[-1][:200] if lines else "",
        })
    # summaries and probe answers: echo the tail of what was sent
    return "\n".join(m["content"] for m in messages)[-2000:]
