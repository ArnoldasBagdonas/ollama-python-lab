"""Migrate WebUI to Sandbox tools and register the optional second model provider."""

import asyncio
import os
from pathlib import Path


async def register():
    if "WEBUI_SECRET_KEY" not in os.environ:
        os.environ["WEBUI_SECRET_KEY"] = Path(".webui_secret_key").read_text()
    from open_webui.models.config import Config

    updates = {}
    setting = "tool_server.connections"
    connections = await Config.get(setting, []) or []
    remaining = [item for item in connections if not (
        (item.get("info") or {}).get("id") == "ollama-lab-cad"
        and item.get("url") == "http://127.0.0.1:8765/mcp"
    )]
    if os.environ.get("LAB_SANDBOX_KEY") and len(remaining) != len(connections):
        updates[setting] = remaining

    base = os.environ.get("LAB_NPU_URL")
    if base and os.environ.get("LAB_REGISTER_NPU") == "1":
        urls = await Config.get("openai.api_base_urls", []) or []
        keys = await Config.get("openai.api_keys", []) or []
        if base not in urls:
            # Keep custom providers and their indices. Reuse an unused stock OpenAI slot.
            if urls == ["https://api.openai.com/v1"] and not any(keys):
                urls, keys = [], []
            updates["openai.api_base_urls"] = [*urls, base]
            updates["openai.api_keys"] = [*(keys + [""] * len(urls))[:len(urls)], ""]
        if not await Config.get("openai.enable", False):
            updates["openai.enable"] = True

    if updates:
        await Config.upsert(updates)


asyncio.run(register())
