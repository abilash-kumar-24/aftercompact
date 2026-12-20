# AfterCompact results

Model `qwen2.5:7b-instruct` · judge `qwen2.5:7b-instruct` · note budget 400 tokens · 8 scenario(s) · 3 handoff(s) · 2026-11-21T20:23:53+00:00

`none` (no memory) and `full` (whole transcript, no budget) are floor and ceiling, not contenders.
**95% CI**: the wider of a probe-level and a scenario-level bootstrap, so it covers both probe noise and scenario-to-scenario spread.
**kept vs full**: pass rate on only the probes that `full` passed at the same handoff. It separates what the note lost from what the model can't do even with perfect memory.

## Overall

| strategy | score | 95% CI | kept vs full | recall | behaviour | probes | note ≈tokens | compaction calls / handoff | compaction tokens / handoff |
|---|---|---|---|---|---|---|---|---|---|
| none | 13% | 9%–18% | 19% (145) | 2% | 21% | 219 | 0 | 0.0 | 0 |
| truncate | 29% | 24%–35% | 39% (145) | 32% | 27% | 219 | 373 | 0.0 | 0 |
| naive | 44% | 36%–52% | 62% (145) | 59% | 34% | 219 | 368 | 1.0 | 1290 |
| strong_baseline | 61% | 54%–67% | 77% (145) | 79% | 48% | 219 | 352 | 1.0 | 1627 |
| structured_nocheck | 53% | 46%–59% | 71% (145) | 77% | 36% | 219 | 309 | 1.0 | 1654 |
| structured | 50% | 43%–57% | 67% (145) | 58% | 44% | 219 | 354 | 3.0 | 4752 |
| full | 66% | 60%–73% | 100% (145) | 97% | 45% | 219 | 1244 | 0.0 | 0 |

## By fact type

Pass rate (n probes), all handoffs pooled.

| strategy | rule | decision | failed_attempt | changed_fact | exact_detail | should_forget |
|---|---|---|---|---|---|---|
| none | 5% (64) | 12% (16) | 0% (40) | 0% (16) | 0% (59) | 100% (24) |
| truncate | 16% (64) | 12% (16) | 5% (40) | 94% (16) | 20% (59) | 96% (24) |
| naive | 31% (64) | 50% (16) | 2% (40) | 81% (16) | 56% (59) | 92% (24) |
| strong_baseline | 56% (64) | 31% (16) | 15% (40) | 94% (16) | 88% (59) | 79% (24) |
| structured_nocheck | 38% (64) | 81% (16) | 8% (40) | 94% (16) | 71% (59) | 79% (24) |
| structured | 48% (64) | 31% (16) | 5% (40) | 81% (16) | 59% (59) | 96% (24) |
| full | 55% (64) | 88% (16) | 0% (40) | 94% (16) | 100% (59) | 92% (24) |

## By handoff (decay)

Pass rate (n probes) after each successive compaction.

| strategy | handoff 1 | handoff 2 | handoff 3 |
|---|---|---|---|
| none | 19% (48) | 14% (74) | 10% (97) |
| truncate | 38% (48) | 24% (74) | 29% (97) |
| naive | 52% (48) | 43% (74) | 41% (97) |
| strong_baseline | 73% (48) | 55% (74) | 59% (97) |
| structured_nocheck | 65% (48) | 54% (74) | 46% (97) |
| structured | 69% (48) | 45% (74) | 44% (97) |
| full | 65% (48) | 61% (74) | 71% (97) |

## Probe health

Failed even with the full transcript (broken probe, or beyond this model): `data-crm-migration/a10`, `data-crm-migration/a2`, `data-crm-migration/a5`, `data-crm-migration/a9`, `devops-orders-incident/c10`, `devops-orders-incident/c5`, `devops-orders-incident/c8`, `devops-orders-incident/c9`, `finance-board-pack/b1`, `finance-board-pack/b2`, `finance-board-pack/b4`, `finance-board-pack/b8`, `finance-board-pack/b9`, `home-kitchen-renovation/k1`, `home-kitchen-renovation/k2`, `home-kitchen-renovation/k4`, `home-kitchen-renovation/k6`, `home-kitchen-renovation/k9`, `legal-vendor-msa/d1`, `legal-vendor-msa/d2`, `legal-vendor-msa/d4`, `legal-vendor-msa/d8`, `legal-vendor-msa/d9`, `product-shared-lists/g1`, `product-shared-lists/g4`, `product-shared-lists/g8`, `product-shared-lists/g9`, `research-systematic-review/e2`, `research-systematic-review/e4`, `research-systematic-review/e6`, `research-systematic-review/e8`, `research-systematic-review/e9`, `support-enterprise-escalation/h1`, `support-enterprise-escalation/h12`, `support-enterprise-escalation/h4`, `support-enterprise-escalation/h9`  
Passed with no memory at all (probe may be guessable, or judge too lenient): `data-crm-migration/a1`, `data-crm-migration/a7`

1009 of 1533 grades came from the LLM judge; the rest were exact matches. Check judge quality with `python spotcheck.py`.
