"""Set the sampling temperature for a poet agent."""

import asyncio

from agents import Agent, ModelSettings, Runner

from lab_ollama import local_agent_model


async def main():
    async with local_agent_model() as model:
        poet = Agent(
            name="Poet",
            instructions="Turn everyday greetings into short love poems.",
            model=model,
            model_settings=ModelSettings(temperature=2.0),
        )
        result = await Runner.run(poet, "Hello, my friend!")
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
