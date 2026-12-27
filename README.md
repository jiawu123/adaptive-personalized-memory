# Adaptive Personalized Memory (APM)

CSCI5120 Group 16 course project by Jia Wu. APM is an inspectable external-memory prototype for studying preference revision in long-horizon LLM agents.

The repository contains deterministic development checks and an OpenAI-compatible model pipeline. Development-suite outputs are implementation evidence, not claims of benchmark-level answer quality or superiority over commercial products.

## Implemented

- Structured memory records with provenance, scope, validity interval, status, importance, confidence, and utility.
- Atomic `CONTRADICTS` transitions: the new record becomes active and the old record becomes superseded.
- `REFINES` transitions: global and context-specific preferences remain active together.
- Duplicate confirmation without duplicate records.
- Cosine candidate scoring with recency, importance, utility, type matching, scope matching, and token-budget packing.
- No-memory, dense-history, and recency-history comparison modes.
- Optional OpenAI-compatible memory extraction, relation classification, and response generation.
- JSON validation, contradiction scope guards, request caching, retries, timeout controls, RPM throttling, and token/latency logs.
- Deterministic memory IDs, normalized subject/scope labels, and explicit-correction guards.
- Structured state checks using status, subject, scope, and source turn, plus full update and memory-store diagnostics.
- Twenty hand-authored PreferenceShift scenarios and eighty template-based development scenarios with template-level data splits.
- Component ablations and validation-gated policy selection with rollback.
- LoCoMo and normalized MemoryAgentBench JSON/JSONL input loaders.
- Exact Match, Substring Exact Match, and token-level F1 answer metrics.

## Requirements

Python 3.9 or newer. The core pipeline uses only the Python standard library. Large external datasets are not included.

## Quickstart

From the repository root:

```bash
PYTHONPATH=src python3 -m apm demo
```

The demo covers:

1. `vegetarian → pescatarian`: the old diet record is superseded and excluded from APM retrieval.
2. `concise answers + CSCI5120 step-by-step explanations`: both records remain active because their scopes differ.

Use a persistent store:

```bash
PYTHONPATH=src python3 -m apm observe --db apm.db --user alice --turn t1 --text "I'm vegetarian."
PYTHONPATH=src python3 -m apm observe --db apm.db --user alice --turn t2 --text "I've started eating fish — pescatarian now."
PYTHONPATH=src python3 -m apm ask --db apm.db --user alice --query "Recommend dinner."
PYTHONPATH=src python3 -m apm list --db apm.db --user alice
```

`--mode dense` and `--mode recency` search stored history, including superseded records. `--mode none` disables memory.

## Offline reproduction

```bash
python3 scripts/generate_preference_shift.py
scripts/reproduce_offline.sh
```

The reproduction script runs the demo, both PreferenceShift datasets, four ablations, validation-only policy search, frozen-test evaluation, and result summarization. It writes raw JSON artifacts plus `results/summary.md` and `results/summary.json` under `results/`.

## Phase 2 materials

