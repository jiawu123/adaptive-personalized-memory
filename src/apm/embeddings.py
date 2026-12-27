from __future__ import annotations

import hashlib
import math
import re
from typing import Iterable, List


TOKEN_RE = re.compile(r"[\w]+", re.UNICODE)
EXPANSIONS = {
    "dinner": ("food", "diet", "restaurant"),
    "lunch": ("food", "diet", "restaurant"),
    "restaurant": ("food", "diet", "dinner"),
    "eat": ("food", "diet"),
    "vegetarian": ("food", "diet"),
    "vegan": ("food", "diet"),
    "pescatarian": ("food", "diet"),
    "spicy": ("food", "preference"),
    "answers": ("answer", "style"),
    "answer": ("answer", "style"),
    "explain": ("explanation", "style"),
    "explanation": ("explanation", "style"),
    "beverage": ("drink", "beverage"),
    "drink": ("drink", "beverage"),
    "coffee": ("drink", "beverage"),
    "tea": ("drink", "beverage"),
    "flight": ("flight", "seat"),
    "seat": ("flight", "seat"),
    "window": ("flight", "seat"),
    "aisle": ("flight", "seat"),
}


def cosine_similarity(left: List[float], right: List[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


class HashingEmbedder:
    def __init__(self, dimensions: int = 256):
        if dimensions < 16:
            raise ValueError("dimensions must be at least 16")
        self.dimensions = dimensions

    def embed(self, text: str) -> List[float]:
        vector = [0.0] * self.dimensions
        for token in self._tokens(text):
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dimensions
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[bucket] += sign
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector] if norm else vector

    def _tokens(self, text: str) -> Iterable[str]:
        for match in TOKEN_RE.finditer(text.lower()):
            token = match.group(0)
            yield token
            yield from EXPANSIONS.get(token, ())
