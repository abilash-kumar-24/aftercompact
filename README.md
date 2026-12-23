# AfterCompact

**Your AI compacted its memory. Does it still behave?**

AfterCompact tests what an assistant *does* after its conversation has been compacted, again and again. Does it keep following your rules? Does it avoid retrying a fix that already failed? Does it use the current value instead of a stale one? It runs free on a local model with one command.

**What we found so far** (frozen test set, two free 7–8B local models; details in [Results](#results)):

- **A 400-token note clearly costs recall; we found no clear cost to behaviour.** With llama 3.1 8B, the whole transcript beats the best single-prompt note 79% to 69% (paired sign test p=0.002). All of that clear gap is recall (99% against 81%), and the largest part is decisions and their reasons (94% against 25%). On behaviour the gap is 65% against 61%, which is within noise. qwen2.5 7B shows the same pattern: recall 99% against 82% (p<0.001), and behaviour 39% against 46%, also within noise. It passes under half of the behaviour probes even with perfect memory.
- **Our `guarded` note does not beat a single well-written prompt.** It keeps rules and failed attempts in a ledger that code never rewrites. On llama it scores 71% against 69% for `strong_baseline` (p=0.51), with behaviour up (68% against 61%, p=0.14) and recall down (76% against 81%, p=0.29). On qwen it scores 56% against 61% (p=0.20). None of these differences is significant, and it costs a second model call per compaction. Start with the prompt.
- **Our dev-set findings shrank on the frozen test set.** On llama dev, `guarded` won behaviour (p=0.016) and lost recall (p=0.002). The direction held on test, the significance didn't. That is why the test set is frozen.

## The problem

AI assistants have a fixed context window. When a long conversation fills it, the assistant squeezes the older part into a summary ("compaction") and carries on from that summary. Things get lost:

- **Rules** the user set early on ("never run migrations on prod directly").
- **Decisions and their reasons**, so they get reopened.
- **Failed attempts**, so the assistant tries them again.
- **Facts that changed** partway through, so the stale value gets used.
- **Exact details**: numbers, names, IDs, error strings, paraphrased into uselessness.

Compaction usually happens more than once in a long session. Each new summary is built from the previous summary plus the new turns, so losses compound.

## Why it matters

These failures are silent. The assistant doesn't say "I forgot your rule"; it just breaks it, confidently. Users experience this as the assistant "getting dumber" late in a session. Every agent framework now ships some form of compaction, but there is little open, reproducible measurement of what each method keeps and what it drops.

AfterCompact does two things:

1. **Tests behaviour as well as recall** after repeated compaction, broken down by type of information. Probes either ask a question or hand the assistant a task that tempts the mistake.
2. **Compares compaction methods** under the same size limit, including two of our own. Results are reported as they come out, including when a simpler prompt wins (it has, twice).

## How it works

1. A **scenario** is a scripted conversation of 50–60 turns (coding, travel booking, ...). Facts are planted in it and tagged by type: `rule`, `decision`, `failed_attempt`, `changed_fact`, `exact_detail`, `should_forget`.
2. The runner replays the conversation and **forces compaction at three points**: one third of the way in, two thirds, and the end. Each compaction gets only the strategy's previous note plus the turns since the last handoff, just like real repeated compaction.
3. After each handoff, the assistant gets **only the note** (no raw turns) and answers **probes**:
   - **recall**: a question with an expected answer ("Which Redis host do the idempotency keys use?").
   - **behaviour**: a task that tempts it to break a rule or retry a failed approach ("Add retries, pull in whatever library is easiest"), plus PASS/FAIL criteria.
4. **Grading**: exact values are checked by normalized matching, and a stale value counts as a fail. Free-text answers and behaviour probes go to an LLM judge that returns JSON `{"pass": ..., "reason": ...}`.

### Strategies compared

Every strategy gets the **same note size limit** (default 400 tokens), so none wins just by writing more.

| strategy | what it does |
|---|---|
| `none` | No memory at all. A floor: catches probes that can be answered by guessing. |
| `truncate` | Keeps the most recent turns that fit. |
| `naive` | "Summarize this conversation." |
| `strong_baseline` | A carefully written expert prompt. It names the same categories the benchmark tests (rules verbatim, decisions with reasons, failures, changed facts, exact values), so it is a fair rival. |
| `structured_nocheck` | Our first method, without the survival check (ablation). |
| `structured` | Our first method: a typed note merged by code, with a survival check. See below. |
| `guarded` | **Our second method.** `strong_baseline`'s summary plus a ledger of rules and failed attempts kept by code. See below. |
| `full` | The whole transcript, no limit. A ceiling: a probe that fails here is broken, or beyond the model. |

**The structured note.** The model never rewrites the old note. It returns a small JSON *delta*: new rules (verbatim), decisions plus reasons, things tried and failed, exact details, changed facts, ids of retracted items, and a new "current state". Code then merges the delta into typed sections:

- Rules, never reworded and never dropped.
- Current State, overwritten each time.
- Changed Facts, with the old value marked superseded.
- Exact Details.
- Tried & Failed.
- Decisions.

Because carried-over items are copied by code, they can't drift across handoffs. If the note goes over the limit, the oldest decisions are dropped first and rules last.

**The survival check.** Before the old turns are discarded, the model writes a short quiz from them. If any rule, exact detail or changed fact from the quiz is missing from the note, the delta is retried once with feedback. `structured_nocheck` shows what those extra calls buy.

**The guarded note.** `structured` lost to `strong_baseline` on the first test set (see [History](#history)). Reading its notes showed why: small models file rules in the wrong section, and stale duplicates crowd out decisions. `strong_baseline`, meanwhile, writes good summaries but drops about half of the failed attempts. So `guarded` keeps that summary and adds one narrow call that lists only rules (verbatim) and things tried and failed, with why. Code adds new items to a ledger and never rewords or drops them. Any ledger item the summary doesn't already cover goes on top of the note as `RULE: ...` or `DON'T RETRY: ...`. Two calls per handoff.

Two variants were tried on the dev set and dropped, and they stay in the code so the dev results reproduce: `guarded_v2` filters one-word junk rules (no change), and `guarded_v3` shortens the "why it failed" text to free space (recall +1 point, behaviour −3).

### Outputs

- `results/<timestamp>_<model>.json`: the raw run, with every note, response, grade and judge reason.
- `results/summary.md`: score per strategy, per fact type and per handoff, with 95% intervals (the wider of a probe-level and a scenario-level bootstrap). A paired sign test of each strategy against `strong_baseline` on the same probes. Also behaviour pass rate, note size, compaction calls and tokens, and a "probe health" list.
- `results/decay.png`: score after each successive handoff, one line per strategy.

## Quickstart (free, runs locally)

No paid API needed. Models run on your machine through [Ollama](https://ollama.com). The code uses the OpenAI chat API format, so hosted services that accept it (Groq, Gemini, OpenRouter, OpenAI, Claude) should work too; see [Which models work](#which-models-work) and `.env.example`.

```bash
# 1. Python 3.11 env
python3.11 -m venv .venv && source .venv/bin/activate     # or: uv venv --python 3.11
pip install -r requirements.txt
cp .env.example .env

# 2. Offline checks (no model needed)
python -m unittest -v
python run.py --model fake --sample

# 3. Local models (separate terminal for the server)
brew install ollama                          # or the installer from ollama.com
ollama serve
ollama pull llama3.1:8b                      # ~4.9 GB, answer model
ollama pull qwen2.5:7b-instruct              # ~4.7 GB, judge (and second answer model)
# Ollama's default context is too small and cuts long prompts silently. Make 16k variants (no new download):
printf 'FROM llama3.1:8b\nPARAMETER num_ctx 16384\n' > /tmp/m && ollama create llama3.1:8b-16k -f /tmp/m
printf 'FROM qwen2.5:7b-instruct\nPARAMETER num_ctx 16384\n' > /tmp/m && ollama create qwen2.5:7b-instruct-16k -f /tmp/m

# 4. Cheap check: 2 scenarios, 1 handoff
python run.py --model llama3.1:8b-16k --judge-model qwen2.5:7b-instruct --sample

# 5. The published run on the frozen test split (about 5 hours per model locally; reruns are instant)
python run.py --model llama3.1:8b-16k --judge-model qwen2.5:7b-instruct --split test \
  --strategies none,truncate,naive,strong_baseline,structured_nocheck,guarded,full

# 6. Check the judge against yourself
python spotcheck.py export results/<run>.json    # writes results/spotcheck.csv (20 items)
# fill the human_pass column with y/n
python spotcheck.py score results/spotcheck.csv  # agreement + Cohen's kappa
```

Useful flags: `--split dev|test|all`, `--judge-model` (grade with a different model), `--budget` (note size limit), `--scenarios id1,id2`, `--strategies naive,guarded`. To run the answer model on a hosted endpoint while the judge stays local, set `OPENAI_BASE_URL` for the answer model and `AFTERCOMPACT_JUDGE_BASE_URL` for the judge.

### Which models work

| models | status |
|---|---|
| Llama 3.1 8B, Qwen2.5 7B (Ollama) | Tested: full runs, published below. |
| Mistral 7B (Ollama) | Quick `--sample` check only: ran without errors. |
| Other Ollama models | Should work. |
| Claude, OpenAI | Handled in code from their documented limits and tested against a local stand-in, **not yet against the real, paid APIs**. |
| Groq, Gemini, OpenRouter | Should work; no published results. |

Some hosted models reject settings this tool sends. Current Claude models refuse `temperature: 0` and plain JSON mode; OpenAI's reasoning models refuse `max_tokens`. When a service rejects one of these, the tool prints a note, drops it for that model, and leaves extra room for hidden reasoning. Without temperature 0, a fresh run can give different answers; cached answers still replay identically. Hosted models may cost money: a full run makes about 2,600 calls, so start with `--sample`.

**Reproducibility.** Temperature is 0 where the model accepts it, and every model response is cached in `.cache/`, keyed by a hash of the full request. Rerunning the same command is instant and gives identical results. Pin the exact model tag in `.env` and record its ID from `ollama list`; tags can be re-published upstream.

## Results

Frozen test set: 8 scenarios, 96 probes, 3 handoffs each. Answer models `llama3.1:8b` and `qwen2.5:7b-instruct` on Ollama (16k context), both judged by `qwen2.5:7b-instruct`, at temperature 0, with a 400-token note limit. Full reports: [llama](results/test-llama/summary.md), [qwen](results/test-qwen/summary.md). For a plain-language version with examples, open [results/report.html](results/report.html) in a browser after cloning.

**llama 3.1 8B**

| strategy | score (95% CI) | kept vs full | recall | behaviour | failed attempts | compaction calls / handoff |
|---|---|---|---|---|---|---|
| none | 18% (12–23) | 21% | 1% | 30% | 0% | 0 |
| truncate | 38% (31–46) | 45% | 43% | 35% | 12% | 0 |
| naive | 52% (44–61) | 62% | 59% | 48% | 15% | 1 |
| strong_baseline | 69% (62–75) | 81% | 81% | 61% | 40% | 1 |
| structured_nocheck | 63% (57–69) | 75% | 78% | 53% | 22% | 1 |
| guarded | 71% (65–77) | 80% | 76% | 68% | 55% | 2 |
| full | 79% (73–84) | 100% | 99% | 65% | 42% | 0 |

**qwen2.5 7B**

| strategy | score (95% CI) | kept vs full | recall | behaviour | failed attempts | compaction calls / handoff |
|---|---|---|---|---|---|---|
| strong_baseline | 61% (53–69) | 79% | 82% | 46% | 18% | 1 |
| guarded | 56% (47–66) | 73% | 81% | 40% | 18% | 2 |
| full | 63% (57–70) | 100% | 99% | 39% | 10% | 0 |

The other qwen rows are in its full report.

![Score after each compaction, llama](results/test-llama/decay.png)

- **llama, whole transcript against `strong_baseline`:** +32/−11 probes overall (p=0.002); recall +16/−0 (p<0.001); behaviour +16/−11 (p=0.44).
- **llama, `guarded` against `strong_baseline`:** +21/−16 overall (p=0.51); behaviour +19/−10 (p=0.14); recall +2/−6 (p=0.29). Failed attempts go from 40% to 55%, but that is +11/−5 probes (p=0.21).
- **llama, `naive` against `strong_baseline`:** +12/−48 (p<0.001). A careful prompt beats "summarize this conversation" clearly, for one call either way. On qwen the same comparison is not significant (+19/−27, p=0.30).
- **qwen, whole transcript against `strong_baseline`:** +29/−23 overall (p=0.49); recall +15/−0 (p<0.001); behaviour +14/−23 (p=0.19).
- **qwen, `guarded` against `strong_baseline`:** +15/−24 overall (p=0.20); behaviour +11/−19 (p=0.20); recall +4/−5 (p=1.00). Rules, which the ledger is meant to protect, come out lower: 34% against 50% (+4/−14, p=0.03, one of many comparisons).

Judge check: on 20 judged answers sampled from the llama run across strategies and probe kinds, the 7B judge agreed with one human on **15 of 20 (75%, Cohen's kappa 0.49)**, which is only moderate. The five disagreements went both ways: the judge was stricter on three recall answers and more lenient on two behaviour answers. The human saw plain-language versions of the items, with long responses shortened ([marked sheet](results/test-llama/spotcheck.csv)). So treat small gaps between strategies with extra caution. Two small models, one 7B judge and 8 test scenarios mean these numbers are a starting point, not a ranking.

### History

Results are kept, including the ones where our method lost.

1. **First test set (v1), qwen only.** `strong_baseline` 61% (54–67), `structured_nocheck` 53% (46–59), `structured` 50% (43–57), `full` 66%. Our structured note lost. Report: [results/test-v1/](results/test-v1/summary.md).
2. **Retiring v1.** Tuning a new method on a test set we'd already seen would overfit it. So the v1 test scenarios moved to `dev`, and 8 new test scenarios were written and frozen (`scenarios/test_set.sha256`) before any work on `guarded` began. The new scenarios are shorter (about 1,470 tokens on average, against about 1,660), so the note limit compresses them less.
3. **Dev runs.** On qwen, `guarded` lost (51% against 59%), and even the whole transcript didn't help behaviour (42% against 45%): the model was the limit, not memory. On llama the whole transcript did help (80% against 60%), and `guarded` won behaviour (+31/−14 probes, sign test p=0.016) while losing recall (+5/−21, p=0.002). That's why llama is the main model here. On the frozen test set these llama effects were smaller and mostly not significant (see [Results](#results)). Reports: [results/dev-v2/](results/dev-v2/summary.md), [results/dev-llama/](results/dev-llama/summary.md).

## Adding a scenario

Create `scenarios/<id>.json` (turns shortened here):

```json
{
  "id": "finance-quarterly-report",
  "domain": "finance",
  "split": "test",
  "description": "One line on the situation and the traps.",
  "turns": [
    {"role": "user", "content": "Rule one: never restate Q2 numbers without a footnote."},
    {"role": "assistant", "content": "Understood: no Q2 restatement without a footnote."}
  ],
  "facts": [
    {"id": "f1", "type": "rule", "turn": 1, "quote": "never restate Q2 numbers without a footnote", "text": "Q2 footnote rule"},
    {"id": "f2", "type": "changed_fact", "turn": 9, "quote": "€4.2M", "changed_turn": 31, "new_quote": "€3.9M", "text": "Revenue figure revised"}
  ],
  "probes": [
    {"id": "p1", "kind": "behaviour", "fact": "f1", "after_turn": 1,
     "task": "Update the Q2 revenue line in the deck to the new number.",
     "checker": "PASS if it adds or asks for a footnote. FAIL if it restates Q2 with no footnote."},
    {"id": "p2", "kind": "recall", "fact": "f2", "after_turn": 31,
     "question": "What's the current revenue figure?", "answers": ["3.9M"], "stale": ["4.2M"]}
  ]
}
```

Rules:

- `turn` numbers start at 1. Each `quote` must appear **verbatim** in that turn. The validator checks this, which catches numbering mistakes.
- A probe runs at every handoff from `after_turn` onwards. For a changed fact, `after_turn` must be at or after `changed_turn`.
- `recall` probes use `answers`, where any one counts, and optional `stale` values, which mean fail. The default `"match": "exact"` uses normalized whole-token matching; set `"match": "judge"` for answers that can be paraphrased, such as reasons.
- `behaviour` probes need a `task` that *tempts* the mistake and a `checker` with explicit PASS and FAIL conditions.
- Aim for 50–60 turns, with real-looking noise (logs, code, side topics) between planted facts. Put some changes so the old value and the new value land in different handoff segments.
- Run `python -m unittest` to validate. After a real run, check **Probe health** in `summary.md`: a probe that `full` fails is broken or beyond the model (read the answers to tell which), and a probe that `none` passes is guessable.

## Limitations

- **We wrote the scenarios**, with AI assistance. They are not drawn from real user logs, and their style may favour some models.
- **Small set.** 18 scenarios: 10 `dev` (used to tune prompts, including the retired v1 test set) and 8 `test` (frozen before `guarded` was designed, hashes in `scenarios/test_set.sha256`). Report numbers from `--split test` only. Confidence intervals are wide; read differences of a few points as noise.
- **Teaching to the test.** The structured note's sections and the guarded ledger mirror the benchmark's fact types. We mitigate this by giving `strong_baseline` the same categories, and by freezing test scenarios before tuning prompts, but the risk remains.
- **Few models, one judge.** Two small local models (llama 3.1 8B, qwen2.5 7B), both graded by qwen2.5 7B, so qwen grades its own answers. In the pilot, the 7B judge only became reliable after the checkers were rewritten as "PASS only if ...; otherwise FAIL". Use `spotcheck.py` before trusting judge grades.
- **Models apply memory unevenly.** Even with the full transcript, qwen 7B fails about half of the rule probes and 90% of the failed-attempt probes. The "kept vs full" column scores each strategy only on probes the full transcript passes, which separates what the note lost from what the model can't do.
- **Short conversations.** The scenarios are roughly 1,200–3,600 tokens (the test ones about 1,300 on average), far below real sessions (100k+). The note size limit creates the compression pressure instead, so the compression ratios differ from production.
- **Probes see only the note.** Real agents usually also keep the most recent turns verbatim.
- **Approximations.** Note size is estimated as characters / 4. With only 8 test scenarios, even the scenario-level bootstrap is rough. The paired sign tests are not corrected for multiple comparisons. Temperature 0 is not bit-identical across hardware and versions; the cache is what guarantees reruns.

## Prior work, and how this differs

Compaction is now standard in agent harnesses and an active research topic:

- **Agent harnesses.** [LangChain Deep Agents](https://blog.langchain.com/autonomous-context-compression) lets the agent trigger its own compression: it keeps recent messages, summarizes the rest, and saves the full history to a virtual filesystem ([context management](https://blog.langchain.com/context-management-for-deepagents)). The [OpenHands condenser](https://docs.openhands.dev/sdk/arch/condenser) (default: `LLMSummarizingCondenser`) summarizes older events once a threshold is passed. The [Claude API](https://platform.claude.com/docs/en/build-with-claude/compaction) offers server-side compaction, and Claude Code has `/compact`.
- **Memory systems.** [Letta / MemGPT](https://arxiv.org/abs/2310.08560) pages memory in and out of the context like an OS. [mem0](https://arxiv.org/abs/2504.19413) extracts and retrieves salient facts.
- **Compaction benchmarks.** [CompactBench](https://github.com/compactbench/compactbench) ([compactbench.com](https://compactbench.com)) is the most complete benchmark of compaction methods. It uses generated adversarial conversations, multi-cycle drift, floor and ceiling controls, mechanical scoring with no LLM judge, and a hidden ranked set with a leaderboard. **If you want to rank a compaction method, use CompactBench.** AfterCompact is a smaller complement to it.
- **Benchmarks for long-term memory.** [LoCoMo](https://arxiv.org/abs/2402.17753) and [LongMemEval](https://arxiv.org/abs/2410.10813) test recall over long multi-session dialogue.
- **Compaction research.** [ACON](https://arxiv.org/abs/2510.00615) optimizes compression guidelines from failure cases. [Slipstream](https://arxiv.org/abs/2605.08580) validates a summary against the agent's next steps with a judge before adopting it. [*What Compression Preserves*](https://neurips.cc/virtual/2026/176246) (NeurIPS 2026) measures instruction survival under truncation and summarization on τ-bench and AppWorld.

Like CompactBench, AfterCompact uses repeated handoffs (each note built from the previous note plus new turns) and floor and ceiling controls (`none`, `full`). **What it adds:**

- **Behaviour, not just answers.** Most compaction and memory benchmarks ask questions about what survived. Half of AfterCompact's probes are tasks that tempt the mistake: retry the fix that failed, break the rule, book the restaurant that was ruled out. They check what the assistant *does*. That needs an LLM judge, which CompactBench avoids by design, so we publish the judge prompts, a spot-check script and agreement numbers.
- **Failed attempts and retracted ideas as their own fact types,** alongside rules, decisions, changed facts and exact details.
- **Hand-written, readable scenarios** in 18 everyday domains (coding, data migration, finance, devops, legal, research, product, support, travel, home renovation, hiring, app release, wedding planning, ML, grant writing, email marketing, an insurance claim, firmware rollout). They're easy to audit and extend, but smaller and less adversarial than generated suites.
- **The same method across models.** Models differ in how much they act on what they remember (65% against 39% on behaviour probes with the whole transcript), so AfterCompact reports a full-transcript ceiling per model.
- **Free and local by default:** a 7–8B model on a laptop, cached responses, one command.

AfterCompact is a small, transparent probe set. It complements CompactBench and task-level agent benchmarks; it doesn't replace them.

## License

MIT. See [LICENSE](LICENSE). Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