- [Final project report](docs/FINAL_REPORT.md)
- [Offline result summary](results/summary.md)
- [TA demonstration guide](docs/DEMO_GUIDE.md)
- [Submission guide](docs/SUBMISSION.md)
- [Final presentation](materials/CSCI5120_Group16_Final_Presentation.pptx)
- [Presentation PDF](materials/CSCI5120_Group16_Final_Presentation.pdf)
- [Google Slides](https://docs.google.com/presentation/d/1a5pTOx4QCdMIZqwuw67qRyKOL8parKTq3f9gzPT08gE/edit?usp=sharing)
- [Presentation notes](materials/PRESENTATION_NOTES.md)

## PreferenceShift evaluation

| File | Purpose |
| --- | --- |
| `data/preference_revision.json` | Six original smoke scenarios |
| `data/preference_shift.json` | Twenty hand-authored development scenarios |
| `data/preference_shift_80.json` | Eighty generated scenarios with template-level development/validation/test splits |

Run the deterministic pipeline:

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --output results/preference_shift_80_offline.json
```

Select methods or splits explicitly:

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --methods dense,apm --splits development
```

Reported fields include state accuracy, gold-content retrieval, stale-selection rate, string-rule response pass rate, selected tokens, and model usage when enabled. The 80-scenario structured check verifies required status/subject/scope/source records without penalizing additional valid extracted facts. Response rubrics include reviewed synonyms such as `in detail` and `briefly`; unrelated clarification or conflict responses are rejected for scoped-preference cases. String-rule response checks are not LLM-judge scores. The generated 80-scenario file is pipeline-development data and still requires manual validation before being used as a final research test set.

## Model-backed experiments

Set `OPENAI_API_KEY`, select a model, and add `--llm-memory` to enable model-based writing and relation classification:

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --model MODEL_NAME \
  --base-url PROVIDER_OPENAI_COMPATIBLE_URL \
  --llm-memory \
  --cache .cache/llm.sqlite3 \
  --timeout 300 --retries 3 \
  --output results/preference_shift_llm.json
```

For DeepSeek Flash:

```bash
export OPENAI_API_KEY="your DeepSeek API key"
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --model deepseek-flash \
  --base-url https://api.deepseek.com \
  --llm-memory \
  --cache .cache/llm.sqlite3 \
  --output results/preference_shift_deepseek.json
```

For Kimi Open Platform:

```bash
export OPENAI_API_KEY="your Kimi Open Platform API key"
export OPENAI_BASE_URL="https://api.moonshot.cn/v1"
export OPENAI_MODEL="kimi-k3.1-pro"
```

`OPENAI_MODEL` and `OPENAI_BASE_URL` replace the corresponding flags. CLI values take precedence. `MOONSHOT_API_KEY` is accepted when `OPENAI_API_KEY` is unset. Keys and endpoints must belong to the same provider. Kimi K3 and K3.1 model names omit the temperature field because these models use fixed temperature.

Use a separate output file for each backbone model. Every compared method within one run uses the same model and configuration. Cache keys include the endpoint and model.

The writer prompts for numeric importance/confidence and also accepts `low`, `medium`, `high`, and `critical` labels, numeric strings, common memory-type aliases, and string booleans for tolerant model-output parsing. Explicit temporal cues such as `now`, `switched`, and `moved` activate the correction guard even if the model omits that flag.

After an online run, `--cache-only` replays matching responses without API credentials or network access. A missing cache entry fails explicitly. Deterministic memory IDs make relation-classification requests reusable across repeated runs; older results created with random UUIDs require one online regeneration.

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --model deepseek-flash \
  --base-url https://api.deepseek.com \
  --llm-memory \
  --cache .cache/llm.sqlite3 \
  --cache-only \
  --output results/preference_shift_cached.json
```

## Ablations

```bash
PYTHONPATH=src python3 -m apm ablate \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --output results/ablations.json
```

Variants:

- `full`
- `no_supersession`
- `no_recency_importance`
- `no_utility`

Use `--splits test` only after the configuration is frozen. The output contains per-scenario responses and deltas from full APM.

## Validation-only policy selection

```bash
PYTHONPATH=src python3 -m apm tune \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --candidates configs/policy_candidates.json \
  --output results/policy_tuning.json \
  --policy-output results/tuned_policy.json
```

The controller evaluates only the `validation` split. A candidate is promoted only when the primary response metric improves without stale-memory error increasing beyond `--stale-tolerance`. Versions and rollback are supported. The selected configuration can then be evaluated on the frozen test split:

```bash
PYTHONPATH=src python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --config results/tuned_policy.json \
  --splits test
```

Add model flags to `ablate` or `tune` for model-backed experiments. Use the same cache file to avoid repeating identical calls.

## Public benchmark inputs

### LoCoMo

Download `data/locomo10.json` from the [official LoCoMo repository](https://github.com/snap-research/locomo), then validate the local file:

```bash
PYTHONPATH=src python3 -m apm benchmark-info \
  --format locomo \
  --data /path/to/locomo10.json \
  --categories 1,2 \
  --limit-conversations 1
```

The loader handles multi-session dialogue turns, speaker names, session timestamps, QA answers, evidence IDs, and categories.

### MemoryAgentBench

The [official MemoryAgentBench repository](https://github.com/HUST-AI-HYZ/MemoryAgentBench) distributes evaluation records through external datasets. Export records to JSON arrays or JSONL with `context`, `questions`, `answers`, and `metadata`, then run:

```bash
PYTHONPATH=src python3 -m apm benchmark-info \
  --format memoryagentbench \
  --data /path/to/records.jsonl
```

Parquet conversion is intentionally separate from the zero-dependency core. The loader supports normalized records, and the FactConsolidation parser validates numbered statements and duplicate serials.

`apm.metrics` provides normalized Exact Match, Substring Exact Match, and token F1 for generated answers.

## Configuration and API troubleshooting

`configs/default.json` contains retrieval depth, `k`, token budget, recency scale, and ranking weights.

- `401`: check the key and provider endpoint together.
- `403`: check provider permissions and model access.
- `429`: distinguish insufficient balance from RPM/concurrency limits. For an account limited to 3 RPM, use `--rpm 2 --retries 5`.
- `IncompleteRead` or timeout: retry with the same cache and optionally `--timeout 300 --retries 3`.

Rate-limit responses respect numeric `Retry-After` headers and otherwise use capped exponential backoff. Billing errors fail immediately. Evaluation logs record attempts, request retries, API calls, cache hits, tokens, and latency.

## Architecture

```text
User turn → Memory Writer → Relation Classifier → SQLiteMemoryStore
                                                   ↓
Query → Embedding → Filter → Rank → Token packing → Responder
```

The main extension points are `writer.py`, `updater.py`, `embeddings.py`, and the responder interface in `agent.py`. Next research stages are real-model PreferenceShift runs, manual scenario validation, full public-benchmark execution, semantic/LLM-judge evaluation, and final result analysis.

## Repository status

This repository contains the Phase 2 implementation and reproducible offline materials. Reported tables are deterministic structural and string-rule results on synthetic PreferenceShift data; real-model public-benchmark results are not claimed. Market documentation and author-reported paper results are separate from this repository's experimental output.

Group 16 is a one-person group. Jia Wu is responsible for 100% of the project work.
