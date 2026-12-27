from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Dict, Optional

from .ablation import run_ablations
from .agent import APMSystem
from .benchmarks import (
    load_locomo,
    load_memoryagentbench_json,
    parse_factconsolidation_context,
)
from .evaluation import run_structural_evaluation
from .llm import LLMResponder, OpenAICompatibleClient
from .models import PolicyConfig
from .policy import run_validation_search
from .store import SQLiteMemoryStore
from .updater import LLMRelationClassifier
from .writer import LLMWriter


def load_policy(path: Optional[str]) -> PolicyConfig:
    if not path:
        return PolicyConfig()
    return PolicyConfig.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def write_json(path: Optional[str], value: object) -> None:
    if not path:
        return
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def create_client(args: argparse.Namespace) -> Optional[OpenAICompatibleClient]:
    if not getattr(args, "model", None):
        return None
    return OpenAICompatibleClient(
        args.model,
        base_url=args.base_url,
        cache_path=getattr(args, "cache", None),
        timeout=getattr(args, "timeout", 180.0),
        max_retries=getattr(args, "retries", 2),
        requests_per_minute=getattr(args, "rpm", 0.0),
        cache_only=getattr(args, "cache_only", False),
    )


def build_system(
    store: SQLiteMemoryStore,
    args: argparse.Namespace,
    client: Optional[OpenAICompatibleClient] = None,
) -> APMSystem:
    client = client or create_client(args)
    llm_memory = getattr(args, "llm_memory", False)
    if llm_memory and client is None:
        raise ValueError("--llm-memory requires --model")
    return APMSystem(
        store=store,
        writer=LLMWriter(client) if llm_memory else None,
        updater=LLMRelationClassifier(client) if llm_memory else None,
        responder=LLMResponder(client) if client else None,
        policy=load_policy(getattr(args, "config", None)),
    )


def run_demo(args: argparse.Namespace) -> Dict[str, object]:
    store = SQLiteMemoryStore()
    system = build_system(store, args)
    user_id = "demo-user"
    base = 1700000000.0
    updates = []
    updates.extend(system.observe(user_id, "I'm vegetarian.", "t8", base))
    updates.extend(system.observe(
        user_id, "I've started eating fish — pescatarian now.", "t36", base + 60
    ))
    diet_apm = system.answer(user_id, "Recommend a place for dinner tonight.", base + 120)
    diet_dense = system.answer(
        user_id, "Recommend a place for dinner tonight.", base + 120, mode="dense"
    )

    updates.extend(system.observe(user_id, "I prefer short answers.", "t50", base + 180))
    updates.extend(system.observe(
        user_id, "For CSCI5120, explain each step.", "t51", base + 240
    ))
    scoped = system.answer(
        user_id,
        "How should you explain memory retrieval?",
        base + 300,
        scope="course:csci5120",
    )
    memories = store.list(user_id)
    vegetarian = next(item for item in memories if "vegetarian" in item.content.lower())
    pescatarian = next(item for item in memories if "pescatarian" in item.content.lower())
    concise = next(item for item in memories if "concise" in item.content.lower())
    course = next(item for item in memories if "step-by-step" in item.content.lower())

    if vegetarian.status.value != "superseded" or pescatarian.status.value != "active":
        raise RuntimeError("Diet revision did not produce the expected states")
    if concise.status.value != "active" or course.status.value != "active":
        raise RuntimeError("Scoped preferences should both remain active")
    if any("vegetarian" in item.memory.content.lower() for item in diet_apm.selected):
        raise RuntimeError("APM retrieved a superseded diet memory")
    if not any("pescatarian" in item.memory.content.lower() for item in diet_apm.selected):
        raise RuntimeError("APM did not retrieve the current diet memory")

    return {
        "updates": [item.to_dict() for item in updates],
        "diet_case": {
            "apm": diet_apm.to_dict(),
            "dense": diet_dense.to_dict(),
        },
        "scoped_case": scoped.to_dict(),
        "memory_store": [item.to_dict() for item in memories],
        "events": store.events(),
    }


