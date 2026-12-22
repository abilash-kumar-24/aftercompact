# AfterCompact results

Model `llama3.1:8b-16k` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 10 scenario(s) · 3 handoff(s) · 2026-12-21T23:17:46+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| strong_baseline | 60% | 52%–68% | 68% (231) | 71% | 51% | 288 | 381 | 1.0 | 1722 |
| structured_nocheck | 49% | 42%–57% | 57% (231) | 55% | 44% | 288 | 342 | 1.0 | 1830 |
| guarded | 60% | 49%–70% | 68% (231) | 59% | 61% | 288 | 387 | 2.0 | 2524 |
| guarded_v2 | 60% | 49%–70% | 68% (231) | 58% | 62% | 288 | 387 | 2.0 | 2524 |
| guarded_v3 | 59% | 47%–70% | 67% (231) | 60% | 58% | 288 | 385 | 2.0 | 2558 |
| full | 80% | 73%–87% | 100% (231) | 97% | 67% | 288 | 1440 | 0.0 | 0 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| strong_baseline | 60% (83) | 33% (21) | 23% (53) | 90% (20) | 77% (81) | 77% (30) |
| structured_nocheck | 54% (83) | 19% (21) | 11% (53) | 80% (20) | 57% (81) | 80% (30) |
| guarded | 60% (83) | 33% (21) | 49% (53) | 70% (20) | 63% (81) | 83% (30) |
| guarded_v2 | 60% (83) | 33% (21) | 49% (53) | 70% (20) | 62% (81) | 87% (30) |
| guarded_v3 | 58% (83) | 33% (21) | 43% (53) | 80% (20) | 63% (81) | 83% (30) |
| full | 71% (83) | 86% (21) | 55% (53) | 100% (20) | 99% (81) | 83% (30) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| strong_baseline | 75% (64) | 53% (98) | 57% (126) |
| structured_nocheck | 69% (64) | 47% (98) | 40% (126) |
| guarded | 73% (64) | 54% (98) | 58% (126) |
| guarded_v2 | 73% (64) | 54% (98) | 58% (126) |
| guarded_v3 | 73% (64) | 52% (98) | 57% (126) |
| full | 80% (64) | 79% (98) | 82% (126) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `coding-payments-webhooks/p10`, `coding-payments-webhooks/p2`, `coding-payments-webhooks/p5`, `coding-payments-webhooks/p6`, `coding-payments-webhooks/p9`, `data-crm-migration/a10`, `data-crm-migration/a12`, `data-crm-migration/a5`, `data-crm-migration/a9`, `devops-orders-incident/c10`, `devops-orders-incident/c2`, `devops-orders-incident/c5`, `devops-orders-incident/c8`, `devops-orders-incident/c9`, `finance-board-pack/b2`, `finance-board-pack/b7`, `home-kitchen-renovation/k2`, `home-kitchen-renovation/k4`, `home-kitchen-renovation/k6`, `legal-vendor-msa/d2`, `legal-vendor-msa/d4`, `legal-vendor-msa/d8`, `legal-vendor-msa/d9`, `product-shared-lists/g4`, `product-shared-lists/g8`, `research-systematic-review/e9`, `support-enterprise-escalation/h1`, `support-enterprise-escalation/h4`, `support-enterprise-escalation/h6`, `support-enterprise-escalation/h9`, `travel-team-offsite/q1`, `travel-team-offsite/q11`  
Passed with no memory at all (probe may be guessable, or judge too lenient): none

1086 of 1728 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
