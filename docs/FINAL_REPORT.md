# Adaptive Personalized Memory for Long-Horizon LLM Agents

**CSCI5120 Advanced Topics in Database Systems — Phase 2 Project Report**  
**Group 16:** Jia WU (1155270173), one-person group  
**Date:** December 27, 2026  
**Repository:** https://github.com/jiawu123/adaptive-personalized-memory

## Abstract

Long-horizon agents need to retain useful user information while stopping outdated preferences from influencing current answers. Adaptive Personalized Memory (APM) is an inspectable external-memory prototype that combines structured memory records, explicit supersession, scope-aware refinement, preference-aware ranking, token-budget packing, and validation-gated policy selection. The frozen base model is separated from memory updates. The repository includes an OpenAI-compatible model pipeline and a zero-dependency deterministic evaluation path. On the 80-scenario synthetic PreferenceShift development dataset, APM achieves 100% string-rule response pass rate and 0% stale-memory selection, compared with 50% and 60% for dense history retrieval. On the frozen 32-scenario test split, APM achieves 100% response rule pass and 0% stale selection with 4.625 average selected tokens. Removing supersession reduces response rule pass from 100% to 70% and state accuracy from 100% to 40% on the 80-scenario suite. These results validate the implemented pipeline on synthetic data; they are not public-benchmark or LLM-judge results.

## 1. Problem and Research Questions

A personal agent must decide what to remember, which memories are currently valid, and which memories fit the current query and context budget. Semantic similarity alone can retrieve an outdated preference together with its correction. APM addresses three research questions:

1. Can structured, preference-aware retrieval improve preference following over no-memory, recency-history, and dense-history baselines?
2. Does explicit supersession reduce the use of outdated preferences and facts?
3. Can a validation-gated controller adapt retrieval parameters without using held-out test data?

The project scope is text-based, single-user memory with a frozen LLM. The implementation uses synthetic data and does not collect private conversations.

## 2. System Design

### 2.1 Structured memory and provenance

Each memory stores a stable identifier, user, type, atomic content, subject, scope, source turn, validity interval, status, importance, confidence, utility, and revision links. Records are persisted in SQLite. Superseded records remain available for audit rather than being silently destroyed.

### 2.2 Revision and scope handling

The update manager supports `NEW`, `DUPLICATE`, `SUPPORTS`, `CONTRADICTS`, and `REFINES` behavior. A contradiction atomically activates the new record and supersedes the old one. A refinement keeps compatible global and context-specific preferences active. For example, a global preference for concise answers can coexist with step-by-step explanations for CSCI5120.

### 2.3 Budgeted retrieval

APM filters by user, active status, validity, and scope before ranking candidates. Its interpretable score combines cosine similarity, recency, importance, utility, memory-type matching, and scope matching. Selected memories are packed under a fixed token budget. No-memory, recency-history, and dense-history modes provide controlled comparisons.

### 2.4 Response generation and model integration

The responder receives the current query and selected memories. The offline responder applies deterministic scenario rules so that memory-update and retrieval behavior can be tested without API access. The model-backed path supports OpenAI-compatible extraction, relation classification, and response generation with schema validation, caching, retries, timeouts, RPM throttling, and token/latency logging.

### 2.5 Validation-gated adaptation

The policy controller searches a small predeclared configuration space on the validation split only. A candidate is promoted only when the primary response metric improves without exceeding the stale-error tolerance. Policy versions support retention and rollback. The controller cannot inspect test labels or modify model weights.

## 3. Implementation and Materials

The core implementation uses Python 3.9+ and the standard library. The repository contains:

- Memory writer, update manager, SQLite store, retriever, responder, and policy controller under `src/apm/`.
- Twenty hand-authored PreferenceShift scenarios and eighty template-generated scenarios under `data/`.
- Default and candidate policies under `configs/`.
- LoCoMo and normalized MemoryAgentBench input loaders and Exact Match, Substring Exact Match, and token F1 utilities.
- One-command offline reproduction, ablation, validation-only tuning, frozen-test evaluation, and result summarization under `scripts/`.
- Raw JSON outputs and a generated summary under `results/`.
- Final slides, presentation notes, demo instructions, and submission materials under `materials/` and `docs/`.

Large external datasets are not redistributed. README instructions describe how to acquire and validate them.

## 4. Experimental Setup

PreferenceShift contains 32 development, 16 validation, and 32 test scenarios with template-level splits. Scenarios cover diet, location, answer-style, course-scope, commitment, and irrelevant-memory cases. The same data, token budget, and deterministic responder are used for all methods.

Metrics are:

