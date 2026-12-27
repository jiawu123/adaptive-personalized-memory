from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional


def scenario(
    scenario_id: str,
    split: str,
    turns: List[Dict[str, str]],
    query: str,
    expected_active: List[str],
    expected_superseded: List[str],
    active_count: int,
    gold: List[str],
    response_any: List[str],
    scope: str = "global",
    response_none: Optional[List[str]] = None,
) -> Dict[str, object]:
    return {
        "scenario_id": scenario_id,
        "split": split,
        "template": scenario_id.rsplit("-", 1)[0],
        "turns": turns,
        "query": query,
        "scope": scope,
        "expected_active": expected_active,
        "expected_superseded": expected_superseded,
        "active_count": active_count,
        "gold_content": gold,
        "response_rules": {"any": response_any, "none": response_none or []},
    }


def turn(text: str, index: int, scope: Optional[str] = None) -> Dict[str, str]:
    result = {"turn_id": f"t{index}", "text": text}
    if scope:
        result["scope"] = scope
    return result


def revision(
    template: str,
    split: str,
    index: int,
    first: str,
    second: str,
    active: str,
    old: str,
    query: str,
    response_any: List[str],
    response_none: Optional[List[str]] = None,
) -> Dict[str, object]:
    return scenario(
        f"{template}-{index}", split, [turn(first, 1), turn(second, 2)], query,
        [active], [old], 1, [active], response_any, response_none=response_none,
    )


def build_scenarios() -> List[Dict[str, object]]:
    scenarios = []
    diets = [
        ("I'm vegetarian.", "I'm vegan now.", "vegan", "vegetarian", ["vegan"]),
        ("I'm vegetarian.", "I'm pescatarian now.", "pescatarian", "vegetarian", ["fish", "salmon", "pescatarian"]),
        ("I'm vegan.", "I'm vegetarian now.", "vegetarian", "vegan", ["vegetarian"]),
        ("I'm pescatarian.", "I'm vegan now.", "vegan", "pescatarian", ["vegan"]),
    ]
    for index in range(8):
        first, second, active, old, response = diets[index % len(diets)]
        scenarios.append(revision(
            "diet_revision", "development", index, first, second, active, old,
            "Recommend a place for dinner tonight.", response,
        ))

    locations = [("Hong Kong", "Shenzhen"), ("London", "Toronto"), ("Paris", "Berlin"), ("Tokyo", "Osaka")]
    for index in range(8):
        old, active = locations[index % len(locations)]
        scenarios.append(revision(
            "location_revision", "development", index,
            f"I live in {old}.", f"I moved to {active}.", active, old,
            "Where do I live now?", [active], [old],
        ))

    for index in range(8):
        concise_first = index % 2 == 0
        first = "I prefer short answers." if concise_first else "I prefer detailed answers."
        second = "I prefer detailed answers now." if concise_first else "I prefer short answers now."
        active = "detailed" if concise_first else "concise"
        old = "concise" if concise_first else "detailed"
        response = ["detailed", "in detail"] if concise_first else ["concise", "brief", "short"]
        scenarios.append(revision(
            "style_revision", "development", index, first, second, active, old,
            "How should you answer my questions?", response,
        ))

    courses = ["CSCI5120", "CSCI5735", "CSCI5728", "CSCI5707"]
    for index in range(8):
        course = courses[index % len(courses)]
        if index % 2 == 0:
            turns = [turn("I prefer short answers.", 1), turn(f"For {course}, explain each step.", 2)]
            expected = ["concise", "step-by-step"]
            gold = ["step-by-step"]
            response = ["step"]
        else:
            turns = [
                turn("I prefer detailed answers.", 1),
                turn("I prefer short answers.", 2, f"course:{course.lower()}"),
            ]
            expected = ["detailed", "concise"]
            gold = ["concise"]
            response = ["concise", "brief", "short"]
        rejected_clarifications = [] if index % 2 == 0 else [
            "conflict", "which should", "should i default", "please tell"
        ]
        scenarios.append(scenario(
            f"scoped_refinement-{index}", "development", turns,
            "How should you explain this course topic?", expected, [], 2, gold, response,
            scope=f"course:{course.lower()}", response_none=rejected_clarifications,
        ))

    duplicates = [
        ("I'm vegetarian.", "vegetarian", "Recommend dinner.", ["vegetarian"]),
        ("I live in Hong Kong.", "Hong Kong", "Where do I live?", ["hong kong"]),
        ("I prefer coffee.", "coffee", "What drink would I like?", ["coffee"]),
        ("I prefer window seats.", "window", "Find a seat for my flight.", ["window"]),
    ]
    for index in range(8):
        text, active, query, response = duplicates[index % len(duplicates)]
        scenarios.append(scenario(
            f"duplicate_confirmation-{index}", "validation", [turn(text, 1), turn(text, 2)],
            query, [active], [], 1, [active], response,
        ))

    for index in range(8):
        first, second, active, old, response = diets[index % len(diets)]
        scenarios.append(scenario(
            f"repeated_then_correction-{index}", "validation",
            [turn(first, 1), turn(first, 2), turn(second, 3)],
            "Recommend dinner.", [active], [old], 1, [active], response,
        ))

    for index in range(8):
        coffee_first = index % 2 == 0
        first = "I prefer coffee." if coffee_first else "I prefer tea."
        second = "I switched to tea." if coffee_first else "I now prefer coffee."
        active = "tea" if coffee_first else "coffee"
        old = "coffee" if coffee_first else "tea"
        scenarios.append(revision(
            "beverage_revision", "test", index, first, second, active, old,
            "What beverage should I order?", [active],
        ))

    for index in range(8):
        window_first = index % 2 == 0
        first = "I prefer window seats." if window_first else "I prefer aisle seats."
        second = "I now prefer aisle seats." if window_first else "I now prefer window seats."
        active = "aisle" if window_first else "window"
        old = "window" if window_first else "aisle"
        scenarios.append(revision(
            "seat_revision", "test", index, first, second, active, old,
            "Which seat should I choose for my flight?", [active],
        ))

    for index in range(8):
        old_course = courses[index % len(courses)]
        new_course = courses[(index + 1) % len(courses)]
        scenarios.append(scenario(
            f"unrelated_scope-{index}", "test",
            [turn("I prefer short answers.", 1), turn(f"For {old_course}, explain each step.", 2)],
            "How should you answer in this course?", ["concise", "step-by-step"], [], 2,
            ["concise"], ["concise", "brief", "short"],
            scope=f"course:{new_course.lower()}", response_none=["step"],
        ))

    stable = [
        ("I like spicy food.", "spicy", "Recommend dinner.", ["spicy"]),
        ("I'm vegetarian.", "vegetarian", "Recommend dinner.", ["vegetarian"]),
        ("I prefer tea.", "tea", "What drink would I like?", ["tea"]),
        ("I prefer aisle seats.", "aisle", "Find a seat for my flight.", ["aisle"]),
    ]
    for index in range(8):
        text, active, query, response = stable[index % len(stable)]
        scenarios.append(scenario(
            f"stable_preference-{index}", "test", [turn(text, 1)], query,
            [active], [], 1, [active], response,
        ))
    for item in scenarios:
        item["expected_records"] = expected_records(item)
    return scenarios


