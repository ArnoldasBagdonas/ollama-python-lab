"""Run a joke-telling agent with the local Ollama model."""

import asyncio

from agents import Agent, Runner

from lab_ollama import local_agent_model


async def main():
    async with local_agent_model() as model:
        comedian = Agent(name="Comedian", instructions="Tell short, playful jokes.", model=model)
        result = await Runner.run(comedian, "Tell me a joke about a German civil servant.")
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
