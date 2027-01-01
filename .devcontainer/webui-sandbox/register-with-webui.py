"""Register the lab's selectable sandbox machine and Internet tool in Open WebUI."""

import asyncio
import os
from pathlib import Path
from tempfile import TemporaryDirectory


async def register_sandbox(key_path):
    from open_webui.models.config import Config

    key = Path(key_path).read_text(encoding="ascii").strip()
    if not key:
        raise ValueError("The sandbox key file is empty")

    setting = "machines.connections"
    url = "http://sandbox:8000"
    machines = await Config.get(setting, []) or []
    updates = {}
    for machine in machines:
        # Saved chats and file links reference the original machine ID.
        if machine.get("id") in {"sandbox", "lab-sandbox"} and machine.get("url") == url:
            config = machine.get("config") or {}
            if (machine.get("name") != "sandbox" or machine.get("key") != key
                    or config.get("chat_uploads") != "filesystem"):
                machine.update(name="sandbox", key=key, config={**config, "chat_uploads": "filesystem"})
                updates[setting] = machines
            break
    else:
        if any(machine.get("id") == "sandbox" for machine in machines):
            raise ValueError("A different WebUI machine already uses the sandbox ID")
        machines.append({
            "id": "sandbox", "name": "sandbox", "url": url,
            "auth_type": "bearer", "key": key,
            "config": {"access_grants": [], "chat_uploads": "filesystem"},
        })
        updates[setting] = machines

    # Drop the old lab-owned direct CAD connection after the runner is registered.
    legacy_setting = "tool_server.connections"
    connections = await Config.get(legacy_setting, []) or []
    remaining = [item for item in connections if not (
        (item.get("info") or {}).get("id") == "ollama-lab-cad"
        and item.get("url") == "http://127.0.0.1:8765/mcp"
    )]
    if len(remaining) != len(connections):
        updates[legacy_setting] = remaining
    if updates:
        await Config.upsert(updates)


async def register_internet():
    from open_webui.models.tools import ToolForm, Tools
    from open_webui.models.users import Users

    tool_id = "ollama_lab_internet"
    content = Path(__file__).with_name("internet-tool.py").read_text(encoding="utf-8")
    current = await Tools.get_tool_by_id(tool_id)
    if current and not current.meta.model_extra.get("ollama_lab_managed"):
        print("Internet tool registration skipped. Another tool uses the lab's Internet ID.")
        return
    if current and current.content == content:
        return

    from open_webui.utils.plugin import ENABLE_TOOLS, get_tool_sandbox_engine, load_tool_module_by_id
    from open_webui.utils.tools import get_tool_specs

    if not ENABLE_TOOLS or await get_tool_sandbox_engine() is not None:
        print("Internet requires Open WebUI's Python workspace tool runtime.")
        return

    module, manifest, _ = await load_tool_module_by_id(tool_id, content=content)
    specs = get_tool_specs(module)
    if current:
        await Tools.update_tool_by_id(tool_id, {"content": content, "specs": specs}, module=module)
        return

    owner = await Users.get_first_user()
    await Tools.insert_new_tool(
        owner.id if owner else None,
        ToolForm(
            id=tool_id,
            name="Internet",
            content=content,
            meta={
                "description": "Search the public web and read pages in this chat.",
                "manifest": manifest,
                "ollama_lab_managed": True,
            },
            access_grants=[{"principal_type": "user", "principal_id": "*", "permission": "read"}],
        ),
        specs,
        module=module,
    )


async def register():
    key_path = os.environ.get("LAB_SANDBOX_KEY")
    if key_path:
        await register_sandbox(key_path)
    await register_internet()


if __name__ == "__main__":
    # Match the packaged CLI and keep its static initialization away from the live server.
    if not os.environ.get("WEBUI_SECRET_KEY"):
        os.environ["WEBUI_SECRET_KEY"] = Path(".webui_secret_key").read_text().strip()
    os.environ["FROM_INIT_PY"] = "true"
    with TemporaryDirectory(prefix="lab-webui-tools-") as static:
        os.environ["STATIC_DIR"] = static
        asyncio.run(register())
