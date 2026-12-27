from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Union

from .agent import APMSystem
from .models import Memory, MemoryStatus, PolicyConfig
from .store import SQLiteMemoryStore


METHODS = ("none", "recency", "dense", "apm")


def run_structural_evaluation(
    data_path: Union[str, Path],
    policy: Optional[PolicyConfig] = None,
    system_factory: Optional[Callable[[SQLiteMemoryStore], APMSystem]] = None,
    methods: Sequence[str] = METHODS,
    splits: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    path = Path(data_path)
    raw = path.read_bytes()
    scenarios = json.loads(raw.decode("utf-8"))["scenarios"]
    if splits is not None:
        selected_splits = set(splits)
        scenarios = [item for item in scenarios if item.get("split", "development") in selected_splits]
    unknown_methods = set(methods) - set(METHODS)
    if unknown_methods:
        raise ValueError(f"Unknown evaluation methods: {sorted(unknown_methods)}")
    if not scenarios:
        raise ValueError("No scenarios matched the requested splits")
    totals = {
        method: {
            "scenarios": 0,
            "gold_cases": 0,
            "gold_hits": 0,
            "stale_selections": 0,
            "tokens": 0,
            "response_cases": 0,
            "response_passes": 0,
        }
        for method in methods
    }
    state_checks = 0
    details = []
    for index, scenario in enumerate(scenarios):
        store = SQLiteMemoryStore()
        system = (
            system_factory(store)
            if system_factory is not None
            else APMSystem(store=store, policy=policy or PolicyConfig())
        )
        user_id = f"scenario-{index}"
        base_time = float(scenario.get("base_time", 1700000000))
        updates = []
        for turn_index, turn in enumerate(scenario["turns"]):
            updates.extend(system.observe(
                user_id=user_id,
                text=turn["text"],
                source_turn_id=turn.get("turn_id", f"t{turn_index}"),
                timestamp=base_time + turn_index * 60,
                scope_hint=turn.get("scope"),
            ))
        memories = store.list(user_id)
        state_correct = _state_correct(scenario, memories)
        state_checks += int(state_correct)
        scenario_result = {
            "scenario_id": scenario["scenario_id"],
            "split": scenario.get("split", "development"),
            "state_correct": state_correct,
            "updates": [item.to_dict() for item in updates],
            "memory_store": [item.to_dict() for item in memories],
        }
        for method in methods:
            result = system.answer(
                user_id=user_id,
                query=scenario["query"],
                now=base_time + len(scenario["turns"]) * 60,
                scope=scenario.get("scope", "global"),
                mode=method,
            )
            selected = [item.memory for item in result.selected]
            gold_content = scenario.get("gold_content", [])
            gold_hit = _contains_any(selected, gold_content) if gold_content else None
            stale = any(item.status == MemoryStatus.SUPERSEDED for item in selected)
            tokens = sum(item.token_count for item in result.selected)
            response_rules = scenario.get("response_rules")
            response_pass = (
                _response_follows_rules(result.text, response_rules)
                if response_rules else None
            )
            values = totals[method]
            values["scenarios"] += 1
            values["gold_cases"] += int(bool(gold_content))
            values["gold_hits"] += int(bool(gold_hit))
            values["stale_selections"] += int(stale)
            values["tokens"] += tokens
            values["response_cases"] += int(bool(response_rules))
            values["response_passes"] += int(bool(response_pass))
            scenario_result[method] = {
                "response": result.text,
                "selected": [
                    {
                        "memory_id": item.memory_id,
                        "content": item.content,
                        "subject": item.subject,
                        "scope": item.scope,
                        "source_turn_id": item.source_turn_id,
                        "status": item.status.value,
                    }
                    for item in selected
                ],
                "gold_hit": gold_hit,
                "stale_selected": stale,
                "tokens": tokens,
                "response_rule_pass": response_pass,
            }
        details.append(scenario_result)
        store.close()
    metrics = {
        method: {
            "scenarios": values["scenarios"],
            "gold_recall": _divide(values["gold_hits"], values["gold_cases"]),
            "stale_selection_rate": _divide(values["stale_selections"], values["scenarios"]),
            "response_rule_pass_rate": _divide(
                values["response_passes"], values["response_cases"]
            ),
            "average_selected_tokens": _divide(values["tokens"], values["scenarios"]),
        }
        for method, values in totals.items()
    }
    return {
        "evaluation_type": "preference_shift_structural_and_rule_scored",
        "data_path": str(path),
        "data_sha256": hashlib.sha256(raw).hexdigest(),
        "methods": list(methods),
        "splits": list(splits) if splits is not None else None,
        "state_accuracy": _divide(state_checks, len(scenarios)),
        "metrics": metrics,
        "details": details,
    }


def _state_correct(scenario: Dict[str, object], memories: List[Memory]) -> bool:
    active = [item for item in memories if item.status == MemoryStatus.ACTIVE]
    expected_records = scenario.get("expected_records")
    if expected_records:
        records_match = all(
            any(
                memory.status.value == expected["status"]
                and memory.subject == expected["subject"]
                and memory.scope == expected["scope"]
                and memory.source_turn_id == expected["source_turn_id"]
                for memory in memories
            )
            for expected in expected_records
        )
        return records_match and len(active) == scenario.get("active_count", len(active))
    superseded = [item for item in memories if item.status == MemoryStatus.SUPERSEDED]
    return (
        _contains_all(active, scenario.get("expected_active", []))
        and _contains_all(superseded, scenario.get("expected_superseded", []))
        and len(active) == scenario.get("active_count", len(active))
    )


def _contains_all(memories: List[Memory], expected: List[str]) -> bool:
    return all(any(value.lower() in item.content.lower() for item in memories) for value in expected)


def _contains_any(memories: List[Memory], expected: List[str]) -> bool:
    return any(value.lower() in item.content.lower() for value in expected for item in memories)


def _response_follows_rules(response: str, rules: Dict[str, List[str]]) -> bool:
    lower = response.lower()
    any_terms = rules.get("any", [])
    all_terms = rules.get("all", [])
    forbidden_terms = rules.get("none", [])
    return (
        (not any_terms or any(term.lower() in lower for term in any_terms))
        and all(term.lower() in lower for term in all_terms)
        and not any(term.lower() in lower for term in forbidden_terms)
    )


def _divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0
