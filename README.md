# Local AI lab for VS Code

Chat with an AI model running on your computer, ask an agent to help with project files, or work on a design in KiCad or FreeCAD. You can also build automations with n8n. The lab sets up the apps and command-line tools in a VS Code devcontainer, a workspace with its own tools and settings.

**Use VS Code’s integrated terminal for every command in this Quick Start.** Put your project files in the repository’s `workspace/` folder. Changes you save in that folder also appear on your computer.

## Quick Start

**Before you begin**, install Git, GNU Make, desktop VS Code with the **Dev Containers** extension, and Docker. On Windows, use Docker Desktop with WSL2 in Linux-container mode. On Linux, use Docker Engine with Docker Compose. Start Docker before opening the lab.

**Memory.** Plan for at least 64 GiB of RAM to use the default GPU model with its current settings. If you have less memory, try a smaller model or lower its `context` in [models.ollama.json](model-config/models.ollama.json).

### 1. Open the devcontainer

In VS Code, open the Command Palette, choose **Git: Clone**, and paste this address.

```text
https://github.com/ArnoldasBagdonas/ollama-python-lab.git
```

Open the cloned folder when prompted. Choose **Terminal → New Terminal** and run the launcher.

```sh
make devcontainer
```

Wait for VS Code to reopen the project in the devcontainer. The first launch may take a few minutes while Docker downloads and sets up the tools.

### 2. Start the tools you want

Once VS Code shows the devcontainer is open, choose **Terminal → New Terminal** again. Start with `make ollama` for your first chat.

| Command | What it opens |
| --- | --- |
| `make ollama` | Open WebUI for chat and n8n for automation. If you’re new to the lab, start in the **Open WebUI** tab. |
| `make screen` | The sandbox CAD desktop in VS Code. You and the WebUI agent can see the same editor and take turns using the keyboard and mouse. |

## Install or choose a model

Run these commands in the devcontainer terminal.

```bash
make ollama ACTION=list
make ollama ACTION=install MODEL=qwen3.6:35b
make ollama MODEL=qwen3.6:35b
```

[models.ollama.json](model-config/models.ollama.json) lists recommendations and their context limits.
`make ollama` shows the installed tags, the catalog with model states, and a command for installing a missing model before opening the apps. Use `ACTION=list` to see the same catalog on its own. `n.a.` means a model is not installed.
The launcher selects the first installed recommendation for terminal agents. Supply `MODEL` to select
another installed tag. Open WebUI and n8n send the model each request needs. Ollama loads it on demand
and keeps it in memory for its normal idle period. Use `make ollama ACTION=warm MODEL=<tag>` to
load it ahead of a request or `make ollama ACTION=release MODEL=<tag>` to release an idle model.

`make ollama` applies the configured context limit to the selected local tag. Open WebUI, n8n, and the terminal clients can all use `qwen3.6:35b` directly. Rerun `make ollama` after changing the catalog or pulling the model again. Set a model's `context` value to `null` to use the Ollama server default.

### Model storage and cleanup

On Ubuntu, the current CPU and Linux AMD profiles use the same Docker-managed Ollama volume, `ollama-python-lab-n8n-linux-amd_ollama-data`. `make devcontainer` reuses it across checkouts using this configuration and creates an empty one after a full Docker purge. Project files live in the host's `workspace/` bind mount.

Run these commands from the host checkout. All cleanup targets accept `PREVIEW=1` to show the scope without applying changes.

```sh
make devcontainer-clean PREVIEW=1
make model-storage-clean PREVIEW=1
make docker-clean-all PREVIEW=1
```

`make devcontainer-clean` removes this checkout's containers and local images while retaining Docker volumes. `make model-storage-clean` clears downloaded models from the shared and older Linux AMD Ollama volumes, the older FastFlowLM volume, and `~/Projects/comfyui-data/workspace/comfyui/models`. Stop the services using those files before confirming. `make docker-clean-all` is the full Docker purge, including app databases and downloaded model volumes.

## Choose a tool

VS Code sets these tools up when it builds the devcontainer. Pick one to start.