- **Gold recall:** whether a gold supporting memory is selected.
- **Stale selection rate:** whether a superseded memory is selected.
- **Response rule pass rate:** whether the deterministic response satisfies the scenario's string rule.
- **Average selected tokens:** context cost of selected memories.
- **State accuracy:** whether the resulting memory state is correct.

The 80 generated scenarios are pipeline-development data and require broader manual validation before being treated as a research benchmark. The string rules are implementation checks, not semantic LLM-judge scores.

## 5. Results

### 5.1 All 80 scenarios

| Method | Gold recall | Stale selection | Response rule pass | Avg. selected tokens |
| --- | ---: | ---: | ---: | ---: |
| No memory | 0.0% | 0.0% | 0.0% | 0.000 |
| Recency history | 100.0% | 60.0% | 60.0% | 9.550 |
| Dense history | 100.0% | 60.0% | 50.0% | 9.550 |
| APM | 100.0% | 0.0% | 100.0% | 5.525 |

APM uses 42.2% fewer selected tokens than either history baseline on this suite. The main difference comes from excluding superseded records and applying scope-aware selection.

### 5.2 Frozen test split

| Method | Scenarios | Gold recall | Stale selection | Response rule pass | Avg. selected tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| No memory | 32 | 0.0% | 0.0% | 0.0% | 0.000 |
| Recency history | 32 | 100.0% | 50.0% | 50.0% | 10.125 |
| Dense history | 32 | 100.0% | 50.0% | 75.0% | 10.125 |
| APM | 32 | 100.0% | 0.0% | 100.0% | 4.625 |

The held-out result supports the pipeline hypothesis on the synthetic suite. Its small, template-based scope limits external validity.

### 5.3 Ablation

| Variant | State accuracy | Response rule pass | Avg. selected tokens |
| --- | ---: | ---: | ---: |
| Full APM | 100.0% | 100.0% | 5.525 |
| No supersession | 40.0% | 70.0% | 8.250 |
| No recency/importance | 100.0% | 100.0% | 5.525 |
| No utility | 100.0% | 100.0% | 5.525 |

Supersession is the decisive mechanism on this suite. Removing recency/importance or utility does not change these deterministic results; this does not show that those features are useless on longer or more diverse interactions.

### 5.4 Policy adaptation

All four candidates attained the same 100% validation response rule pass as the incumbent. Because none improved the primary metric, version 0 was retained. This is a negative adaptation result: the gate prevented unnecessary policy changes, but no performance gain is claimed.

## 6. Qualitative Demonstration

In the diet demo, `User is vegetarian` is superseded by `User is pescatarian`. APM retrieves only the current diet record, while dense history can retrieve both. In the scoped demo, the global concise-answer preference and the CSCI5120 step-by-step preference remain active together; the course-specific record controls the course query. These examples make the revision audit trail and scope behavior directly inspectable.

## 7. Limitations and Future Work

- The reported results use deterministic responders and string rules on synthetic data. Real-model PreferenceShift runs and semantic or LLM-judge evaluation remain future work.
- The generated 80 scenarios require additional manual validation and greater linguistic and behavioral diversity.
- LoCoMo and MemoryAgentBench loaders are implemented, but full public-benchmark execution is not reported here.
- The exact small-scale retriever is appropriate for the prototype; larger deployments would require scalable indexing and latency evaluation.
- Utility feedback and ranking features need longer interactions to demonstrate measurable benefits.

## 8. Reproducibility

Run from the repository root:

```bash
scripts/reproduce_offline.sh
```

The script regenerates the demo, 20- and 80-scenario evaluations, ablations, validation-only policy selection, frozen-test evaluation, and result summaries. The dataset SHA-256 is `e359b68d8b9edeb563e5ce837bae24b84aa9ec3c89b0468f130d80ceae3ea7fb`. Event timestamps in the demo output can vary; reported evaluation metrics are deterministic.

## 9. Individual Contribution

Group 16 is a one-person group. Jia WU is responsible for 100% of the literature review, system design, implementation, experiments, analysis, report, and presentation.

## References

- Hu, Y., Wang, Y., & McAuley, J. (2026). *Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions.* ICLR. arXiv:2507.05257.
- Maharana, A., et al. (2024). *Evaluating Very Long-Term Conversational Memory of LLM Agents.* arXiv:2402.17753.
- Salemi, A., Mysore, S., Bendersky, M., & Zamani, H. (2024). *LaMP: When Large Language Models Meet Personalization.* ACL 2024.
- Xu, W., Liang, Z., Mei, K., Gao, H., Tan, J., & Zhang, Y. (2025). *A-MEM: Agentic Memory for LLM Agents.* NeurIPS 2025. arXiv:2502.12110.
- Zhong, W., et al. (2024). *MemoryBank: Enhancing Large Language Models with Long-Term Memory.* AAAI 2024.
