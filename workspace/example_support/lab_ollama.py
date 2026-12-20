"""Read the Ollama connection published by make run for the lab's Python examples."""

import json
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from agents import OpenAIChatCompletionsModel, set_tracing_disabled
from openai import AsyncOpenAI


@dataclass(frozen=True)
class OllamaProfile:
    base_url: str
    native_model: str
    chat_model: str


def selected_profile() -> OllamaProfile:
    # make run publishes one selected model in Pi's Ollama provider.
    path = Path.home() / ".pi/agent/models.json"
    try:
        provider = json.loads(path.read_text(encoding="utf-8"))["providers"]["ollama"]
        model = provider["models"][0]
        return OllamaProfile(provider["baseUrl"], model["name"], model["id"])
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        raise SystemExit(
            f"Could not read the selected Ollama model from {path}. "
            "Run make run in the devcontainer first."
        ) from error


@asynccontextmanager
async def local_agent_model():
    profile = selected_profile()
    set_tracing_disabled(True)
    async with AsyncOpenAI(base_url=profile.base_url, api_key="ollama") as client:
        yield OpenAIChatCompletionsModel(model=profile.chat_model, openai_client=client)
