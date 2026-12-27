from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Union

from .agent import APMSystem
from .models import MemoryStatus, PolicyConfig
from .store import SQLiteMemoryStore


METHODS = ("apm", "dense", "recency")


def run_structural_evaluation(
    data_path: Union[str, Path], policy: Optional[PolicyConfig] = None
) -> Dict[str, object]:
    scenarios = json.loads(Path(data_path).read_text(encoding="utf-8"))["scenarios"]
    totals = {
        method: {"scenarios": 0, "gold_hits": 0, "stale_selections": 0, "tokens": 0}
        for method in METHODS
    }
    state_checks = 0
    details = []
    for index, scenario in enumerate(scenarios):
        store = SQLiteMemoryStore()
        system = APMSystem(store=store, policy=policy or PolicyConfig())
        user_id = f"scenario-{index}"
        base_time = float(scenario.get("base_time", 1700000000))
        for turn_index, turn in enumerate(scenario["turns"]):
            system.observe(
                user_id=user_id,
                text=turn["text"],
                source_turn_id=turn.get("turn_id", f"t{turn_index}"),
                timestamp=base_time + turn_index * 60,
                scope_hint=turn.get("scope"),
            )
        memories = store.list(user_id)
        state_correct = _state_correct(scenario, memories)
        state_checks += int(state_correct)
        scenario_result = {"scenario_id": scenario["scenario_id"], "state_correct": state_correct}
        for method in METHODS:
            result = system.answer(
                user_id=user_id,
                query=scenario["query"],
                now=base_time + len(scenario["turns"]) * 60,
                scope=scenario.get("scope", "global"),
                mode=method,
            )
            selected = [item.memory for item in result.selected]
            gold_hit = _contains_any(selected, scenario.get("gold_content", []))
            stale = any(item.status == MemoryStatus.SUPERSEDED for item in selected)
            tokens = sum(item.token_count for item in result.selected)
            totals[method]["scenarios"] += 1
            totals[method]["gold_hits"] += int(gold_hit)
            totals[method]["stale_selections"] += int(stale)
            totals[method]["tokens"] += tokens
            scenario_result[method] = {
                "selected": [item.content for item in selected],
                "gold_hit": gold_hit,
                "stale_selected": stale,
                "tokens": tokens,
            }
        details.append(scenario_result)
        store.close()
    metrics = {
        method: {
            "scenarios": values["scenarios"],
            "gold_recall": _divide(values["gold_hits"], values["scenarios"]),
            "stale_selection_rate": _divide(values["stale_selections"], values["scenarios"]),
            "average_selected_tokens": _divide(values["tokens"], values["scenarios"]),
        }
        for method, values in totals.items()
    }
    return {
        "evaluation_type": "structural_state_and_retrieval",
        "state_accuracy": _divide(state_checks, len(scenarios)),
        "metrics": metrics,
        "details": details,
    }


def _state_correct(scenario: Dict[str, object], memories: List[Memory]) -> bool:
    active = [item for item in memories if item.status == MemoryStatus.ACTIVE]
    superseded = [item for item in memories if item.status == MemoryStatus.SUPERSEDED]
    return (
        _contains_all(active, scenario.get("expected_active", []))
        and _contains_all(superseded, scenario.get("expected_superseded", []))
        and len(active) == scenario.get("active_count", len(active))
    )


def _contains_all(memories: List[Memory], expected: List[str]) -> bool:
    return all(any(value.lower() in item.content.lower() for item in memories) for value in expected)


def _contains_any(memories: List[Memory], expected: List[str]) -> bool:
    if not expected:
        return False
    return any(value.lower() in item.content.lower() for value in expected for item in memories)


def _divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0
