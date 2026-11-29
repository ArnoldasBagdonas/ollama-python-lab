"""Reasoning warehouse benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, json_fields


PROMPT = (
    'A warehouse has 240 items. 25% are defective. Of the non-defective items, 40% are '
    'reserved. Then 18 reserved non-defective items are shipped and 12 defective items '
    'are discarded. How many items remain, and how many are non-defective and not '
    'reserved? Use the calculator tool if useful. Finish with JSON only: {"remaining": '
    'number, "non_defective_unreserved": number}.'
)

EXPECTED = {"remaining": 210, "non_defective_unreserved": 108}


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
