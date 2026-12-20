# AfterCompact

**Your AI compacted its memory. Does it still behave?**

AfterCompact tests what an assistant *does* after its conversation has been compacted, again and again. Does it keep following your rules? Does it avoid retrying a fix that already failed? Does it use the current value instead of a stale one? It runs free on a local model with one command.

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
2. **Compares compaction methods** under the same size limit, including a typed handoff note with a survival check. Results are reported as they come out, including when a simpler prompt wins.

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
| `structured_nocheck` | Ours, without the survival check (ablation). |
| `structured` | **Ours.** See below. |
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

### Outputs

- `results/<timestamp>_<model>.json`: the raw run, with every note, response, grade and judge reason.
- `results/summary.md`: score per strategy, per fact type and per handoff, with 95% intervals (the wider of a probe-level and a scenario-level bootstrap). Also behaviour pass rate, note size, compaction calls and tokens, and a "probe health" list.
- `results/decay.png`: score after each successive handoff, one line per strategy.

## Quickstart (free, runs locally)

No paid API needed. Models run on your machine through [Ollama](https://ollama.com). The code talks to any OpenAI-compatible endpoint, so a free hosted tier (Groq, Gemini, OpenRouter) also works; see `.env.example`.

```bash
# 1. Python 3.11 env
python3.11 -m venv .venv && source .venv/bin/activate     # or: uv venv --python 3.11
pip install -r requirements.txt
cp .env.example .env

# 2. Offline checks (no model needed)
python -m unittest -v
python run.py --model fake --sample

# 3. Local model (separate terminal for the server)
brew install ollama                          # or the installer from ollama.com
OLLAMA_CONTEXT_LENGTH=16384 ollama serve     # default context is too small; prompts get cut silently
ollama pull qwen2.5:7b-instruct              # ~4.7 GB

# 4. Cheap check: 2 scenarios, 1 handoff
python run.py --model qwen2.5:7b-instruct --sample

# 5. Full run on the frozen test split: 3 handoffs, all strategies (several hours locally; reruns are instant)
python run.py --model qwen2.5:7b-instruct --split test

# 6. Check the judge against yourself
python spotcheck.py export results/<run>.json    # writes results/spotcheck.csv (20 items)
# fill the human_pass column with y/n
python spotcheck.py score results/spotcheck.csv  # agreement + Cohen's kappa
```

Useful flags: `--split dev|test|all`, `--judge-model` (grade with a different model), `--budget` (note size limit), `--scenarios id1,id2`, `--strategies naive,structured`.

**Reproducibility.** Temperature is 0, and every model response is cached in `.cache/`, keyed by a hash of the full request. Rerunning the same command is instant and gives identical results. Pin the exact model tag in `.env` and record its ID from `ollama list`; tags can be re-published upstream.

## Results

Frozen test set: 8 scenarios, 97 probes, 3 handoffs each, so 219 graded answers per strategy. The answer model and the judge are both `qwen2.5:7b-instruct` on Ollama, at temperature 0, with a 400-token note limit. Full report: [results/test-v1/summary.md](results/test-v1/summary.md).

| strategy | score (95% CI) | kept vs full | recall | behaviour | compaction calls / handoff |
|---|---|---|---|---|---|
| none | 13% (9–18) | 19% | 2% | 21% | 0 |
| truncate | 29% (24–35) | 39% | 32% | 27% | 0 |
| naive | 44% (36–52) | 62% | 59% | 34% | 1 |
| **strong_baseline** | **61% (54–67)** | **77%** | 79% | 48% | 1 |
| structured_nocheck | 53% (46–59) | 71% | 77% | 36% | 1 |
| structured | 50% (43–57) | 67% | 58% | 44% | 3 |
| full | 66% (60–73) | 100% | 97% | 45% | 0 |

![Score after each compaction](results/test-v1/decay.png)

- **A well-written single prompt won.** `strong_baseline` beat our structured note, 61% against 53%. On the 2 dev scenarios the two were roughly tied; on the frozen test set the baseline pulled ahead.
- **The survival check didn't pay off.** It scored 50% against 53% without it, at three times the compaction calls. Same on the dev set.
- **Each method keeps different things.** The structured note keeps decisions best (81% against 31%, from 16 probes) but loses on rules (38% against 56%) and exact details (71% against 88%).
- **Memory isn't the only problem.** Even with the whole transcript, the 7B model passed 0 of 40 "tried and failed" probes. Asked to redo something that already failed, it agrees and does it again. No strategy gets above 48% on behaviour. That is why the "kept vs full" column exists.
- **Every method decays after the first compaction.** `strong_baseline` and `structured_nocheck` lose the least.
- **36 of 97 probes failed even with the whole transcript.** We read them: the model goes along with the user instead of pushing back, and the judge is sometimes strict. We found no answer-key bugs. They are listed under "Probe health" in the summary.

Judge check: on 20 random judged answers, the 7B judge agreed with a human on **TBD**. One model answering and judging, and only 8 test scenarios, mean these numbers are a starting point, not a ranking.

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
- **Small set.** 10 scenarios: 2 `dev` (used to tune prompts) and 8 `test` (frozen before any results, hashes in `scenarios/test_set.sha256`). Report numbers from `--split test` only. Confidence intervals are wide; read differences of a few points as noise.
- **Teaching to the test.** The structured note's sections mirror the benchmark's fact types. We mitigate this by giving `strong_baseline` the same categories, and by fixing scenarios before tuning prompts, but the risk remains.
- **Few models.** The default is one small local model (qwen2.5 7B), which also judges itself unless you pass `--judge-model`. In the pilot, the 7B judge only became reliable after the checkers were rewritten as "PASS only if ...; otherwise FAIL". Use `spotcheck.py` before trusting judge grades.
- **Small models also apply memory unevenly.** Even with the full transcript, the 7B model breaks some rules and repeats every failed attempt it is asked to repeat (0 of 40 on the test set). The "kept vs full" column scores each strategy only on probes the full transcript passes, which separates what the note lost from what the model can't do.
- **Short conversations.** The scenarios are 2–4k tokens, far below real sessions (100k+). The note size limit creates the compression pressure instead, so the compression ratios differ from production.
- **Probes see only the note.** Real agents usually also keep the most recent turns verbatim.
- **Approximations.** Note size is estimated as characters / 4. Bootstrap intervals resample items, not scenarios, so they are optimistic. Temperature 0 is not bit-identical across hardware and versions; the cache is what guarantees reruns.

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
- **Hand-written, readable scenarios** in ten everyday domains (coding, data migration, finance, devops, legal, research, product, support, travel, home renovation). They're easy to audit and extend, but smaller and less adversarial than generated suites.
- **A survival check before discard.** It quizzes the turns being dropped. Slipstream instead validates against the agent's next steps. On a 7B model it didn't help (see Results).
- **Free and local by default:** a 7B model on a laptop, cached responses, one command.

AfterCompact is a small, transparent probe set. It complements CompactBench and task-level agent benchmarks; it doesn't replace them.

## License

MIT. See [LICENSE](LICENSE). Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
