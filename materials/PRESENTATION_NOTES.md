# Final Presentation Notes

## Slide 1 — Title
Introduce APM as an external-memory layer for preference revision. Group 16 is a one-person project by Jia WU.

## Slide 2 — Motivation
Use the vegetarian-to-pescatarian example. Similarity retrieval can return both statements; the key problem is current validity and scope.

## Slide 3 — Research questions
Cover comparison with baselines, explicit supersession, and validation-only policy adaptation. The base LLM remains frozen.

## Slide 4 — Product positioning
Explain that shared or persistent memory itself is not the claimed invention. ChatGPT and Claude integrate memory into their products; Mem0 and Zep provide mature memory platforms and temporal mechanisms; Letta and LangMem provide agent runtimes or memory primitives. APM's emphasis is transparent preference revision, explicit supersession, scope, auditability, and controlled stale-memory evaluation. Product documentation establishes features, not APM's experimental results.

## Slide 5 — Architecture
Walk from user turns through writing and relation classification to SQLite, then from query through filtering, ranking, token packing, and response generation. The policy controller uses validation data only.

## Slide 6 — Memory revision
Explain `CONTRADICTS` and `REFINES`. Superseded records stay in the audit trail but leave ordinary retrieval. Global and course-specific preferences can coexist.

## Slide 7 — Retrieval and implementation
List the ranking features and token budget. Mention Python 3.9+, SQLite, standard-library core, OpenAI-compatible model support, caching, retries, and logging.

## Slide 8 — Evaluation
Describe 80 synthetic scenarios with 32/16/32 development/validation/test splits. Metrics are structural and string-rule metrics, not LLM-judge scores. Distinguish deterministic offline evaluation from the separate DeepSeek Flash model-backed pilot.

## Slide 9 — Main results
The offline run verifies the implemented pipeline. The DeepSeek Flash pilot uses the same 80 scenarios: APM has 97.5% response rule pass and 0% stale selection, compared with 82.5% and 60% for dense history. Average selected-memory tokens are 6.575 versus 10.45. State that these remain synthetic, rule-scored results.

## Slide 10 — Ablation and policy gate
Removing supersession reduces state accuracy to 40% and rule pass to 70%. No tuning candidate improved validation performance, so the incumbent remained selected. The two remaining DeepSeek APM failures ask unnecessary clarification questions in scoped-preference cases.

## Slide 11 — Demo
Run `scripts/live_demo.sh`. Show the active/superseded states, the dinner response, dense-history comparison, and the scoped CSCI5120 refinement. The script uses a temporary local database and needs no API key.

## Slide 12 — Contributions and limitations
Emphasize the working inspectable prototype, explicit revision handling, controlled comparisons, real-model pilot, and reproducibility. Broader semantic evaluation and full public-benchmark runs remain future work.

## Slide 13 — Reproduction and links
Run `scripts/reproduce_offline.sh`. End with the GitHub repository and Google Slides links and take questions.
