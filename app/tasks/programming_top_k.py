"""Programming top k benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, python_observation, run_python_tests


PROMPT = (
    'Write a Python function top_k_frequent(words: list[str], k: int) -> list[str]. '
    'Return the k most frequent distinct words, sorted by descending frequency and then '
    'alphabetically. Return [] when k <= 0. Use only the Python standard library. '
    'If available, use check_python to test a candidate. Finish with only the final Python code '
    'in one code block.'
)

FUNCTION = "top_k_frequent"
TESTS = [
    {"args": [["b", "a", "b", "c", "a", "b"], 2], "expected": ["b", "a"]},
    {"args": [["z", "a", "z", "a"], 2], "expected": ["a", "z"]},
    {"args": [["x", "x"], 5], "expected": ["x"]},
    {"args": [[], 3], "expected": []},
    {"args": [["a"], 0], "expected": []},
]


def check_python(source: str) -> dict:
    """Test a candidate top_k_frequent function against the task's fixed examples."""
    return run_python_tests(source, FUNCTION, TESTS)


def ask(model: str, *, chat=chat, **chat_options) -> ChatResponse:
    response: ChatResponse = chat(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        **chat_options,
    )
    return response


def observe(answer: str) -> Observation:
    return python_observation(check_python(answer), len(TESTS))


if __name__ == "__main__":
    model = os.environ["OLLAMA_MODEL"]
    response = ask(model)
    answer = response.message.content or ""
    print(answer)
    print(observe(answer).as_row())
