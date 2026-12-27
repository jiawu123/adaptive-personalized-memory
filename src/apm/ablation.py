from __future__ import annotations

from dataclasses import replace
from typing import Callable, Dict, Optional, Sequence

from .agent import APMSystem
from .evaluation import run_structural_evaluation
from .models import PolicyConfig
from .store import SQLiteMemoryStore


AblationFactory = Callable[[SQLiteMemoryStore, PolicyConfig, bool], APMSystem]


def run_ablations(
    data_path: str,
    policy: Optional[PolicyConfig] = None,
    system_factory: Optional[AblationFactory] = None,
    splits: Optional[Sequence[str]] = None,
) -> Dict[str, object]:
    base = policy or PolicyConfig()
    variants = {
        "full": (base, True),
        "no_supersession": (base, False),
        "no_recency_importance": (replace(base, w_recency=0.0, w_importance=0.0), True),
        "no_utility": (replace(base, w_utility=0.0), True),
    }
    results = {}
    for name, (variant_policy, supersession_enabled) in variants.items():
        factory = system_factory or _default_factory
        results[name] = run_structural_evaluation(
            data_path,
            policy=variant_policy,
            system_factory=lambda store, p=variant_policy, s=supersession_enabled: factory(
                store, p, s
            ),
            methods=("apm",),
            splits=splits,
        )
    full_metrics = results["full"]["metrics"]["apm"]
    deltas = {
        name: {
            metric: result["metrics"]["apm"][metric] - full_metrics[metric]
            for metric in (
                "gold_recall",
                "stale_selection_rate",
                "response_rule_pass_rate",
                "average_selected_tokens",
            )
        }
        for name, result in results.items() if name != "full"
    }
    return {"ablation_variants": results, "delta_from_full": deltas}


def _default_factory(
    store: SQLiteMemoryStore, policy: PolicyConfig, supersession_enabled: bool
) -> APMSystem:
    return APMSystem(
        store=store,
        policy=policy,
        supersession_enabled=supersession_enabled,
    )
