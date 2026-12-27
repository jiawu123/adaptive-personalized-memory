# Final Presentation Notes

## Slide 1 — Title
Introduce APM as an external-memory layer for preference revision. Group 16 is a one-person project by Jia WU.

## Slide 2 — Motivation
Use the vegetarian-to-pescatarian example. Similarity retrieval can return both statements; the key problem is current validity and scope.

## Slide 3 — Research questions
Cover comparison with baselines, explicit supersession, and validation-only policy adaptation. The base LLM remains frozen.

## Slide 4 — Architecture
Walk from user turns through writing and relation classification to SQLite, then from query through filtering, ranking, token packing, and response generation. The policy controller uses validation data only.

## Slide 5 — Memory revision
Explain `CONTRADICTS` and `REFINES`. Superseded records stay in the audit trail but leave ordinary retrieval. Global and course-specific preferences can coexist.

## Slide 6 — Retrieval and implementation
List the ranking features and token budget. Mention Python 3.9+, SQLite, standard-library core, OpenAI-compatible model support, caching, retries, and logging.

## Slide 7 — Evaluation
Describe 80 synthetic scenarios with 32/16/32 development/validation/test splits. Metrics are structural and string-rule metrics, not LLM-judge scores.

## Slide 8 — Main results
APM achieves 100% rule pass and zero stale selection on all 80 scenarios. On the 32 test scenarios, APM achieves 100% rule pass, zero stale selection, and 4.625 selected tokens.

## Slide 9 — Ablation and policy gate
Removing supersession reduces state accuracy to 40% and rule pass to 70%. No tuning candidate improved validation performance, so the incumbent remained selected.

## Slide 10 — Demo
Run `PYTHONPATH=src python3 -m apm demo`. Show the active/superseded states and the scoped CSCI5120 refinement.

## Slide 11 — Contributions and limitations
Emphasize the working inspectable prototype, explicit revision handling, controlled comparisons, and reproducibility. State that real-model and full public-benchmark results are not part of the submitted tables.

## Slide 12 — Reproduction and links
Run `scripts/reproduce_offline.sh`. End with the GitHub repository and Google Slides links and take questions.
