"""Programming palindrome benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, python_observation, run_python_tests


PROMPT = (
    'Write a Python function is_palindrome(text: str) -> bool that ignores case and '
    'non-alphanumeric characters. If available, use check_python to test a candidate. Finish '
    'with only the final Python code in one code block.'
)

FUNCTION = "is_palindrome"
TESTS = [
    {"args": ["A man, a plan, a canal: Panama"], "expected": True},
    {"args": ["race a car"], "expected": False},
    {"args": [""], "expected": True},
    {"args": ["No lemon, no melon"], "expected": True},
]


def check_python(source: str) -> dict:
    """Test a candidate is_palindrome function against the task's fixed examples."""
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
