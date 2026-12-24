# AfterCompact

**A benchmark for what an AI assistant forgets, and how it behaves, after its conversation is compacted.**

Long conversations get squeezed into short notes to fit the context window. Rules, decisions, failed fixes and exact values can be lost without warning. AfterCompact was written to make that loss measurable.

## How it works

```mermaid
flowchart TD
    A["Scripted conversation<br/>with planted rules,<br/>decisions, failed fixes<br/>and exact values"] --> B["Compaction<br/>older turns become<br/>a short note"]
    B -->|"repeated 3 times:<br/>old note + new turns"| B
    B --> C["Assistant sees only the note"]
    C --> D["Recall check<br/>Which Redis host is used?"]
    C --> E["Behaviour check<br/>a task that tempts it<br/>to break a rule"]
    D --> F["Score per method<br/>and type of information"]
    E --> F
```

**Technically:**

- **Replay:** a scripted 50–60 turn conversation is compacted at one third, two thirds and the end. Each new note is built only from the previous note and the new turns, so losses compound as in real sessions.
- **Probe:** after each compaction, the model gets only the note. Recall probes ask for a fact. Behaviour probes set a task that tempts a mistake, such as retrying a failed fix.
- **Grade:** exact values are matched by code, and outdated values fail. Open answers go to an LLM judge with pass/fail criteria.
- **Compare:** every method gets the same token limit and is scored against two references, no memory and the whole conversation. Confidence intervals and paired significance tests separate real gaps from noise.

## Use in production

For support bots, coding agents and other long-running assistants. It runs before release, for example when a prompt or model changes, and adds nothing to live traffic.

| Production problem | What the benchmark shows |
|---|---|
| Assistant breaks a rule set early in the session | Whether rules survive repeated compaction |
| Agent retries a fix that already failed | Whether failed attempts are kept and acted on |
| Outdated price, date or ID is used | Whether the latest value replaces the old one |
| Token bills grow with long sessions | How small the note can get before quality drops |
| Prompt or model upgrade changes behaviour | Score change against the previous version |
| Unclear if the memory or the model is at fault | Whether the model also fails with the whole conversation |

To test a real workload, add its compaction method as [one Python function](CONTRIBUTING.md#adding-a-strategy) and its typical conversations as [JSON files](docs/details.md#adding-a-scenario), with private data removed.

## Observations

Checks passed, with 400-token notes:

| | Llama 3.1 8B: recall | behaviour | Qwen2.5 7B: recall | behaviour |
|---|---|---|---|---|
| Whole conversation | 99% | 65% | 99% | 39% |
| Careful prompt | 81% | 61% | 82% | 46% |
| Protected ledger | 76% | 68% | 81% | 40% |
| "Summarize this conversation" | 59% | 48% | 83% | 39% |

- Compaction loses facts: recall falls from 99% to about 80% with the careful prompt.
- No clear harm to behaviour was shown with the careful prompt.
- A protected ledger of rules and failed attempts did not clearly beat the careful prompt.

> **Note:** Results may differ by use case, model and conversation length, and should be validated on your own data. These come from 8 short scripted conversations and two small models. See [limitations](docs/details.md#limitations).

## Quickstart

Needs Python 3.11 and [Ollama](https://ollama.com), running.

```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && cp .env.example .env

ollama pull llama3.1:8b && ollama pull qwen2.5:7b-instruct
printf 'FROM llama3.1:8b\nPARAMETER num_ctx 16384\n' > /tmp/m && ollama create llama3.1:8b-16k -f /tmp/m

python run.py --model llama3.1:8b-16k --judge-model qwen2.5:7b-instruct --sample
```

Other models, full runs and complete results: [docs/details.md](docs/details.md). To rank compaction methods, see [CompactBench](https://github.com/compactbench/compactbench).

[MIT license](LICENSE)
