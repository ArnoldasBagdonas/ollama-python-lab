"""Register the lab's Open Terminal in the pinned Open WebUI installation."""

import asyncio
import os
import secrets
from pathlib import Path


async def register():
    # The WebUI CLI has finished its database migrations and created this local key.
    if "WEBUI_SECRET_KEY" not in os.environ:
        os.environ["WEBUI_SECRET_KEY"] = Path(".webui_secret_key").read_text()
    from open_webui.models.config import Config

    # make run holds the install lock. Publish atomically to the waiting runner.
    key_path = Path(os.environ["LAB_SANDBOX_KEY"])
    if not key_path.exists():
        temporary = key_path.with_suffix(".tmp")
        temporary.write_text(secrets.token_hex(32), encoding="ascii")
        temporary.chmod(0o644)
        temporary.replace(key_path)
    key = key_path.read_text(encoding="ascii").strip()
    if not key:
        raise ValueError("The sandbox key file is empty")

    setting = "machines.connections"
    url = "http://sandbox:8000"
    machines = await Config.get(setting, [])
    for machine in machines:
        # Saved chats and file links reference the original machine ID.
        if machine.get("id") in {"sandbox", "lab-sandbox"} and machine.get("url") == url:
            if machine.get("name") != "sandbox" or machine.get("key") != key:
                machine.update(name="sandbox", key=key)
                await Config.upsert({setting: machines})
            return
    if any(machine.get("id") == "sandbox" for machine in machines):
        raise ValueError("A different WebUI machine already uses the sandbox ID")
    machines.append({
        "id": "sandbox", "name": "sandbox", "url": url,
        "auth_type": "bearer", "key": key, "config": {"access_grants": []},
    })
    await Config.upsert({setting: machines})


asyncio.run(register())
