"""Run a local debate with specialist tools and a Markdown handoff."""

import argparse
import asyncio

from agents import Agent, AgentsException, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from openai import APIError, AsyncOpenAI
from pydantic import BaseModel, Field


DEFAULT_TOPIC = "Should a small team try a four-day workweek?"


class Arguments(BaseModel):
    arguments: list[str] = Field(description="Two or three concise arguments for this position.")


def build_moderator(model: OpenAIChatCompletionsModel) -> Agent:
    advocate = Agent(
        name="Advocate",
        instructions="Make the strongest practical case for the proposal. Give two or three distinct arguments.",
        output_type=Arguments,
        model=model,
    )
    skeptic = Agent(
        name="Skeptic",
        instructions="Make the strongest practical case against the proposal. Give two or three distinct arguments.",
        output_type=Arguments,
        model=model,
    )
    formatter = Agent(
        name="Markdown editor",
        instructions=(
            "Present the two specialists' arguments as Markdown. Use a short title, "
            "a 'Case for' section, and a 'Case against' section. Preserve the substance "
            "of each point and add no new claims."
        ),
        model=model,
    )
    return Agent(
        name="Moderator",
        instructions=(
            "Call gather_case_for and gather_case_against with the user's full question. "
            "Wait for both results, then hand off to the Markdown editor for the final response."
        ),
        tools=[
            advocate.as_tool(tool_name="gather_case_for", tool_description="Get the case for the proposal."),
            skeptic.as_tool(tool_name="gather_case_against", tool_description="Get the case against the proposal."),
        ],
        handoffs=[formatter],
        model=model,
    )


async def run(topic: str, model_name: str, base_url: str) -> str:
    set_tracing_disabled(True)
    async with AsyncOpenAI(base_url=base_url, api_key="ollama", timeout=120) as client:
        model = OpenAIChatCompletionsModel(model=model_name, openai_client=client)
        result = await Runner.run(build_moderator(model), topic, max_turns=8)
    return result.final_output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topic", nargs="?", default=DEFAULT_TOPIC, help="question for both specialists")
    parser.add_argument("--model", default="qwen3:4b", help="installed Ollama model tag")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434/v1", help="Ollama OpenAI-compatible URL")
    args = parser.parse_args()

    try:
        print(asyncio.run(run(args.topic, args.model, args.base_url)))
    except (APIError, AgentsException) as error:
        parser.exit(1, f"Agent run failed for {args.model} at {args.base_url}: {error}\n")


if __name__ == "__main__":
    main()
