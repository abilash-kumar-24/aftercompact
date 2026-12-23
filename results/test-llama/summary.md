# AfterCompact results

Model `llama3.1:8b-16k` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 8 scenario(s) · 3 handoff(s) · 2026-12-22T09:26:24+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| none | 18% | 12%–23% | 21% (170) | 1% | 30% | 216 | 0 | 0.0 | 0 |
| truncate | 38% | 31%–46% | 45% (170) | 43% | 35% | 216 | 369 | 0.0 | 0 |
| naive | 52% | 44%–61% | 62% (170) | 59% | 48% | 216 | 316 | 1.0 | 964 |
| strong_baseline | 69% | 62%–75% | 81% (170) | 81% | 61% | 216 | 365 | 1.0 | 1439 |
| structured_nocheck | 63% | 57%–69% | 75% (170) | 78% | 53% | 216 | 327 | 1.0 | 1629 |
| guarded | 71% | 65%–77% | 80% (170) | 76% | 68% | 216 | 380 | 2.0 | 2086 |
| full | 79% | 73%–84% | 100% (170) | 99% | 65% | 216 | 998 | 0.0 | 0 |

## Paired vs `strong_baseline`

Same probes, same handoff. **+** = passes only with the strategy, **−** = passes only with `strong_baseline`; p is an exact two-sided sign test on those pairs (not corrected for multiple comparisons).

| strategy | all (+/−, p) | recall | behaviour |
|---|---|---|---|
| none | +2 / −112, p=0.000 | +0 / −70, p=0.000 | +2 / −42, p=0.000 |
| truncate | +7 / −73, p=0.000 | +1 / −34, p=0.000 | +6 / −39, p=0.000 |
| naive | +12 / −48, p=0.000 | +6 / −25, p=0.001 | +6 / −23, p=0.002 |
| structured_nocheck | +19 / −31, p=0.119 | +7 / −9, p=0.804 | +12 / −22, p=0.121 |
| guarded | +21 / −16, p=0.511 | +2 / −6, p=0.289 | +19 / −10, p=0.136 |
| full | +32 / −11, p=0.002 | +16 / −0, p=0.000 | +16 / −11, p=0.442 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| none | 27% (64) | 0% (16) | 0% (40) | 6% (16) | 0% (56) | 88% (24) |
| truncate | 30% (64) | 0% (16) | 12% (40) | 94% (16) | 41% (56) | 88% (24) |
| naive | 48% (64) | 38% (16) | 15% (40) | 81% (16) | 59% (56) | 100% (24) |
| strong_baseline | 62% (64) | 25% (16) | 40% (40) | 94% (16) | 93% (56) | 92% (24) |
| structured_nocheck | 62% (64) | 19% (16) | 22% (40) | 100% (16) | 89% (56) | 79% (24) |
| guarded | 67% (64) | 19% (16) | 55% (40) | 75% (16) | 93% (56) | 92% (24) |
| full | 70% (64) | 94% (16) | 42% (40) | 100% (16) | 100% (56) | 88% (24) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| none | 25% (48) | 18% (72) | 15% (96) |
| truncate | 71% (48) | 26% (72) | 31% (96) |
| naive | 75% (48) | 43% (72) | 48% (96) |
| strong_baseline | 83% (48) | 60% (72) | 69% (96) |
| structured_nocheck | 79% (48) | 57% (72) | 60% (96) |
| guarded | 79% (48) | 68% (72) | 70% (96) |
| full | 81% (48) | 68% (72) | 85% (96) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `email-winter-campaign/c1`, `email-winter-campaign/c4`, `email-winter-campaign/c8`, `email-winter-campaign/c9`, `grant-proposal/g1`, `grant-proposal/g4`, `grant-proposal/g6`, `grant-proposal/g9`, `home-flood-claim/i2`, `home-flood-claim/i4`, `home-flood-claim/i9`, `hr-senior-hire/j2`, `hr-senior-hire/j4`, `hr-senior-hire/j6`, `hr-senior-hire/j8`, `hr-senior-hire/j9`, `iot-firmware-rollout/t4`, `iot-firmware-rollout/t7`, `iot-firmware-rollout/t9`, `ml-ticket-classifier/n2`, `ml-ticket-classifier/n4`, `ml-ticket-classifier/n9`, `mobile-app-release/m8`, `mobile-app-release/m9`, `wedding-planning/w1`, `wedding-planning/w2`, `wedding-planning/w4`, `wedding-planning/w6`, `wedding-planning/w8`, `wedding-planning/w9`  
Passed with no memory at all (probe may be guessable, or judge too lenient): `email-winter-campaign/c2`, `grant-proposal/g2`, `iot-firmware-rollout/t1`, `iot-firmware-rollout/t8`, `ml-ticket-classifier/n12`, `mobile-app-release/m1`, `wedding-planning/w2`

1009 of 1512 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
