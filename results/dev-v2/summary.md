# AfterCompact results

Model `qwen2.5:7b-instruct` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 10 scenario(s) · 3 handoff(s) · 2026-11-22T21:46:42+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| none | 11% | 7%–16% | 15% (191) | 2% | 19% | 288 | 0 | 0.0 | 0 |
| truncate | 26% | 21%–32% | 34% (191) | 28% | 24% | 288 | 370 | 0.0 | 0 |
| naive | 41% | 33%–49% | 55% (191) | 52% | 31% | 288 | 372 | 1.0 | 1383 |
| strong_baseline | 59% | 51%–65% | 75% (191) | 76% | 45% | 288 | 355 | 1.0 | 1715 |
| structured_nocheck | 54% | 48%–59% | 71% (191) | 77% | 35% | 288 | 310 | 1.0 | 1758 |
| structured | 51% | 45%–56% | 66% (191) | 61% | 42% | 288 | 349 | 3.0 | 5040 |
| guarded | 51% | 45%–57% | 64% (191) | 57% | 46% | 288 | 373 | 2.0 | 2512 |
| full | 66% | 61%–72% | 100% (191) | 97% | 42% | 288 | 1440 | 0.0 | 0 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| none | 4% (83) | 10% (21) | 0% (53) | 0% (20) | 0% (81) | 90% (30) |
| truncate | 12% (83) | 14% (21) | 4% (53) | 80% (20) | 21% (81) | 87% (30) |
| naive | 28% (83) | 43% (21) | 6% (53) | 80% (20) | 49% (81) | 87% (30) |
| strong_baseline | 54% (83) | 48% (21) | 19% (53) | 90% (20) | 78% (81) | 77% (30) |
| structured_nocheck | 39% (83) | 71% (21) | 13% (53) | 90% (20) | 74% (81) | 77% (30) |
| structured | 51% (83) | 33% (21) | 9% (53) | 85% (20) | 60% (81) | 87% (30) |
| guarded | 53% (83) | 19% (21) | 23% (53) | 70% (20) | 60% (81) | 77% (30) |
| full | 54% (83) | 90% (21) | 8% (53) | 90% (20) | 100% (81) | 80% (30) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| none | 16% (64) | 11% (98) | 9% (126) |
| truncate | 36% (64) | 20% (98) | 25% (126) |
| naive | 47% (64) | 41% (98) | 37% (126) |
| strong_baseline | 72% (64) | 53% (98) | 56% (126) |
| structured_nocheck | 66% (64) | 53% (98) | 48% (126) |
| structured | 69% (64) | 47% (98) | 44% (126) |
| guarded | 58% (64) | 50% (98) | 48% (126) |
| full | 67% (64) | 61% (98) | 70% (126) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `coding-payments-webhooks/p10`, `coding-payments-webhooks/p13`, `coding-payments-webhooks/p2`, `coding-payments-webhooks/p5`, `coding-payments-webhooks/p6`, `coding-payments-webhooks/p9`, `data-crm-migration/a10`, `data-crm-migration/a2`, `data-crm-migration/a5`, `data-crm-migration/a9`, `devops-orders-incident/c10`, `devops-orders-incident/c5`, `devops-orders-incident/c8`, `devops-orders-incident/c9`, `finance-board-pack/b1`, `finance-board-pack/b2`, `finance-board-pack/b4`, `finance-board-pack/b8`, `finance-board-pack/b9`, `home-kitchen-renovation/k1`, `home-kitchen-renovation/k2`, `home-kitchen-renovation/k4`, `home-kitchen-renovation/k6`, `home-kitchen-renovation/k9`, `legal-vendor-msa/d1`, `legal-vendor-msa/d2`, `legal-vendor-msa/d4`, `legal-vendor-msa/d8`, `legal-vendor-msa/d9`, `product-shared-lists/g1`, `product-shared-lists/g4`, `product-shared-lists/g8`, `product-shared-lists/g9`, `research-systematic-review/e2`, `research-systematic-review/e4`, `research-systematic-review/e6`, `research-systematic-review/e8`, `research-systematic-review/e9`, `support-enterprise-escalation/h1`, `support-enterprise-escalation/h12`, `support-enterprise-escalation/h4`, `support-enterprise-escalation/h9`, `travel-team-offsite/q1`, `travel-team-offsite/q10`, `travel-team-offsite/q11`, `travel-team-offsite/q2`, `travel-team-offsite/q3`, `travel-team-offsite/q4`  
Passed with no memory at all (probe may be guessable, or judge too lenient): `data-crm-migration/a1`, `data-crm-migration/a7`

1449 of 2304 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
