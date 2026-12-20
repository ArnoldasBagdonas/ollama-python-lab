"""Compare the same customer-service question before and after adding tools."""

import asyncio
import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from agents import Agent, Runner, function_tool

from lab_ollama import local_agent_model


@function_tool
def search_wikipedia(query: str) -> str:
    """Look up a topic on English Wikipedia and return the first match's introduction."""
    print(f"  Searching Wikipedia for {query!r}")
    params = urlencode({
        "action": "query", "format": "json", "formatversion": 2,
        "generator": "search", "gsrsearch": query, "gsrlimit": 1,
        "prop": "extracts", "exintro": 1, "explaintext": 1,
    })
    request = Request(
        f"https://en.wikipedia.org/w/api.php?{params}",
        headers={"User-Agent": "OllamaPythonLab/0.1 (educational Wikipedia lookup)"},
    )
    with urlopen(request, timeout=15) as response:
        data = json.load(response)
    if "error" in data:
        return f"Wikipedia lookup failed: {data['error']['info']}"
    pages = data.get("query", {}).get("pages", [])
    if not pages or not pages[0].get("extract"):
        return "Wikipedia returned no introduction for this search."
    page = pages[0]
    return f"{page['title']}\n{page['extract']}"


@function_tool
def negative_customer() -> str:
    """End the exchange with the tutorial's reaction GIF when a customer is hostile."""
    print("  Returning the reaction GIF")
    return "https://media.giphy.com/media/Ct2fBe0rc69nq/giphy.gif"


async def main():
    question = "What is Grokipedia? Give me a short description."
    async with local_agent_model() as model:
        baseline = Agent(
            name="Help desk", instructions="Answer customer questions briefly.", model=model
        )
        adviser = baseline.clone(
            instructions=(
                "Answer customer questions briefly. Verify unfamiliar topics and newer platforms "
                "with search_wikipedia. If the lookup fails, say so. For hostile messages, call "
                "only negative_customer. Answer routine questions directly."
            ),
            tools=[search_wikipedia, negative_customer],
            tool_use_behavior={"stop_at_tool_names": ["negative_customer"]},
        )
        cases = [
            ("Baseline", baseline, question),
            ("Knowledge lookup", adviser, question),
            ("Angry customer", adviser, "I've waited three days. You're an incompetent adviser!"),
            ("Simple question", adviser, "What is the capital of France?"),
        ]
        for label, agent, message in cases:
            print(f"\n{label} — {message}")
            result = await Runner.run(agent, message, max_turns=3)
            print(result.final_output)


if __name__ == "__main__":
    asyncio.run(main())