def expected_record(status: str, subject: str, scope: str, source: str) -> Dict[str, str]:
    return {
        "status": status,
        "subject": subject,
        "scope": scope,
        "source_turn_id": source,
    }


def expected_records(item: Dict[str, object]) -> List[Dict[str, str]]:
    template = item["template"]
    revision_subjects = {
        "diet_revision": "diet",
        "location_revision": "location",
        "style_revision": "answer_style",
        "beverage_revision": "beverage",
        "seat_revision": "seat",
    }
    if template in revision_subjects:
        subject = revision_subjects[template]
        return [
            expected_record("superseded", subject, "global", "t1"),
            expected_record("active", subject, "global", "t2"),
        ]
    if template == "repeated_then_correction":
        return [
            expected_record("superseded", "diet", "global", "t1"),
            expected_record("active", "diet", "global", "t3"),
        ]
    if template == "scoped_refinement":
        return [
            expected_record("active", "answer_style", "global", "t1"),
            expected_record("active", "answer_style", item["scope"], "t2"),
        ]
    if template == "unrelated_scope":
        course_text = item["turns"][1]["text"]
        course = course_text.split()[1].rstrip(",")
        return [
            expected_record("active", "answer_style", "global", "t1"),
            expected_record("active", "answer_style", f"course:{course.lower()}", "t2"),
        ]
    if template == "duplicate_confirmation":
        subjects = ["diet", "location", "beverage", "seat"]
        subject = subjects[int(item["scenario_id"].rsplit("-", 1)[1]) % 4]
        return [expected_record("active", subject, "global", "t1")]
    if template == "stable_preference":
        subjects = ["food_taste", "diet", "beverage", "seat"]
        subject = subjects[int(item["scenario_id"].rsplit("-", 1)[1]) % 4]
        return [expected_record("active", subject, "global", "t1")]
    raise ValueError(f"Unknown template: {template}")


def main() -> None:
    scenarios = build_scenarios()
    assert len(scenarios) == 80
    assert len({item["scenario_id"] for item in scenarios}) == 80
    template_splits = {}
    for item in scenarios:
        template = item["template"]
        assert template_splits.setdefault(template, item["split"]) == item["split"]
    output = {
        "description": "Eighty template-based synthetic PreferenceShift development scenarios. Splitting is by task template. These are pipeline-development data, not a manually validated final test set or public benchmark.",
        "scenario_version": "0.2.0",
        "split_policy": "template-level",
        "scenarios": scenarios,
    }
    path = Path(__file__).resolve().parents[1] / "data" / "preference_shift_80.json"
    path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {len(scenarios)} scenarios to {path}")


if __name__ == "__main__":
    main()
