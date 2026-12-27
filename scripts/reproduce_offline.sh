#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
mkdir -p results

python3 -m apm demo --json > results/demo_offline.json
python3 -m apm evaluate \
  --data data/preference_shift.json \
  --config configs/default.json \
  --output results/preference_shift_20_offline.json
python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --output results/preference_shift_80_offline.json
python3 -m apm ablate \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --output results/ablations_offline.json
python3 -m apm tune \
  --data data/preference_shift_80.json \
  --config configs/default.json \
  --candidates configs/policy_candidates.json \
  --output results/policy_tuning_offline.json \
  --policy-output results/tuned_policy_offline.json
python3 -m apm evaluate \
  --data data/preference_shift_80.json \
  --config results/tuned_policy_offline.json \
  --splits test \
  --output results/preference_shift_80_test_offline.json
python3 scripts/summarize_results.py
