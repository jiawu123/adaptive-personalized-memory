# Adaptive Personalized Memory (APM)

CSCI5120 Group 16 course project by Jia Wu. APM is an inspectable external-memory prototype for studying preference revision in long-horizon LLM agents.

The current implementation is a deterministic reference pipeline. It supports explicit supersession, scoped preferences, budgeted retrieval, persistent SQLite storage, and structural comparisons with dense and recency baselines. It does not claim benchmark-level answer-quality results.

## Implemented

- Structured memory records with provenance, scope, validity interval, status, importance, confidence, and utility.
- Atomic `CONTRADICTS` transitions: the new record becomes active and the old record becomes superseded.
- `REFINES` transitions: global and context-specific preferences remain active together.
- Duplicate confirmation without duplicate records.
- Cosine candidate scoring with recency, importance, utility, type matching, scope matching, and token-budget packing.
- Dense-history and recency-history baselines that retain superseded records for comparison.
- A persistent CLI, an end-to-end demo, and a small structural evaluation suite.
- Optional OpenAI-compatible response generation. Memory extraction and relation classification currently use deterministic rules.

## Requirements

Python 3.9 or newer. The core pipeline uses only the Python standard library.

## Run the demo

From the repository root:

```bash
PYTHONPATH=src python3 -m apm demo
```

The demo covers two cases:

1. `vegetarian → pescatarian`: the old diet record is superseded and excluded from APM retrieval.
2. `concise answers + CSCI5120 step-by-step explanations`: both records remain active because their scopes differ.

For JSON output:

```bash
PYTHONPATH=src python3 -m apm demo --json
```

## Use a persistent memory store

```bash
PYTHONPATH=src python3 -m apm observe --db apm.db --user alice --turn t1 --text "I'm vegetarian."
PYTHONPATH=src python3 -m apm observe --db apm.db --user alice --turn t2 --text "I've started eating fish — pescatarian now."
PYTHONPATH=src python3 -m apm ask --db apm.db --user alice --query "Recommend dinner."
PYTHONPATH=src python3 -m apm list --db apm.db --user alice
```

Use `--mode dense` or `--mode recency` on `ask` to compare retrieval behavior. These modes intentionally search the full stored history. `--mode none` disables memory.

For real response generation, set `OPENAI_API_KEY` and add `--model MODEL_NAME`. `--base-url` can select an OpenAI-compatible endpoint. Without `--model`, the demo uses a deterministic responder so that the memory mechanics can be checked without an API call.

## Structural evaluation

```bash
PYTHONPATH=src python3 -m apm evaluate --data data/preference_revision.json
PYTHONPATH=src python3 -m apm evaluate --data data/preference_revision.json --output results/structural.json
```

The six included scenarios are synthetic smoke cases, not a published benchmark. The reported metrics are limited to:

- state accuracy against expected active and superseded records;
- gold-content retrieval rate;
- stale-selection rate;
- selected-token count.

They are not LLM answer accuracy, preference-following accuracy, or evidence of superiority over commercial products.

## Configuration

`configs/default.json` contains retrieval depth, `k`, token budget, recency scale, and ranking weights. Pass it with `--config` on `demo`, `ask`, or `evaluate`.

## Architecture

```text
User turn → RuleBasedWriter → RuleBasedUpdateManager → SQLiteMemoryStore
                                                         ↓
Query → Embedding → Filter → Rank → Token packing → Responder
```

The main extension points are `writer.py`, `updater.py`, `embeddings.py`, and the responder interface in `agent.py`. The next research stages are LLM-based extraction and relation classification, public benchmark loaders, answer-quality metrics, ablations, and validation-only policy adaptation.

## Repository status

This is Phase 2 implementation work in progress. Market documentation and author-reported paper results are separate from this repository's experimental output.

Group 16 is a one-person group. Jia Wu is responsible for 100% of the project work.
