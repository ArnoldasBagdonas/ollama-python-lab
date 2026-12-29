"""Idempotently register the views machine and seed the optional slash prompt."""

import asyncio
import os
from pathlib import Path

MACHINE = "3d_from_views"
URL = "http://views3d:8000"


async def register():
    if "WEBUI_SECRET_KEY" not in os.environ:
        os.environ["WEBUI_SECRET_KEY"] = Path(".webui_secret_key").read_text().strip()
    from open_webui.models.config import Config
    from open_webui.models.prompts import Prompts, PromptForm
    from open_webui.models.users import Users

    key = Path(os.environ["LAB_VIEWS3D_KEY"]).read_text(encoding="ascii").strip()
    if not key:
        raise ValueError("The 3d_from_views machine key file is empty")
    setting = "machines.connections"
    machines = await Config.get(setting, []) or []
    existing = next((entry for entry in machines if entry.get("id") == MACHINE), None)
    if existing is None:
        machines.append({"id": MACHINE,"name": MACHINE,"url": URL,"auth_type":"bearer","key":key,
                         "config":{"access_grants":[],"chat_uploads":"filesystem"}})
        await Config.upsert({setting:machines})
    else:
        if existing.get("url") != URL:
            raise ValueError(f"{MACHINE} ID is already in use for a different endpoint")
        patch = {"name": MACHINE,"auth_type":"bearer","key":key,
                 "config":{**(existing.get("config") or {}),"chat_uploads":"filesystem"}}
        if any(existing.get(k) != v for k,v in patch.items()):
            existing.update(patch)
            await Config.upsert({setting:machines})

    if await Prompts.get_prompt_by_command("/"+MACHINE) is None:
        first_user = await Users.get_first_user()
        if first_user and first_user.role == "admin":
            source = Path(__file__).parent.parent/"prompts"/"3d_from_views.md"
            result = await Prompts.insert_new_prompt(first_user.id, PromptForm(
                command="/"+MACHINE,name=MACHINE,content=source.read_text(),tags=["CAD"],
                commit_message="Seed lab 3D reconstruction prompt"))
            if result is None:
                raise RuntimeError("Could not seed the 3d_from_views prompt")


if __name__ == "__main__":
    asyncio.run(register())
