# Contributing

Thanks for helping. The most valuable contribution is a **good scenario**.

## Setup

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v          # offline, no model needed
```

## Adding a scenario

Follow the template and rules in [docs/details.md](docs/details.md#adding-a-scenario). Checklist:

- [ ] 50–60 turns, a realistic domain, noise between planted facts.
- [ ] Facts of every type, each with a verbatim `quote` from its turn.
- [ ] At least one changed fact whose old and new values fall in different handoff segments (handoffs are at 1/3, 2/3 and the end).
- [ ] Behaviour probes that genuinely *tempt* the mistake, with explicit PASS and FAIL conditions.
- [ ] `python -m unittest` passes (it validates every scenario file).
- [ ] After a real run: no probe in your scenario is listed as broken (`full` fails) or guessable (`none` passes) under **Probe health** in `summary.md`.

Please don't tune a scenario to make one strategy win. Write it, freeze it, then run it.

## Adding a strategy

A strategy is a function in `aftercompact/strategies/`:

```python
def my_strategy(model, state, new_turns, turns_so_far, budget):
    """Return (note_text, new_state). state is whatever you returned last time (None at first)."""
```

Register it in `aftercompact/strategies/__init__.py`. Rules:

- A strategy sees **conversation turns only**, never a scenario's facts or probes.
- Call models only through `aftercompact.models.complete(...)`, so responses are cached and usage is counted.
- Respect `budget`. Notes over it are not allowed (see `baselines.cap`).

## Code style

Small and boring. Standard library first, no new dependencies without discussion. Each non-trivial piece of logic gets one test in `tests/`.

## Never commit

`.env`, API keys, or `.cache/` (it can contain prompts from your own runs).
