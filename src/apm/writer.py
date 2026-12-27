from __future__ import annotations

import json
import re
import time
from typing import List, Optional

from .llm import OpenAICompatibleClient
from .models import MemoryCandidate, MemoryType, normalize_scope, normalize_subject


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
            re.search(r"\b(now|instead|started|moved|correct|changed|switched)\b", lower)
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
        if re.search(r"\bi prefer (?:detailed|long) answers\b", lower):
            return [self._candidate(
                user_id, "User prefers detailed answers.", "answer_style",
                scope_hint or "global", source_turn_id, timestamp, correction, 0.7,
            )]

        switched_drink = re.search(r"\bi switched to (coffee|tea)\b", lower)
        preferred_drink = re.search(r"\bi (?:now )?prefer (coffee|tea)\b", lower)
        drink_match = switched_drink or preferred_drink
        if drink_match:
            drink = drink_match.group(1)
            return [self._candidate(
                user_id, f"User prefers {drink}.", "beverage", "global",
                source_turn_id, timestamp, correction, 0.6,
            )]
        preferred_seat = re.search(r"\bi (?:now )?prefer (window|aisle) seats?\b", lower)
        if preferred_seat:
            seat = preferred_seat.group(1)
            return [self._candidate(
                user_id, f"User prefers {seat} seats.", "seat", "global",
                source_turn_id, timestamp, correction, 0.6,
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
            subject=normalize_subject(subject),
            scope=normalize_scope(scope),
            source_turn_id=source_turn_id,
            timestamp=timestamp,
            importance=importance,
            explicit_correction=correction,
        )


class LLMWriter:
    def __init__(self, client: OpenAICompatibleClient):
        self.client = client

    def extract(
        self,
        user_id: str,
        text: str,
        source_turn_id: str,
        timestamp: Optional[float] = None,
        scope_hint: Optional[str] = None,
    ) -> List[MemoryCandidate]:
        if not text.strip():
            return []
        timestamp = timestamp if timestamp is not None else time.time()
        messages = [
            {
                "role": "system",
                "content": (
                    "Extract only explicit, durable user preferences, profile facts, commitments, "
                    "and useful experiences from the supplied user turn. Return JSON with a "
                    "candidates array. Each candidate must contain content, memory_type "
                    "(preference, profile, commitment, episode), subject, scope, importance, "
                    "confidence, and explicit_correction. Content must be atomic and self-contained. "
                    "Use stable lowercase subject labels such as diet, location, answer_style, "
                    "beverage, or seat. Use scope global unless the user gives a narrower context. "
                    "Set explicit_correction only when the user changes or corrects earlier "
                    "information. Do not infer sensitive attributes, answer the user's question, "
                    "or store routine chit-chat. Return an empty candidates array when nothing "
                    "should persist. importance and confidence must be JSON numbers from 0 to 1, "
                    "not qualitative strings. Example: {\"content\": \"User prefers tea.\", "
                    "\"memory_type\": \"preference\", \"subject\": \"beverage\", "
                    "\"scope\": \"global\", \"importance\": 0.5, \"confidence\": 0.95, "
                    "\"explicit_correction\": false}."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({
                    "text": text,
                    "scope_hint": scope_hint,
                }, ensure_ascii=False),
            },
        ]
        payload = self.client.complete_json(messages, operation="memory_writer")
        candidates = payload.get("candidates", [])
        if not isinstance(candidates, list):
            raise ValueError("memory_writer candidates must be an array")
        results = []
        for item in candidates:
            if not isinstance(item, dict):
                raise ValueError("Each memory candidate must be an object")
            content = str(item.get("content", "")).strip()
            raw_subject = str(item.get("subject", "")).strip().lower().replace(" ", "_")
            raw_scope = str(scope_hint or item.get("scope") or "global").strip().lower()
            subject = normalize_subject(raw_subject)
            if not content or not subject:
                raise ValueError("Memory candidates require content and subject")
            correction = self._boolean(item.get("explicit_correction", False))
            correction = correction or bool(re.search(
                r"\b(now|currently|instead|started|moved|switched|changed|actually|anymore)\b",
                text.lower(),
            ))
            scope = normalize_scope(raw_scope)
            results.append(MemoryCandidate(
                user_id=user_id,
                content=content,
                memory_type=self._memory_type(item.get("memory_type", "preference")),
                subject=subject,
                scope=scope or "global",
                source_turn_id=source_turn_id,
                timestamp=timestamp,
                importance=self._unit_interval(item.get("importance", 0.5)),
                confidence=self._unit_interval(item.get("confidence", 1.0)),
                explicit_correction=correction,
                raw_subject=raw_subject,
                raw_scope=raw_scope,
            ))
        return results

    @staticmethod
    def _unit_interval(value: object) -> float:
        qualitative = {
            "low": 0.25,
            "medium": 0.5,
            "moderate": 0.5,
            "high": 0.8,
            "critical": 0.95,
        }
        if isinstance(value, str) and value.strip().lower() in qualitative:
            number = qualitative[value.strip().lower()]
        else:
            try:
                number = float(value)
            except (TypeError, ValueError) as error:
                raise ValueError(
                    "importance and confidence must be numbers from 0 to 1 "
                    "or low/medium/high/critical"
                ) from error
        if not 0.0 <= number <= 1.0:
            raise ValueError("importance and confidence must be between 0 and 1")
        return number

    @staticmethod
    def _boolean(value: object) -> bool:
        if isinstance(value, bool):
            return value
        if value in (0, 1):
            return bool(value)
        if isinstance(value, str) and value.strip().lower() in ("true", "false"):
            return value.strip().lower() == "true"
        raise ValueError("explicit_correction must be boolean")

    @staticmethod
    def _memory_type(value: object) -> MemoryType:
        normalized = str(value).strip().lower()
        aliases = {
            "fact": "profile",
            "user_preference": "preference",
            "event": "episode",
            "task": "commitment",
        }
        return MemoryType(aliases.get(normalized, normalized))
