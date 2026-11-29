"""Factory for the small, self-contained benchmark cases."""

from importlib import import_module
from typing import Any


TASKS = {
    "reasoning_warehouse": "reasoning",
    "programming_top_k": "programming",
    "reasoning_discount": "reasoning",
    "programming_palindrome": "programming",
    "instruction_following": "instruction",
    "summarization": "summarization",
    "hallucination_resistance": "grounding",
}


def create_cases(names: list[str] | None = None) -> list[dict[str, Any]]:
    requested = set(names or TASKS)
    unknown = requested - TASKS.keys()
    if unknown:
        raise ValueError(f"unknown cases: {', '.join(sorted(unknown))}")
    cases = []
    for name, category in TASKS.items():
        if name in requested:
            task = import_module(f".{name}", package=__name__)
            case = {"name": name, "category": category, "prompt": task.PROMPT, "ask": task.ask, "observe": task.observe}
            if category == "programming":
                case.update(function=task.FUNCTION, tests=task.TESTS, check_python=task.check_python)
            cases.append(case)
    return cases
