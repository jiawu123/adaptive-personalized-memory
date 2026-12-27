from __future__ import annotations

import json
from typing import List

from .llm import OpenAICompatibleClient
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


class LLMRelationClassifier:
    def __init__(self, client: OpenAICompatibleClient):
        self.client = client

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
        if not neighbors:
            return UpdateDecision(Relation.NEW, rationale="No active neighbors exist.")

        messages = [
            {
                "role": "system",
                "content": (
                    "Classify the relationship between a new memory candidate and one active "
                    "neighbor. Return JSON with relation, target_id, and rationale. Relations: "
                    "NEW for unrelated information; DUPLICATE for the same meaning and scope; "
                    "SUPPORTS for additional evidence without changing meaning; CONTRADICTS only "
                    "when the newer statement replaces the current fact in the same scope; "
                    "REFINES when scopes differ or the new statement is a narrower qualification "
                    "and both records should remain active. Select target_id exactly from the "
                    "provided neighbors. Use no target_id for NEW."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({
                    "candidate": {
                        "content": candidate.content,
                        "subject": candidate.raw_subject or candidate.subject,
                        "scope": candidate.raw_scope or candidate.scope,
                        "explicit_correction": candidate.explicit_correction,
                    },
                    "neighbors": [
                        {
                            "memory_id": memory.memory_id,
                            "content": memory.content,
                            "subject": memory.subject,
                            "scope": memory.scope,
                        }
                        for memory in neighbors
                    ],
                }, ensure_ascii=False),
            },
        ]
        payload = self.client.complete_json(messages, operation="relation_classifier")
        try:
            relation = Relation(str(payload.get("relation", "")).upper())
        except ValueError as error:
            raise ValueError("The relation classifier returned an unknown relation") from error
        target_id = payload.get("target_id") or None
        targets = {memory.memory_id: memory for memory in neighbors}
        if relation != Relation.NEW and target_id not in targets:
            raise ValueError("The relation classifier returned an invalid target_id")
        if relation == Relation.NEW:
            target_id = None
        target = targets.get(target_id)
        if (
            relation == Relation.CONTRADICTS
            and target is not None
            and target.scope != candidate.scope
        ):
            relation = Relation.REFINES
        if candidate.explicit_correction and relation != Relation.DUPLICATE:
            same_slot = [
                memory for memory in neighbors
                if memory.subject == candidate.subject and memory.scope == candidate.scope
            ]
            if same_slot:
                relation = Relation.CONTRADICTS
                target_id = same_slot[-1].memory_id
        return UpdateDecision(
            relation=relation,
            target_id=target_id,
            rationale=str(payload.get("rationale", "")),
        )
