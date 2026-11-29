"""Summarization benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, ungraded


PROMPT = (
    'Summarize in one sentence: Enterprise AI adoption has accelerated, but many '
    'projects fail to deliver value because teams underestimate data quality, '
    'integration, governance, and change management. Successful teams start with narrow '
    'pilots, define measurable outcomes, and review failures continuously.'
)


def ask(model: str, *, chat=chat, **chat_options) -> ChatResponse:
    response: ChatResponse = chat(
        model=model,
        messages=[{"role": "user", "content": PROMPT}],
        **chat_options,
    )
    return response


def observe(answer: str) -> Observation:
    return ungraded(answer)


if __name__ == "__main__":
    model = os.environ["OLLAMA_MODEL"]
    response = ask(model)
    answer = response.message.content or ""
    print(answer)
    print(observe(answer).as_row())
