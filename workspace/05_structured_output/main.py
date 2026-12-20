"""Read typed fields from an agent and check its count with Python."""

import asyncio

from agents import Agent, Runner
from pydantic import BaseModel, Field

from lab_ollama import local_agent_model


class LetterCount(BaseModel):
    positions: list[int] = Field(description="One-based positions of the matching letters")
    final_answer: int = Field(description="Number of matching letters")


async def main():
    word = "strawberry"
    async with local_agent_model() as model:
        counter = Agent(
            name="Letter counter",
            instructions="Count occurrences of the requested letter and give their positions.",
            output_type=LetterCount,
            model=model,
        )
        result = await Runner.run(counter, f"How many times does 'r' occur in '{word}'?")
        answer = result.final_output_as(LetterCount)
        print(answer.model_dump_json(indent=2))
        print(f"Python count: {word.count('r')}")


if __name__ == "__main__":
    asyncio.run(main())