| Tool | How to open it | What it’s for |
| --- | --- | --- |
| **Open WebUI** | Opens with `make ollama`. Reopen it with `make webui`. | Chat with a local AI model. Start here for your first conversation. |
| **n8n** | Opens with `make ollama`. Reopen it with `make n8n`. | Build automations by connecting steps. A step can use a local AI model. |
| **Cline** | Open the **Cline** extension in the VS Code sidebar. | Ask an agent to explain or edit files while you work in VS Code. |
| **OpenCode** | Run `opencode` in the devcontainer terminal. | Ask an agent to implement or debug a change across project files. |
| **Qwen Code** | Run `qwen` in the devcontainer terminal. | Work with project files and paste a screenshot to show the agent what you see. |
| **Pi** | Run `pi` in the devcontainer terminal. | Give a terminal agent a task and attach a file or reference image. |
| **Goose CLI** | Run `goose session` in the devcontainer terminal. | Work through a task that involves several steps, tools, or commands. |

For a first conversation, open Open WebUI and send a simple prompt such as “Explain what you can help me with in one sentence.”

The OpenCode profile generated by `make ollama` selects **Lab DDGS** for web search. Its search client runs inside the existing devcontainer and sends queries to public search engines. It uses the DDGS package installed with Open WebUI and requires no search API key. OpenCode continues to use the selected Ollama model.

This branch uses its own Compose project and n8n data volume. The first time you open n8n, create an owner account. Open the editor with `make n8n` to create your first workflow.

To work on CAD in Open WebUI, select **sandbox** first, then attach the input files. WebUI saves those attachments in the sandbox's working folder so its CAD tools can use them. You can also put files directly in `workspace/webui-sandbox/`. The agent sees the same files at `/sandbox` and can look up commands with `cad-help`.

Select **sandbox** in your Open WebUI chat to use the terminal, clone public repositories with `git clone https://…`, or download dependencies with `curl` and package managers that honor HTTP proxy settings. The sandbox proxy allows public HTTP and HTTPS and blocks private, loopback, and link-local destinations.

In the chat composer, choose **+ → Tools → Internet** to give the model web search and public page reading for that chat. If the **+** menu only shows attachment options after setup, use the reload button beside the Open WebUI tab's address bar to refresh its tool list. You can select **Internet** and **sandbox** together or use either one on its own. Search uses the configured Open WebUI provider, with the bundled DDGS provider as the default. Page fetching returns text from public HTML and plain text pages.

Run `make screen` to see the sandbox desktop. Use `make screen APP=kicad` or `make screen APP=freecad` to open an editor yourself. For work in the main devcontainer with the VS Code agents, run `make screen TARGET=workspace`.

To work from photos, choose a vision-capable Ollama model and attach several views and a measured dimension for scale.

## Recover a local account

From an interactive **host** terminal in the checkout, with the devcontainer open, run the command for the affected app.

```sh
make recover-account APP=n8n
make recover-account APP=open-webui
```

The command finds the running project for this checkout, shows the owner or admin login email, and prompts twice for a new password with input hidden. If Open WebUI has several eligible admins, select one by number. An existing account is required. Recovery updates that account in place. n8n restarts after a successful reset.

## Validate changes

Run `make check` in the devcontainer for the Docker targeting, model proxy, client profile, and terminal-paste regressions. Use the actual tools for a smoke check after changing the image or runtime wiring.

1. On the host, run `make devcontainer` and confirm VS Code opens the expected profile. After changing images, use **Dev Containers: Rebuild Container**.
2. Inside the devcontainer, run `make ollama ACTION=list` and `make ollama`. Send a short prompt in Open WebUI and confirm an installed model responds. Run a small manual workflow in n8n and check its execution result.
3. Use Open WebUI's **sandbox** terminal to write a test file under `/sandbox` and clone a public repository over HTTPS. Check that the file appears under `workspace/webui-sandbox/` on the host. Open FreeCAD or KiCad with `make screen APP=freecad` or `make screen APP=kicad`.
4. In a new Open WebUI chat, enable **Internet** and ask it to find a public project's documentation and read the page it finds.
5. Paste an image into a VS Code terminal with `Ctrl+K Ctrl+V`. Verify that the path appears in the original terminal and the input remains editable.
6. To verify account-recovery changes, use disposable app data. Create a test owner or admin, run recovery from the host, and sign in with the new password. Verify the existing workflow or chat is still there.

## More help

Run `make help` in the VS Code terminal for the command list. To run the local multi-agent example, see the [Python agent quick start](workspace/python-agent/README.md).
