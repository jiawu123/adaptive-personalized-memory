from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Callable, Dict, List, Optional, Sequence

from .agent import APMSystem
from .evaluation import run_structural_evaluation
from .models import PolicyConfig
from .store import SQLiteMemoryStore


PolicyFactory = Callable[[SQLiteMemoryStore, PolicyConfig], APMSystem]


@dataclass
class PolicyVersion:
    version: int
    config: PolicyConfig
    validation_metrics: Dict[str, float]

    def to_dict(self) -> Dict[str, object]:
        return {
            "version": self.version,
            "config": asdict(self.config),
            "validation_metrics": self.validation_metrics,
        }


class ValidationGatedPolicyController:
    def __init__(
        self,
        initial_config: PolicyConfig,
        initial_metrics: Dict[str, float],
        primary_metric: str = "response_rule_pass_rate",
        stale_tolerance: float = 0.0,
        min_improvement: float = 0.0,
    ):
        self.primary_metric = primary_metric
        self.stale_tolerance = stale_tolerance
        self.min_improvement = min_improvement
        self.incumbent = PolicyVersion(0, initial_config, initial_metrics)
        self.versions = [self.incumbent]
        self.history = []

    def consider(
        self, name: str, candidate: PolicyConfig, metrics: Dict[str, float]
    ) -> bool:
        primary = metrics[self.primary_metric]
        incumbent_primary = self.incumbent.validation_metrics[self.primary_metric]
        stale = metrics["stale_selection_rate"]
        incumbent_stale = self.incumbent.validation_metrics["stale_selection_rate"]
        promoted = (
            primary > incumbent_primary + self.min_improvement
            and stale <= incumbent_stale + self.stale_tolerance
        )
        if promoted:
            version = PolicyVersion(len(self.versions), candidate, metrics)
            self.versions.append(version)
            self.incumbent = version
        self.history.append({
            "name": name,
            "config": asdict(candidate),
            "metrics": metrics,
            "promoted": promoted,
            "incumbent_version": self.incumbent.version,
        })
        return promoted

    def rollback(self, version: int) -> PolicyVersion:
        selected = next((item for item in self.versions if item.version == version), None)
        if selected is None:
            raise KeyError(f"Unknown policy version: {version}")
        self.incumbent = selected
        self.history.append({"rollback_to": version})
        return selected


def run_validation_search(
    data_path: str,
    candidates: Sequence[Dict[str, object]],
    initial_config: Optional[PolicyConfig] = None,
    system_factory: Optional[PolicyFactory] = None,
    stale_tolerance: float = 0.0,
) -> Dict[str, object]:
    initial = initial_config or PolicyConfig()
    factory = system_factory or _default_factory
    baseline = run_structural_evaluation(
        data_path,
        policy=initial,
        system_factory=lambda store, p=initial: factory(store, p),
        methods=("apm",),
        splits=("validation",),
    )
    controller = ValidationGatedPolicyController(
        initial,
        baseline["metrics"]["apm"],
        stale_tolerance=stale_tolerance,
    )
    data_hash = baseline["data_sha256"]
    for index, values in enumerate(candidates):
        config = PolicyConfig.from_dict(values)
        name = str(values.get("name", f"candidate-{index}"))
        evaluation = run_structural_evaluation(
            data_path,
            policy=config,
            system_factory=lambda store, p=config: factory(store, p),
            methods=("apm",),
            splits=("validation",),
        )
        if evaluation["data_sha256"] != data_hash:
            raise RuntimeError("The validation dataset changed during policy search")
        controller.consider(name, config, evaluation["metrics"]["apm"])
    return {
        "split": "validation",
        "data_sha256": data_hash,
        "selected_version": controller.incumbent.version,
        "selected_config": asdict(controller.incumbent.config),
        "selected_validation_metrics": controller.incumbent.validation_metrics,
        "history": controller.history,
    }


def _default_factory(store: SQLiteMemoryStore, policy: PolicyConfig) -> APMSystem:
    return APMSystem(store=store, policy=policy)
