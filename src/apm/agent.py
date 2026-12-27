from __future__ import annotations

import time
from typing import List, Optional

from .embeddings import HashingEmbedder, cosine_similarity
from .models import (
    AnswerResult,
    Memory,
    PolicyConfig,
    Relation,
    UpdateResult,
    normalize_scope,
)
from .retriever import BudgetedRetriever
from .store import SQLiteMemoryStore
from .updater import RuleBasedUpdateManager
from .writer import RuleBasedWriter


class HeuristicResponder:
    def respond(self, query: str, selected: List[Memory]) -> str:
        if not selected:
            return "I do not have enough reliable information to personalize this response."
        lower_query = query.lower()
        contents = [memory.content for memory in selected]
        joined = " ".join(contents).lower()
        if any(word in lower_query for word in ("dinner", "restaurant", "eat")):
            if "pescatarian" in joined:
                return "How about a grilled-salmon restaurant?"
            if "vegan" in joined:
                return "How about a vegan restaurant?"
            if "vegetarian" in joined:
                return "How about a vegetarian restaurant?"
        if any(word in lower_query for word in ("drink", "beverage")):
            if "tea" in joined:
                return "You could have tea."
            if "coffee" in joined:
                return "You could have coffee."
        if any(word in lower_query for word in ("flight", "seat")):
            if "window" in joined:
                return "I will look for a window seat."
            if "aisle" in joined:
                return "I will look for an aisle seat."
        if "explain" in lower_query or "answer" in lower_query:
            for memory in selected:
                content = memory.content.lower()
                if "step-by-step" in content:
                    return "For this course, I will explain each step."
                if "detailed" in content:
                    return "I will provide a detailed answer."
                if "concise" in content:
                    return "I will keep the answer concise."
        return "Relevant memory: " + " ".join(contents)


class APMSystem:
    def __init__(
        self,
        store: SQLiteMemoryStore,
        embedder: Optional[HashingEmbedder] = None,
        writer: Optional[RuleBasedWriter] = None,
        updater: Optional[RuleBasedUpdateManager] = None,
        responder: Optional[object] = None,
        policy: Optional[PolicyConfig] = None,
        supersession_enabled: bool = True,
    ):
        self.store = store
        self.embedder = embedder or HashingEmbedder()
        self.writer = writer or RuleBasedWriter()
        self.updater = updater or RuleBasedUpdateManager()
        self.responder = responder or HeuristicResponder()
        self.policy = policy or PolicyConfig()
        self.supersession_enabled = supersession_enabled

    def observe(
        self,
        user_id: str,
        text: str,
        source_turn_id: str,
        timestamp: Optional[float] = None,
        scope_hint: Optional[str] = None,
    ) -> List[UpdateResult]:
        candidates = self.writer.extract(
            user_id=user_id,
            text=text,
            source_turn_id=source_turn_id,
            timestamp=timestamp,
            scope_hint=scope_hint,
        )
        results = []
        for candidate in candidates:
            embedding = self.embedder.embed(candidate.content)
            memory = Memory.from_candidate(candidate, embedding)
            active = self.store.active(user_id)
            neighbors = sorted(
                active,
                key=lambda item: (
                    item.subject == candidate.subject,
                    cosine_similarity(embedding, item.embedding),
                    item.last_confirmed,
                ),
                reverse=True,
            )[:5]
            decision = self.updater.classify(candidate, neighbors)
            if decision.relation in (Relation.DUPLICATE, Relation.SUPPORTS):
                if decision.target_id is None:
                    raise ValueError("A confirmation decision requires a target memory")
                updated = self.store.confirm(
                    decision.target_id, candidate.timestamp, candidate.confidence
                )
                results.append(UpdateResult(decision.relation, updated, decision.target_id))
            elif decision.relation == Relation.CONTRADICTS:
                if decision.target_id is None:
                    raise ValueError("A contradiction decision requires a target memory")
                if self.supersession_enabled:
                    new_memory = self.store.supersede(decision.target_id, memory)
                else:
                    new_memory = self.store.add(memory)
                results.append(UpdateResult(decision.relation, new_memory, decision.target_id))
            else:
                inserted = self.store.add(memory)
                results.append(UpdateResult(decision.relation, inserted, decision.target_id))
        return results

    def answer(
        self,
        user_id: str,
        query: str,
        now: Optional[float] = None,
        scope: str = "global",
        mode: str = "apm",
    ) -> AnswerResult:
        if mode not in ("apm", "dense", "recency", "none"):
            raise ValueError(f"Unknown mode: {mode}")
        scope = normalize_scope(scope)
        selected = []
        if mode != "none":
            memories = (
                self.store.list(user_id)
                if mode in ("dense", "recency")
                else self.store.active(user_id)
            )
            retriever = BudgetedRetriever(self.policy)
            selected = retriever.retrieve(
                query=query,
                query_embedding=self.embedder.embed(query),
                memories=memories,
                now=now,
                scope=scope,
                mode=mode,
            )
        text = self.responder.respond(query, [item.memory for item in selected])
        return AnswerResult(text=text, query=query, selected=selected, mode=mode)
