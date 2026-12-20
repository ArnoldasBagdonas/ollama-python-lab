# Local Ollama agents and Open WebUI

Run Cline, OpenCode, Qwen Code, Pi, and Goose CLI against local Ollama models. Open WebUI provides a browser chat interface to the same Ollama service.

The devcontainer includes Python 3.12, pip, uv, and the VS Code Python and Pylance extensions for developing Python projects in `workspace/`.

## Host memory requirement

The lab requires **at least 64 GiB of system RAM** for interactive coding with `qwen3.6:35b` at the configured 262,144-token context window. On the reference host, the CPU and integrated GPU share that memory.

## Start the workspace

1. Put the files you want to work on in `workspace/`. On the host, run the following from the checkout with Docker, GNU Make, and desktop VS Code with the Dev Containers extension installed.

   ```sh
   make devcontainer
   ```

   The launcher selects an AMD GPU when available on Ubuntu or Windows with WSL2. Use `MODE=cpu` to force CPU execution or `MODE=gpu` to require the GPU. After pulling changes to the container image or mount, use **Dev Containers: Rebuild Container** in VS Code.

2. In the container terminal, choose a model and open Open WebUI.

   ```sh
   make run MODEL=qwen3.6:35b
   ```

   If the selected model is missing, the terminal offers to download it. Run `make run` without a model to see the inventory. Model defaults and context limits are in [models.json](models.json).

3. Start `pi`, `qwen`, `opencode`, or `goose session` in the terminal. Each uses the model selected by `make run`. Goose's developer extension can read and edit files and run commands in `/workspace`. To switch models, run `make run MODEL=tag` and start a fresh session. Cline is available in the VS Code sidebar with its own local Ollama settings.

## Python examples

These seven terminal examples follow Sabaybiometzger’s tutorial in order and use the Ollama model selected by `make run`. [Build a Local Agent System with Ollama](https://medium.com/@sabaybiometzger/build-a-local-agent-system-with-the-openai-agents-sdk-and-ollama-3901e2550ed9)

| Example | What it demonstrates |
| --- | --- |
| [01 · Native Ollama client](workspace/01_ollama_client/main.py) | List installed models and generate a one-sentence answer. |
| [02 · OpenAI client](workspace/02_openai_client/main.py) | Ask the same question through Ollama’s OpenAI-compatible chat endpoint. |
| [03 · First agent](workspace/03_first_agent/main.py) | Define a joke-telling agent and run it with the Agents SDK. |
| [04 · Model settings](workspace/04_model_settings/main.py) | Set a poet agent’s sampling temperature. |
| [05 · Structured output](workspace/05_structured_output/main.py) | Return a typed letter count with Pydantic and compare it with Python’s count. |
| [06 · Tool calling](workspace/06_tool_calling/main.py) | Compare a support agent’s baseline answer with a Wikipedia lookup, a reaction to a complaint, and a direct reply. |
| [07 · Tools and handoffs](workspace/07_tools_and_handoffs/main.py) | Have a moderator consult two debate agents as tools and hand the results to a Markdown editor. |

Use `make run MODEL=tag` to select the Ollama LLM. In the devcontainer terminal, install the examples’ shared helper and dependencies once for the Python environment you use. [Shared Python setup](workspace/example_support/README.md)

```sh
python -m pip install -e /workspace/example_support
```

Run `python main.py` from any example folder. To try the native Ollama client, run these commands.

```sh
cd /workspace/01_ollama_client
python main.py
```

Examples 06 and 07 use tool calling. Example 06 sends the lookup term to English Wikipedia and prints the reaction GIF as a link. SDK tracing is disabled for the agent examples.

## Run code in Open WebUI

After rebuilding the devcontainer, run `make run` as usual. This registers **sandbox** for administrator chats. In the message box, click the cloud icon beside **+** and choose **sandbox**. The selected machine's name appears beside the icon. To use it by default for new chats in a folder, create or open a chat folder named **sandbox**, choose **… → Edit**, select **sandbox** as its machine and set its working directory to `/sandbox`.

Use an Ollama model with tool support. Open WebUI 0.14 uses native tool calling by default. Ask the model to run `gcc --version` to check the connection. A working chat shows a `run_command` tool call and the installed compiler version. The sandbox can also run Python 3.12 and render PNGs with Matplotlib or Pillow. [Open Terminal in Open WebUI](https://docs.openwebui.com/ecosystem/open-terminal/)

Ask the model to save both the editable `.py` and the rendered `.png` in `/sandbox`. Download either file from the machine's file browser, or open it directly in `workspace/sandbox/` on the host. This folder persists across rebuilds and is shared by chats using this machine.

For C debugging, ask the model to compile with `gcc -g -Og` and launch the binary under GDB. It can set a breakpoint, inspect variables, and return a backtrace in one tool call using `gdb --batch`. [GDB batch mode](https://sourceware.org/gdb/current/onlinedocs/gdb.html/Mode-Options.html)

The runner has two CPUs, 1 GiB of RAM and a private network with no internet route. Its only host folder is `workspace/sandbox/`. A gateway blocks the terminal's reverse connection to WebUI. To add Python libraries or system packages, edit [.devcontainer/sandbox/Dockerfile](.devcontainer/sandbox/Dockerfile) and rebuild. On Linux systems where your user ID or group ID differs from 1000, set `SANDBOX_UID` and `SANDBOX_GID` to the folder owner's IDs in the environment used to launch VS Code.

## Files and Git history

The container mounts the host's `workspace/` at `/workspace`. Edits appear immediately on the host. On first setup, the container creates a separate local Git baseline with no remote. Local commits survive closing an agent or restarting the same container. Rebuilding the container starts a new baseline from the files currently on the host.

The parent checkout's Git history stays on the host. VS Code Dev Containers can forward a running host SSH agent independently of the workspace mount. For work that requires host credentials to be inaccessible, use a host account or VM without those credentials. [VS Code credential sharing](https://code.visualstudio.com/remote/advancedcontainers/sharing-git-credentials)

## Screenshots and browser previews

For a visual task, run `make run MODEL=qwen3.6:35b AGENT_BROWSER=1`, then open a fresh Qwen Code or Pi session. Ask it to open the local preview URL, take a screenshot, and compare it with your reference. Use a vision-capable model. In the Qwen terminal, press **Ctrl+K, Ctrl+V**, then paste the reference image into the box. In Pi, pass a reference file with `pi @reference.png`.

Run `make help` for the available commands. From the host, `make devcontainer-clean` removes this checkout's containers and keeps downloaded models. `make docker-clean-all` is a system-wide purge that also removes model volumes and other projects' Docker data after confirmation.
