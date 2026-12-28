#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
export PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}"
workdir="$(mktemp -d)"
trap 'rm -rf "$workdir"' EXIT
db="$workdir/apm-live.db"

printf '\n=== 1. End-to-end revision and scope demo ===\n\n'
python3 -m apm demo

printf '\n=== 2. Persistent-store proof ===\n\n'
python3 -m apm observe --db "$db" --user live --turn t1 --text "I'm vegetarian." >/dev/null
python3 -m apm observe --db "$db" --user live --turn t2 --text "I've started eating fish — pescatarian now." >/dev/null

python3 - <<'PY' "$db"
import json
import os
import subprocess
import sys

db = sys.argv[1]
env = dict(os.environ)
def call(*args):
    output = subprocess.check_output([sys.executable, "-m", "apm", *args], env=env, text=True)
    return json.loads(output)

answer = call("ask", "--db", db, "--user", "live", "--query", "Recommend dinner.")
memories = call("list", "--db", db, "--user", "live")
print("Current memories:")
for memory in memories:
    print(f"  {memory['status']:10} {memory['content']}  (source: {memory['source_turn_id']})")
print("\nSelected for APM:")
for item in answer["selected"]:
    memory = item["memory"]
    print(f"  {memory['content']}  [{memory['status']}]")
print(f"\nResponse: {answer['text']}")
print("\nThe old preference remains auditable but is excluded from ordinary APM retrieval.")
PY

printf '\n=== Demo complete ===\n'