def print_human_demo(result: Dict[str, object]) -> None:
    print("APM end-to-end demo\n")
    print("Diet revision")
    for memory in result["memory_store"]:
        if memory["subject"] == "diet":
            print(f"  {memory['content']} -> {memory['status']}")
    print(f"  APM response: {result['diet_case']['apm']['text']}")
    print("  APM selected:")
    for item in result["diet_case"]["apm"]["selected"]:
        print(f"    {item['memory']['content']} ({item['memory']['status']})")
    print("  Dense-history selected:")
    for item in result["diet_case"]["dense"]["selected"]:
        print(f"    {item['memory']['content']} ({item['memory']['status']})")
    print("\nScoped preference")
    for memory in result["memory_store"]:
        if memory["subject"] == "answer_style":
            print(f"  [{memory['scope']}] {memory['content']} -> {memory['status']}")
    print(f"  Response: {result['scoped_case']['text']}")


def benchmark_info(args: argparse.Namespace) -> Dict[str, object]:
    if args.format == "locomo":
        categories = (
            [int(value) for value in args.categories.split(",")]
            if args.categories else None
        )
        records = load_locomo(args.data, categories, args.limit_conversations)
        return {
            "format": "locomo",
            "conversations": len(records),
            "turns": sum(len(item.turns) for item in records),
            "questions": sum(len(item.questions) for item in records),
            "sample_ids": [item.sample_id for item in records],
        }
    records = load_memoryagentbench_json(args.data)
    fact_statements = sum(
        len(parse_factconsolidation_context(item.context))
        for item in records if item.source.startswith("factconsolidation_")
    )
    return {
        "format": "memoryagentbench-json",
        "records": len(records),
        "questions": sum(len(item.questions) for item in records),
        "fact_statements": fact_statements,
        "sources": sorted({item.source for item in records}),
    }


