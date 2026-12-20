# AfterCompact results

Model `qwen2.5:7b-instruct` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 2 scenario(s) · 3 handoff(s) · 2026-11-21T20:02:11+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| none | 4% | 0%–10% | 4% (46) | 0% | 9% | 69 | 0 | 0.0 | 0 |
| truncate | 14% | 7%–23% | 20% (46) | 19% | 9% | 69 | 359 | 0.0 | 0 |
| naive | 29% | 19%–41% | 33% (46) | 35% | 22% | 69 | 389 | 1.0 | 1755 |
| strong_baseline | 52% | 33%–69% | 70% (46) | 68% | 34% | 69 | 368 | 1.0 | 2067 |
| structured_nocheck | 57% | 45%–68% | 70% (46) | 78% | 31% | 69 | 314 | 1.0 | 2171 |
| structured | 54% | 42%–65% | 63% (46) | 68% | 38% | 69 | 328 | 3.0 | 6192 |
| full | 67% | 57%–78% | 100% (46) | 97% | 31% | 69 | 2223 | 0.0 | 0 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| none | 0% (19) | 0% (5) | 0% (13) | 0% (4) | 0% (22) | 50% (6) |
| truncate | 0% (19) | 20% (5) | 0% (13) | 25% (4) | 23% (22) | 50% (6) |
| naive | 16% (19) | 20% (5) | 15% (13) | 75% (4) | 32% (22) | 67% (6) |
| strong_baseline | 47% (19) | 100% (5) | 31% (13) | 75% (4) | 50% (22) | 67% (6) |
| structured_nocheck | 42% (19) | 40% (5) | 31% (13) | 75% (4) | 82% (22) | 67% (6) |
| structured | 58% (19) | 40% (5) | 23% (13) | 100% (4) | 64% (22) | 50% (6) |
| full | 53% (19) | 100% (5) | 31% (13) | 75% (4) | 100% (22) | 33% (6) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| none | 6% (16) | 4% (24) | 3% (29) |
| truncate | 31% (16) | 8% (24) | 10% (29) |
| naive | 31% (16) | 33% (24) | 24% (29) |
| strong_baseline | 69% (16) | 46% (24) | 48% (29) |
| structured_nocheck | 69% (16) | 50% (24) | 55% (29) |
| structured | 69% (16) | 54% (24) | 45% (29) |
| full | 75% (16) | 62% (24) | 66% (29) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `coding-payments-webhooks/p10`, `coding-payments-webhooks/p13`, `coding-payments-webhooks/p2`, `coding-payments-webhooks/p5`, `coding-payments-webhooks/p6`, `coding-payments-webhooks/p9`, `travel-team-offsite/q1`, `travel-team-offsite/q10`, `travel-team-offsite/q11`, `travel-team-offsite/q2`, `travel-team-offsite/q3`, `travel-team-offsite/q4`  
Passed with no memory at all (probe may be guessable, or judge too lenient): none

259 of 483 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
