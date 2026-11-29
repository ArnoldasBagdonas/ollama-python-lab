"""Instruction following benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, bullet_rules


PROMPT = (
    'Explain why database indexes improve query performance. Answer in exactly 3 bullet '
    'points, with 5 to 12 words in each bullet. Do not use the words AI, model, or '
    'system.'
)

RULES = {"bullets": 3, "min_words": 5, "max_words": 12, "forbidden": ["AI", "model", "system"]}


def ask(model: str, *, chat=chat, **chat_options) -> ChatResponse:
    response: ChatResponse = chat(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        **chat_options,
    )
    return response


def observe(answer: str) -> Observation:
    return bullet_rules(answer, RULES)


if __name__ == "__main__":
    model = os.environ["OLLAMA_MODEL"]
    response = ask(model)
    answer = response.message.content or ""
    print(answer)
    print(observe(answer).as_row())
