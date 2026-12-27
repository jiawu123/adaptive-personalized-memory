from __future__ import annotations

from typing import List

from .models import Memory, MemoryCandidate, Relation, UpdateDecision


class RuleBasedUpdateManager:
    def classify(
        self, candidate: MemoryCandidate, neighbors: List[Memory]
    ) -> UpdateDecision:
        for neighbor in reversed(neighbors):
            if (
                neighbor.content.casefold() == candidate.content.casefold()
                and neighbor.scope == candidate.scope
            ):
                return UpdateDecision(
                    Relation.DUPLICATE,
                    neighbor.memory_id,
                    "The same fact already exists in the same scope.",
                )

        same_subject = [item for item in neighbors if item.subject == candidate.subject]
        same_slot = [item for item in same_subject if item.scope == candidate.scope]
        if same_slot and candidate.explicit_correction:
            target = same_slot[-1]
            return UpdateDecision(
                Relation.CONTRADICTS,
                target.memory_id,
                "An explicit correction replaces the active record in the same scope.",
            )

        other_scope = [item for item in same_subject if item.scope != candidate.scope]
        if other_scope:
            return UpdateDecision(
                Relation.REFINES,
                other_scope[-1].memory_id,
                "The records apply to different scopes and remain active.",
            )
        return UpdateDecision(Relation.NEW, rationale="No conflicting active record was found.")
