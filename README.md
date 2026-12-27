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
- A persistent CLI, an end-to-end demo, and twenty hand-authored PreferenceShift development scenarios.
- Optional OpenAI-compatible memory extraction, relation classification, and response generation.
- JSON responses with schema validation, scope guards for contradictions, and per-call token/latency logs.
- Optional SQLite response caching with separate API-call and cache-hit counts.
- Detailed evaluation artifacts with dataset hashes, selected memory IDs, response text, and per-scenario metrics.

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

For real response generation, set `OPENAI_API_KEY` and add `--model MODEL_NAME`. Add `--llm-memory` on `observe` or `evaluate` to use the same model for memory extraction and relation classification. `--base-url` can select an OpenAI-compatible endpoint. Add `--cache .cache/llm.sqlite3` to reuse identical responses. Without `--model`, the pipeline uses deterministic rules and a deterministic responder.

`OPENAI_MODEL` and `OPENAI_BASE_URL` can replace the corresponding CLI flags. CLI values take precedence. The API key must belong to the provider selected by the base URL. `MOONSHOT_API_KEY` is also accepted when `OPENAI_API_KEY` is not set.

For Kimi API:

```bash
export OPENAI_API_KEY="your Kimi API key"
export OPENAI_BASE_URL="https://api.moonshot.cn/v1"
export OPENAI_MODEL="kimi-k3.1-pro"
```

Kimi K3 and K3.1 models use a fixed temperature. The client omits the temperature field for these model names, as required by the Kimi API compatibility documentation.

A `401 Unauthorized` response means that the provider rejected authentication. Check the key and endpoint together. A `403` response concerns permissions or model access. Provider error messages are included in diagnostics without printing the API key.

Interrupted responses, connection failures, timeouts, and malformed HTTP JSON responses are retried twice by default. Each request has a 180-second timeout. Adjust them with `--timeout 300 --retries 3` when needed. Successful requests are reused when `--cache` points to the same SQLite file. Evaluation logs include attempts and request retry counts.

For provider RPM limits, set `--rpm` below the account limit. For example, an account limited to 3 requests per minute can use `--rpm 2 --retries 5`. Rate-limit responses respect numeric `Retry-After` headers and otherwise use capped exponential backoff. Billing errors such as insufficient balance fail immediately instead of retrying.

Example with a model-backed write path:

```bash
PYTHONPATH=src python3 -m apm observe \
  --db apm.db --user alice --turn t3 \
  --text "I prefer tea now." \
  --model MODEL_NAME --llm-memory
```

## Structural evaluation

```bash
PYTHONPATH=src python3 -m apm evaluate --data data/preference_shift.json
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift.json \
  --output results/preference_shift_rules.json
```

Run the complete LLM pipeline and save every response, selected memory, and model call log:

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift.json \
  --model MODEL_NAME --llm-memory \
  --cache .cache/llm.sqlite3 \
  --output results/preference_shift_llm.json
```

The twenty included scenarios are synthetic development cases, not a published benchmark. The reported metrics are limited to:

- state accuracy against expected active and superseded records;
- gold-content retrieval rate;
- stale-selection rate;
- response pass rate under explicit string-matching rules;
- selected-token count;
- model token usage and latency when the LLM pipeline is enabled.

The string-matching response metric is not an LLM-judge score. Development-suite results are not evidence of superiority over commercial products. The earlier six-scenario file remains available as `data/preference_revision.json`.

## Configuration

`configs/default.json` contains retrieval depth, `k`, token budget, recency scale, and ranking weights. Pass it with `--config` on `demo`, `ask`, or `evaluate`.

## Architecture

```text
User turn → Memory Writer → Relation Classifier → SQLiteMemoryStore
                                                   ↓
Query → Embedding → Filter → Rank → Token packing → Responder
```

The main extension points are `writer.py`, `updater.py`, `embeddings.py`, and the responder interface in `agent.py`. The next research stages are real-model PreferenceShift runs, public benchmark loaders, semantic answer-quality evaluation, ablations, and validation-only policy adaptation.

## Repository status

This is Phase 2 implementation work in progress. Market documentation and author-reported paper results are separate from this repository's experimental output.

Group 16 is a one-person group. Jia Wu is responsible for 100% of the project work.
