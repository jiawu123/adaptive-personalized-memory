# TA Demonstration Guide

## 0. Three-minute live demonstration

Run from the repository root:

```bash
scripts/live_demo.sh
```

No API key, network connection, or pre-existing database is required. The script creates a temporary database and removes it on exit.

Suggested narration:

1. **First minute:** the vegetarian record is inserted, then the pescatarian correction triggers `CONTRADICTS`.
2. **Second minute:** point out `active` versus `superseded`; APM selects only the current diet record, while dense history can select both.
3. **Third minute:** show that concise answers globally and CSCI5120 step-by-step explanations remain active through `REFINES`, then show the persistent-store proof.

The key sentence is: "The old preference remains auditable but is excluded from ordinary APM retrieval."

If a shell-script execution issue occurs, use the equivalent built-in command:

```bash
PYTHONPATH=src python3 -m apm demo
```

For a model-backed result, show `results/preference_shift_deepseek_v3.json` after the local behavior demo. A live API call is optional and is not required for the demonstration.

## 1. One-command demo

```bash
PYTHONPATH=src python3 -m apm demo
```

Show the diet revision first:

1. `User is vegetarian` is inserted as an active preference.
2. `User is pescatarian` is classified as `CONTRADICTS`.
3. The old record becomes `superseded`; the new record is active.
4. APM selects only the pescatarian record for the dinner recommendation.
5. Dense history can select both records, illustrating why similarity alone is insufficient.

Show the scoped preference second:

1. The global preference is concise answers.
2. The CSCI5120 preference is step-by-step explanations.
3. `REFINES` keeps both active.
4. The course query selects the course-specific preference.

## 2. Persistent-store demonstration

```bash
rm -f /tmp/apm-demo.db
PYTHONPATH=src python3 -m apm observe --db /tmp/apm-demo.db --user alice --turn t1 --text "I'm vegetarian."
PYTHONPATH=src python3 -m apm observe --db /tmp/apm-demo.db --user alice --turn t2 --text "I've started eating fish — pescatarian now."
PYTHONPATH=src python3 -m apm ask --db /tmp/apm-demo.db --user alice --query "Recommend dinner."
PYTHONPATH=src python3 -m apm list --db /tmp/apm-demo.db --user alice
```

The `list` output is the audit trail: the old preference remains inspectable but is excluded from normal APM retrieval.

## 3. Reproduce the reported results

```bash
scripts/reproduce_offline.sh
```

Open `results/summary.md` and highlight:

- APM: 100% response rule pass and 0% stale selection on all 80 scenarios.
- Frozen test: 100% response rule pass and 0% stale selection on 32 scenarios.
- No-supersession ablation: response rule pass falls to 70%.
- No policy candidate improved validation performance, so version 0 was retained.

## 4. Scope statement for questions

The reported numbers are deterministic structural and string-rule results on synthetic PreferenceShift data. Model-backed OpenAI-compatible calls and public-benchmark loaders are implemented, but the submitted tables are not real-model public-benchmark results.
