from __future__ import annotations

import re
import time
from typing import List, Optional

from .models import MemoryCandidate, MemoryType


class RuleBasedWriter:
    def extract(
        self,
        user_id: str,
        text: str,
        source_turn_id: str,
        timestamp: Optional[float] = None,
        scope_hint: Optional[str] = None,
    ) -> List[MemoryCandidate]:
        normalized = " ".join(text.strip().split())
        lower = normalized.lower()
        timestamp = timestamp if timestamp is not None else time.time()
        correction = bool(
            re.search(r"\b(now|instead|started|moved|correct|changed)\b", lower)
        )

        if "pescatarian" in lower or (
            "started eating fish" in lower and "vegetarian" not in lower
        ):
            return [self._candidate(
                user_id, "User is pescatarian.", "diet", "global",
                source_turn_id, timestamp, True, 0.9,
            )]
        if re.search(r"\bi(?:'m| am)(?: a)? vegetarian\b", lower):
            return [self._candidate(
                user_id, "User is vegetarian.", "diet", "global",
                source_turn_id, timestamp, correction, 0.9,
            )]
        if re.search(r"\bi(?:'m| am)(?: a)? vegan\b", lower):
            return [self._candidate(
                user_id, "User is vegan.", "diet", "global",
                source_turn_id, timestamp, correction, 0.9,
            )]

        course_match = re.search(
            r"\bfor\s+([a-z0-9 _-]+?),\s*(?:please\s+)?explain each step\b",
            lower,
        )
        if course_match:
            course = course_match.group(1).strip().replace(" ", "-")
            scope = scope_hint or f"course:{course}"
            return [self._candidate(
                user_id,
                f"For {course.upper()}, the user prefers step-by-step explanations.",
                "answer_style", scope, source_turn_id, timestamp, correction, 0.8,
            )]
        if re.search(r"\bi prefer (?:short|concise) answers\b", lower):
            return [self._candidate(
                user_id, "User prefers concise answers.", "answer_style",
                scope_hint or "global", source_turn_id, timestamp, correction, 0.7,
            )]

        moved_match = re.search(r"\bi (?:moved|have moved) to ([^.!?]+)", normalized, re.I)
        if moved_match:
            location = moved_match.group(1).strip()
            return [self._candidate(
                user_id, f"User lives in {location}.", "location", "global",
                source_turn_id, timestamp, True, 0.8,
            )]
        live_match = re.search(r"\bi live in ([^.!?]+)", normalized, re.I)
        if live_match:
            location = live_match.group(1).strip()
            return [self._candidate(
                user_id, f"User lives in {location}.", "location", "global",
                source_turn_id, timestamp, correction, 0.8,
            )]

        if re.search(r"\bi (?:like|enjoy) spicy food\b", lower):
            return [self._candidate(
                user_id, "User likes spicy food.", "food_taste", "global",
                source_turn_id, timestamp, correction, 0.6,
            )]
        return []

    @staticmethod
    def _candidate(
        user_id: str,
        content: str,
        subject: str,
        scope: str,
        source_turn_id: str,
        timestamp: float,
        correction: bool,
        importance: float,
    ) -> MemoryCandidate:
        return MemoryCandidate(
            user_id=user_id,
            content=content,
            memory_type=MemoryType.PREFERENCE if subject != "location" else MemoryType.PROFILE,
            subject=subject,
            scope=scope,
            source_turn_id=source_turn_id,
            timestamp=timestamp,
            importance=importance,
            explicit_correction=correction,
        )
