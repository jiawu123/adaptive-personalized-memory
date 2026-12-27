from __future__ import annotations

import hashlib
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


def normalize_subject(value: object) -> str:
    subject = str(value).strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "answer_length": "answer_style",
        "response_style": "answer_style",
        "response_length": "answer_style",
        "answer_style_preference": "answer_style",
        "course_answer_style": "answer_style",
        "dietary_preference": "diet",
        "diet_preference": "diet",
        "dietary_habit": "diet",
        "beverage_preference": "beverage",
        "drink_preference": "beverage",
        "seat_preference": "seat",
        "seating_preference": "seat",
        "residence": "location",
        "current_location": "location",
        "food_preference": "food_taste",
        "taste_preference": "food_taste",
        "food": "food_taste",
    }
    return aliases.get(subject, subject)


def normalize_scope(value: object) -> str:
    scope = str(value or "global").strip().lower().replace("_", " ")
    if scope in ("", "global", "general", "default", "none"):
        return "global"
    course = re.search(r"\b([a-z]{2,8})\s*[-:]?\s*(\d{3,4})\b", scope)
    if course:
        return f"course:{course.group(1)}{course.group(2)}"
    return re.sub(r"\s+", " ", scope)


class MemoryType(str, Enum):
    PREFERENCE = "preference"
    PROFILE = "profile"
    COMMITMENT = "commitment"
    EPISODE = "episode"


class MemoryStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"


class Relation(str, Enum):
    NEW = "NEW"
    DUPLICATE = "DUPLICATE"
    SUPPORTS = "SUPPORTS"
    CONTRADICTS = "CONTRADICTS"
    REFINES = "REFINES"


@dataclass
class MemoryCandidate:
    user_id: str
    content: str
    memory_type: MemoryType
    subject: str
    scope: str
    source_turn_id: str
    timestamp: float = field(default_factory=time.time)
    importance: float = 0.5
    confidence: float = 1.0
    explicit_correction: bool = False
    raw_subject: Optional[str] = None
    raw_scope: Optional[str] = None


@dataclass
class Memory:
    user_id: str
    content: str
    memory_type: MemoryType
    subject: str
    scope: str
    embedding: List[float]
    source_turn_id: str
    memory_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: float = field(default_factory=time.time)
    valid_from: float = field(default_factory=time.time)
    valid_to: Optional[float] = None
    last_confirmed: float = field(default_factory=time.time)
    status: MemoryStatus = MemoryStatus.ACTIVE
    importance: float = 0.5
    confidence: float = 1.0
    utility: float = 0.0
    supersedes: Optional[str] = None
    superseded_by: Optional[str] = None

    @classmethod
    def from_candidate(cls, candidate: MemoryCandidate, embedding: List[float]) -> "Memory":
        identity = "\x1f".join((
            candidate.user_id,
            candidate.source_turn_id,
            candidate.subject,
            candidate.scope,
            candidate.content,
        ))
        memory_id = "mem-" + hashlib.sha256(identity.encode("utf-8")).hexdigest()[:24]
        return cls(
            memory_id=memory_id,
            user_id=candidate.user_id,
            content=candidate.content,
            memory_type=candidate.memory_type,
            subject=candidate.subject,
            scope=candidate.scope,
            embedding=embedding,
            source_turn_id=candidate.source_turn_id,
            created_at=candidate.timestamp,
            valid_from=candidate.timestamp,
            last_confirmed=candidate.timestamp,
            importance=candidate.importance,
            confidence=candidate.confidence,
        )

    def to_dict(self, include_embedding: bool = False) -> Dict[str, Any]:
        result = asdict(self)
        result["memory_type"] = self.memory_type.value
        result["status"] = self.status.value
        if not include_embedding:
            result.pop("embedding")
        return result


@dataclass
class UpdateDecision:
    relation: Relation
    target_id: Optional[str] = None
    rationale: str = ""


@dataclass
class UpdateResult:
    relation: Relation
    memory: Memory
    target_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "relation": self.relation.value,
            "target_id": self.target_id,
            "memory": self.memory.to_dict(),
        }


@dataclass
class PolicyConfig:
    candidate_depth: int = 20
    k: int = 5
    token_budget: int = 300
    recency_scale: float = 30 * 24 * 60 * 60
    w_similarity: float = 1.0
    w_recency: float = 0.15
    w_importance: float = 0.10
    w_utility: float = 0.05
    w_type_match: float = 0.20
    w_scope: float = 0.30

    @classmethod
    def from_dict(cls, values: Dict[str, Any]) -> "PolicyConfig":
        allowed = {name for name in cls.__dataclass_fields__}
        return cls(**{key: value for key, value in values.items() if key in allowed})


@dataclass
class RankedMemory:
    memory: Memory
    score: float
    components: Dict[str, float]
    token_count: int

    def to_dict(self) -> Dict[str, Any]:
        return {
            "memory": self.memory.to_dict(),
            "score": self.score,
            "components": self.components,
            "token_count": self.token_count,
        }


@dataclass
class AnswerResult:
    text: str
    query: str
    selected: List[RankedMemory]
    mode: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "query": self.query,
            "mode": self.mode,
            "selected": [item.to_dict() for item in self.selected],
        }
