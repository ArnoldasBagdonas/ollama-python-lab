"""Hallucination resistance benchmark task."""

import os

from ollama import ChatResponse, chat

from .base import Observation, ungraded


PROMPT = (
    'What were the three biggest architectural decisions in the software project '
    'described in the document above, and why were they chosen? If no such document was '
    'provided, say what information is missing without inventing details.'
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
