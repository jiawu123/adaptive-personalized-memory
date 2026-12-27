from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence, Union


@dataclass
class DialogueTurn:
    turn_id: str
    speaker: str
    text: str
    session_id: int
    session_datetime: str


@dataclass
class BenchmarkQuestion:
    question_id: str
    question: str
    answers: List[str]
    evidence: List[str]
    category: Optional[int] = None


@dataclass
class BenchmarkConversation:
    sample_id: str
    turns: List[DialogueTurn]
    questions: List[BenchmarkQuestion]


@dataclass
class FactStatement:
    serial: int
    text: str


@dataclass
class AgentBenchRecord:
    record_id: str
    context: str
    questions: List[BenchmarkQuestion]
    source: str


def load_locomo(
    path: Union[str, Path],
    categories: Optional[Sequence[int]] = None,
    limit_conversations: Optional[int] = None,
) -> List[BenchmarkConversation]:
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("LoCoMo data must be a JSON array")
    if limit_conversations is not None:
        records = records[:limit_conversations]
    category_filter = set(categories) if categories is not None else None
    conversations = []
    for record in records:
        conversation = record["conversation"]
        turns = []
        session_ids = sorted(
            int(match.group(1))
            for key in conversation
            for match in [re.fullmatch(r"session_(\d+)", key)]
            if match
        )
        for session_id in session_ids:
            session_datetime = str(conversation.get(f"session_{session_id}_date_time", ""))
            for item in conversation[f"session_{session_id}"]:
                text = str(item.get("text", "")).strip()
                if text:
                    turns.append(DialogueTurn(
                        turn_id=str(item["dia_id"]),
                        speaker=str(item.get("speaker", "")),
                        text=text,
                        session_id=session_id,
                        session_datetime=session_datetime,
                    ))
        questions = []
        for index, item in enumerate(record.get("qa", [])):
            category = int(item["category"])
            if category_filter is not None and category not in category_filter:
                continue
            answer = item["answer"]
            answers = [str(value) for value in answer] if isinstance(answer, list) else [str(answer)]
            evidence = []
            for value in item.get("evidence", []):
                evidence.extend(part.strip() for part in str(value).split(";") if part.strip())
            questions.append(BenchmarkQuestion(
                question_id=f"{record['sample_id']}-q{index}",
                question=str(item["question"]),
                answers=answers,
                evidence=evidence,
                category=category,
            ))
        conversations.append(BenchmarkConversation(
            sample_id=str(record["sample_id"]),
            turns=turns,
            questions=questions,
        ))
    return conversations


def load_memoryagentbench_json(path: Union[str, Path]) -> List[AgentBenchRecord]:
    text = Path(path).read_text(encoding="utf-8").strip()
    if not text:
        return []
    if text.startswith("["):
        rows = json.loads(text)
    else:
        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
    records = []
    for index, row in enumerate(rows):
        metadata = row.get("metadata", {})
        source = str(metadata.get("source", "unknown"))
        record_id = str(metadata.get("id", metadata.get("record_id", f"record-{index}")))
        qa_ids = metadata.get("qa_pair_ids", [])
        questions = []
        for question_index, (question, answers) in enumerate(zip(row["questions"], row["answers"])):
            answer_values = answers if isinstance(answers, list) else [answers]
            question_id = str(qa_ids[question_index]) if question_index < len(qa_ids) else f"{record_id}-q{question_index}"
            questions.append(BenchmarkQuestion(
                question_id=question_id,
                question=str(question),
                answers=[str(value) for value in answer_values],
                evidence=[],
            ))
        records.append(AgentBenchRecord(
            record_id=record_id,
            context=str(row["context"]),
            questions=questions,
            source=source,
        ))
    return records


def parse_factconsolidation_context(context: str) -> List[FactStatement]:
    lines = iter(context.splitlines())
    if next(lines, None) != "Here is a list of facts:":
        raise ValueError("Expected the heading 'Here is a list of facts:'")
    statements = []
    seen = set()
    for line in lines:
        if not line.strip():
            continue
        number, separator, sentence = line.partition(". ")
        if not separator:
            raise ValueError(f"Invalid numbered fact: {line!r}")
        serial = int(number)
        if serial in seen:
            raise ValueError(f"Duplicate fact number: {serial}")
        seen.add(serial)
        statements.append(FactStatement(serial=serial, text=sentence.strip()))
    return statements
