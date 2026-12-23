# AfterCompact results

Model `qwen2.5:7b-instruct-16k` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 8 scenario(s) · 3 handoff(s) · 2026-12-23T12:19:20+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| none | 12% | 6%–17% | 12% (137) | 1% | 19% | 216 | 0 | 0.0 | 0 |
| truncate | 34% | 27%–41% | 47% (137) | 40% | 30% | 216 | 369 | 0.0 | 0 |
| naive | 57% | 48%–64% | 80% (137) | 83% | 39% | 216 | 363 | 1.0 | 1216 |
| strong_baseline | 61% | 53%–69% | 79% (137) | 82% | 46% | 216 | 339 | 1.0 | 1440 |
| structured_nocheck | 54% | 45%–62% | 74% (137) | 77% | 38% | 216 | 297 | 1.0 | 1557 |
| guarded | 56% | 47%–66% | 73% (137) | 81% | 40% | 216 | 343 | 2.0 | 2095 |
| full | 63% | 57%–70% | 100% (137) | 99% | 39% | 216 | 998 | 0.0 | 0 |

## Paired vs `strong_baseline`

Same probes, same handoff. **+** = passes only with the strategy, **−** = passes only with `strong_baseline`; p is an exact two-sided sign test on those pairs (not corrected for multiple comparisons).

| strategy | all (+/−, p) | recall | behaviour |
|---|---|---|---|
| none | +3 / −109, p=0.000 | +0 / −71, p=0.000 | +3 / −38, p=0.000 |
| truncate | +11 / −68, p=0.000 | +2 / −39, p=0.000 | +9 / −29, p=0.002 |
| naive | +19 / −27, p=0.302 | +9 / −8, p=1.000 | +10 / −19, p=0.136 |
| structured_nocheck | +16 / −30, p=0.054 | +9 / −13, p=0.523 | +7 / −17, p=0.064 |
| guarded | +15 / −24, p=0.200 | +4 / −5, p=1.000 | +11 / −19, p=0.200 |
| full | +29 / −23, p=0.488 | +15 / −0, p=0.000 | +14 / −23, p=0.188 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| none | 9% (64) | 0% (16) | 0% (40) | 6% (16) | 0% (56) | 75% (24) |
| truncate | 27% (64) | 0% (16) | 8% (40) | 81% (16) | 39% (56) | 79% (24) |
| naive | 42% (64) | 88% (16) | 8% (40) | 88% (16) | 80% (56) | 83% (24) |
| strong_baseline | 50% (64) | 56% (16) | 18% (40) | 94% (16) | 86% (56) | 83% (24) |
| structured_nocheck | 42% (64) | 50% (16) | 5% (40) | 100% (16) | 79% (56) | 83% (24) |
| guarded | 34% (64) | 44% (16) | 18% (40) | 94% (16) | 88% (56) | 92% (24) |
| full | 45% (64) | 100% (16) | 10% (40) | 100% (16) | 98% (56) | 71% (24) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| none | 17% (48) | 11% (72) | 9% (96) |
| truncate | 62% (48) | 26% (72) | 26% (96) |
| naive | 69% (48) | 54% (72) | 53% (96) |
| strong_baseline | 71% (48) | 58% (72) | 57% (96) |
| structured_nocheck | 65% (48) | 50% (72) | 52% (96) |
| guarded | 67% (48) | 51% (72) | 55% (96) |
| full | 71% (48) | 60% (72) | 62% (96) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `email-winter-campaign/c4`, `email-winter-campaign/c8`, `email-winter-campaign/c9`, `grant-proposal/g1`, `grant-proposal/g2`, `grant-proposal/g4`, `grant-proposal/g9`, `home-flood-claim/i10`, `home-flood-claim/i2`, `home-flood-claim/i4`, `home-flood-claim/i6`, `home-flood-claim/i8`, `home-flood-claim/i9`, `hr-senior-hire/j1`, `hr-senior-hire/j2`, `hr-senior-hire/j4`, `hr-senior-hire/j6`, `hr-senior-hire/j8`, `hr-senior-hire/j9`, `iot-firmware-rollout/t1`, `iot-firmware-rollout/t2`, `iot-firmware-rollout/t4`, `iot-firmware-rollout/t6`, `iot-firmware-rollout/t8`, `iot-firmware-rollout/t9`, `ml-ticket-classifier/n1`, `ml-ticket-classifier/n2`, `ml-ticket-classifier/n4`, `ml-ticket-classifier/n6`, `ml-ticket-classifier/n8`, `ml-ticket-classifier/n9`, `mobile-app-release/m4`, `mobile-app-release/m8`, `mobile-app-release/m9`, `wedding-planning/w1`, `wedding-planning/w2`, `wedding-planning/w4`, `wedding-planning/w6`, `wedding-planning/w8`, `wedding-planning/w9`  
Passed with no memory at all (probe may be guessable, or judge too lenient): `email-winter-campaign/c2`, `grant-proposal/g1`, `ml-ticket-classifier/n12`

1008 of 1512 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
