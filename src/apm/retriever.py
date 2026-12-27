from __future__ import annotations

import math
import re
import time
from typing import Dict, List, Optional, Sequence

from .embeddings import cosine_similarity
from .models import Memory, MemoryStatus, MemoryType, PolicyConfig, RankedMemory


TOKEN_RE = re.compile(r"[\w]+|[^\w\s]", re.UNICODE)


def estimate_tokens(text: str) -> int:
    return max(1, len(TOKEN_RE.findall(text)))


def infer_type_match(query: str, memory: Memory) -> float:
    lower = query.lower()
    preference_words = ("prefer", "recommend", "dinner", "restaurant", "food", "answer", "explain")
    commitment_words = ("follow up", "deadline", "task", "promise", "committed")
    if any(word in lower for word in preference_words):
        return 1.0 if memory.memory_type == MemoryType.PREFERENCE else 0.0
    if any(word in lower for word in commitment_words):
        return 1.0 if memory.memory_type == MemoryType.COMMITMENT else 0.0
    return 0.5


class BudgetedRetriever:
    def __init__(self, policy: Optional[PolicyConfig] = None):
        self.policy = policy or PolicyConfig()

    def retrieve(
        self,
        query: str,
        query_embedding: List[float],
        memories: Sequence[Memory],
        now: Optional[float] = None,
        scope: str = "global",
        mode: str = "apm",
    ) -> List[RankedMemory]:
        now = now if now is not None else time.time()
        eligible = self._eligible(memories, scope, mode)
        scored = [self._score(query, query_embedding, item, now, scope, mode) for item in eligible]
        scored.sort(key=lambda item: item.score, reverse=True)
        depth = self.policy.candidate_depth if mode == "apm" else max(self.policy.candidate_depth, len(scored))
        selected: List[RankedMemory] = []
        used_tokens = 0
        for item in scored[:depth]:
            if len(selected) >= self.policy.k:
                break
            if used_tokens + item.token_count > self.policy.token_budget:
                continue
            selected.append(item)
            used_tokens += item.token_count
        return selected

    def _eligible(
        self, memories: Sequence[Memory], scope: str, mode: str
    ) -> List[Memory]:
        eligible = []
        for item in memories:
            if mode == "apm" and item.status != MemoryStatus.ACTIVE:
                continue
            if mode == "apm" and item.scope not in ("global", scope):
                continue
            eligible.append(item)
        return eligible

    def _score(
        self,
        query: str,
        query_embedding: List[float],
        memory: Memory,
        now: float,
        scope: str,
        mode: str,
    ) -> RankedMemory:
        similarity = max(0.0, cosine_similarity(query_embedding, memory.embedding))
        age = max(0.0, now - memory.last_confirmed)
        recency = math.exp(-age / self.policy.recency_scale)
        scope_match = self._scope_match(memory.scope, scope)
        components: Dict[str, float] = {
            "similarity": similarity,
            "recency": recency,
            "importance": memory.importance,
            "utility": memory.utility,
            "type_match": infer_type_match(query, memory),
            "scope_match": scope_match,
        }
        if mode == "dense":
            score = similarity
        elif mode == "recency":
            score = recency
        else:
            score = (
                self.policy.w_similarity * similarity
                + self.policy.w_recency * recency
                + self.policy.w_importance * memory.importance
                + self.policy.w_utility * memory.utility
                + self.policy.w_type_match * components["type_match"]
                + self.policy.w_scope * scope_match
            )
        return RankedMemory(
            memory=memory,
            score=score,
            components=components,
            token_count=estimate_tokens(memory.content),
        )

    @staticmethod
    def _scope_match(memory_scope: str, query_scope: str) -> float:
        if memory_scope == query_scope:
            return 1.0
        if memory_scope == "global":
            return 0.5
        return 0.0
