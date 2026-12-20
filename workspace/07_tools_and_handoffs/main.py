"""Have a moderator consult two agents, then hand the conversation to an editor."""

import asyncio

from agents import Agent, Runner
from pydantic import BaseModel, Field

from lab_ollama import local_agent_model


class ArgumentList(BaseModel):
    arguments: list[str] = Field(
        min_length=1, description="Distinct arguments for the assigned view"
    )


async def main():
    async with local_agent_model() as model:
        darwin = Agent(
            name="Darwin",
            instructions="Present the evolutionary perspective in concise arguments.",
            model=model,
            output_type=ArgumentList,
        )
        creationist = Agent(
            name="Creationist",
            instructions="Present the creationist perspective in concise arguments.",
            model=model,
            output_type=ArgumentList,
        )
        editor = Agent(
            name="Markdown editor",
            handoff_description="Format the collected debate arguments for the reader.",
            instructions=(
                "Give each speaker a Markdown heading. Preserve the wording of their "
                "arguments and attribute each point to the speaker who made it."
            ),
            model=model,
        )
        moderator = Agent(
            name="Moderator",
            instructions=(
                "Pass the user's question to ask_darwin and ask_creationist. After both "
                "have returned their arguments, hand the conversation to the Markdown editor."
            ),
            tools=[
                darwin.as_tool(
                    tool_name="ask_darwin", tool_description="Consult the evolution advocate."
                ),
                creationist.as_tool(
                    tool_name="ask_creationist", tool_description="Consult the creation advocate."
                ),
            ],
            handoffs=[editor],
            model=model,
        )
        result = await Runner.run(moderator, "Is there a God?")
        print(f"Final response from {result.last_agent.name}\n")
        print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
