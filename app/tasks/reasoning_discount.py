"""Reasoning discount benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, json_fields


PROMPT = (
    'Four items cost $25 each. Apply a 15% discount to the subtotal, then 8% tax to the '
    'discounted price. Use the calculator tool if useful. What is the final total? '
    'Finish with JSON only: {"total": number}.'
)

EXPECTED = {"total": 91.8}


def ask(model: str, *, chat=chat, **chat_options) -> ChatResponse:
    response: ChatResponse = chat(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        **chat_options,
    )
    return response


def observe(answer: str) -> Observation:
    return json_fields(answer, EXPECTED)


if __name__ == "__main__":
    model = os.environ["OLLAMA_MODEL"]
    response = ask(model)
    answer = response.message.content or ""
    print(answer)
    print(observe(answer).as_row())
