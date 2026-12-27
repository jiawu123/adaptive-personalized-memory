from __future__ import annotations

import string
from collections import Counter
from typing import List, Sequence, Union


Answers = Union[str, Sequence[str]]


def normalize_answer(value: str) -> str:
    text = str(value).lower()
    text = "".join(character for character in text if character not in string.punctuation)
    return " ".join(
        token for token in text.split() if token not in ("a", "an", "the")
    )


def exact_match(prediction: str, answers: Answers) -> float:
    expected = _answer_list(answers)
    normalized = normalize_answer(prediction)
    return float(any(normalized == normalize_answer(answer) for answer in expected))


def substring_exact_match(prediction: str, answers: Answers) -> float:
    expected = _answer_list(answers)
    normalized = normalize_answer(prediction)
    return float(any(
        normalize_answer(answer) and normalize_answer(answer) in normalized
        for answer in expected
    ))


def token_f1(prediction: str, answers: Answers) -> float:
    return max((_token_f1_single(prediction, answer) for answer in _answer_list(answers)), default=0.0)


def _token_f1_single(prediction: str, answer: str) -> float:
    predicted_tokens = normalize_answer(prediction).split()
    expected_tokens = normalize_answer(answer).split()
    if not predicted_tokens or not expected_tokens:
        return float(predicted_tokens == expected_tokens)
    common = Counter(predicted_tokens) & Counter(expected_tokens)
    overlap = sum(common.values())
    if not overlap:
        return 0.0
    precision = overlap / len(predicted_tokens)
    recall = overlap / len(expected_tokens)
    return 2 * precision * recall / (precision + recall)


def _answer_list(answers: Answers) -> List[str]:
    return [str(value) for value in answers] if isinstance(answers, (list, tuple)) else [str(answers)]