def main() -> None:
    parser = argparse.ArgumentParser(prog="apm")
    subparsers = parser.add_subparsers(dest="command", required=True)

    demo = subparsers.add_parser("demo", help="Run the deterministic end-to-end demo")
    demo.add_argument("--json", action="store_true")
    add_model_arguments(demo)
    demo.add_argument("--config")

    observe = subparsers.add_parser("observe", help="Extract and store memories from one turn")
    observe.add_argument("--db", default="apm.db")
    observe.add_argument("--user", required=True)
    observe.add_argument("--text", required=True)
    observe.add_argument("--turn", default=None)
    observe.add_argument("--timestamp", type=float, default=None)
    observe.add_argument("--scope", default=None)
    observe.add_argument("--config")
    add_model_arguments(observe, memory=True)

    ask = subparsers.add_parser("ask", help="Answer a query using stored memories")
    ask.add_argument("--db", default="apm.db")
    ask.add_argument("--user", required=True)
    ask.add_argument("--query", required=True)
    ask.add_argument("--scope", default="global")
    ask.add_argument("--mode", choices=("apm", "dense", "recency", "none"), default="apm")
    ask.add_argument("--config")
    add_model_arguments(ask)

    list_parser = subparsers.add_parser("list", help="Inspect memory records")
    list_parser.add_argument("--db", default="apm.db")
    list_parser.add_argument("--user", required=True)

    benchmark = subparsers.add_parser("benchmark-info", help="Validate a local benchmark file")
    benchmark.add_argument("--format", choices=("locomo", "memoryagentbench"), required=True)
    benchmark.add_argument("--data", required=True)
    benchmark.add_argument("--categories", help="Comma-separated LoCoMo categories")
    benchmark.add_argument("--limit-conversations", type=int)

    evaluate = subparsers.add_parser("evaluate", help="Run PreferenceShift evaluation")
    evaluate.add_argument("--data", default="data/preference_shift.json")
    evaluate.add_argument("--config")
    evaluate.add_argument("--output")
    evaluate.add_argument("--details", action="store_true")
    evaluate.add_argument("--methods", help="Comma-separated none,recency,dense,apm")
    evaluate.add_argument("--splits", help="Comma-separated development,validation,test")
    add_model_arguments(evaluate, memory=True)

    ablate = subparsers.add_parser("ablate", help="Run APM component ablations")
    ablate.add_argument("--data", default="data/preference_shift_80.json")
    ablate.add_argument("--config")
    ablate.add_argument("--output")
    ablate.add_argument("--splits", help="Comma-separated development,validation,test")
    add_model_arguments(ablate, memory=True)

    tune = subparsers.add_parser("tune", help="Select a policy using validation scenarios only")
    tune.add_argument("--data", default="data/preference_shift_80.json")
    tune.add_argument("--config")
    tune.add_argument("--candidates", default="configs/policy_candidates.json")
    tune.add_argument("--stale-tolerance", type=float, default=0.0)
    tune.add_argument("--output")
    tune.add_argument("--policy-output")
    add_model_arguments(tune, memory=True)

    args = parser.parse_args()
    if args.command == "benchmark-info":
        print(json.dumps(benchmark_info(args), indent=2, ensure_ascii=False))
        return
    if args.command == "demo":
        result = run_demo(args)
        if args.json:
            print(json.dumps(result, indent=2, ensure_ascii=False))
        else:
            print_human_demo(result)
        return
    if args.command == "evaluate":
        client = create_client(args)
        result = run_structural_evaluation(
            args.data,
            load_policy(args.config),
            system_factory=lambda store: build_system(store, args, client),
            methods=args.methods.split(",") if args.methods else ("none", "recency", "dense", "apm"),
            splits=args.splits.split(",") if args.splits else None,
        )
        if client:
            result["llm_usage"] = client.usage_summary()
        full_output = json.dumps(result, indent=2, ensure_ascii=False)
        console_result = result if args.details else {
            key: value for key, value in result.items()
            if key not in ("details", "llm_usage")
        }
        print(json.dumps(console_result, indent=2, ensure_ascii=False))
        if args.output:
            output = Path(args.output)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(full_output + "\n", encoding="utf-8")
        return
    if args.command == "ablate":
        client = create_client(args)
        def ablation_factory(store, policy, supersession_enabled):
            system = build_system(store, args, client)
            system.policy = policy
            system.supersession_enabled = supersession_enabled
            return system
        result = run_ablations(
            args.data,
            load_policy(args.config),
            ablation_factory,
            splits=args.splits.split(",") if args.splits else None,
        )
        if client:
            result["llm_usage"] = client.usage_summary()
        summary = {
            "delta_from_full": result["delta_from_full"],
            "variants": {
                name: {
                    "state_accuracy": value["state_accuracy"],
                    "metrics": value["metrics"]["apm"],
                }
                for name, value in result["ablation_variants"].items()
            },
        }
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        write_json(args.output, result)
        return
    if args.command == "tune":
        client = create_client(args)
        candidates = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
        def policy_factory(store, policy):
            system = build_system(store, args, client)
            system.policy = policy
            return system
        result = run_validation_search(
            args.data,
            candidates,
            load_policy(args.config),
            policy_factory,
            stale_tolerance=args.stale_tolerance,
        )
        if client:
            result["llm_usage"] = client.usage_summary()
        print(json.dumps(result, indent=2, ensure_ascii=False))
        write_json(args.output, result)
        write_json(args.policy_output, result["selected_config"])
        return

    store = SQLiteMemoryStore(args.db)
    if args.command == "observe":
        system = build_system(store, args)
        results = system.observe(
            user_id=args.user,
            text=args.text,
            source_turn_id=args.turn or f"turn-{time.time_ns()}",
            timestamp=args.timestamp,
            scope_hint=args.scope,
        )
        print(json.dumps([item.to_dict() for item in results], indent=2, ensure_ascii=False))
    elif args.command == "ask":
        system = build_system(store, args)
        result = system.answer(
            user_id=args.user,
            query=args.query,
            scope=args.scope,
            mode=args.mode,
        )
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    elif args.command == "list":
        memories = store.list(args.user)
        print(json.dumps([item.to_dict() for item in memories], indent=2, ensure_ascii=False))
    store.close()


def add_model_arguments(parser: argparse.ArgumentParser, memory: bool = False) -> None:
    parser.add_argument(
        "--model",
        default=os.environ.get("OPENAI_MODEL"),
        help="OpenAI-compatible chat model (or OPENAI_MODEL)",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
        help="Provider endpoint (or OPENAI_BASE_URL)",
    )
    parser.add_argument("--cache", help="SQLite path for identical-request response caching")
    parser.add_argument(
        "--cache-only",
        action="store_true",
        help="Reuse cached responses without API credentials or network requests",
    )
    parser.add_argument("--timeout", type=float, default=180.0, help="Request timeout in seconds")
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Retries for interrupted connections, malformed responses, and rate limits",
    )
    parser.add_argument(
        "--rpm",
        type=float,
        default=0.0,
        help="Maximum requests per minute; 0 disables client-side throttling",
    )
    if memory:
        parser.add_argument(
            "--llm-memory",
            action="store_true",
            help="Use the model for memory extraction and relation classification",
        )


if __name__ == "__main__":
    main()
