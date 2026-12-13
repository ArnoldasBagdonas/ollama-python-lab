# Ollama Python Lab

Benchmark local Ollama models on reasoning, instruction following, summarization, and generated Python code. Compare CPU and GPU placement, answer quality, memory use, and generation speed. [Latest complete results](benchmark/RESULTS.md)

## Run a benchmark

Run `make help` in the checkout for host commands, benchmark options, and cleanup targets.

1. From the checkout on Ubuntu, Windows, or WSL, run `make devcontainer` to open the workspace in the last active VS Code window. The launcher prefers the AMD GPU profile when it detects the required devices and falls back to **Portable CPU only**. Use `MODE=cpu` to select CPU or `MODE=gpu` to require the GPU profile. The Dev Containers extension builds or starts the workspace and shows progress in VS Code. Use **Dev Containers: Rebuild Container** to force a rebuild. The host uses GNU Make, Docker with Compose, and desktop VS Code with Dev Containers. Python runs inside the workspace.
2. In the new window's terminal, try a single model and case on CPU and GPU.

   ```sh
   make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"
   ```

3. Run the full suite with `make benchmark MODE=gpu`, `make benchmark MODE=both`, or `make benchmark` for CPU. Ollama downloads missing models on first use and reuses them on later runs.

After closing the window, use `make devcontainer-undo` on the host to undo any backend startup performed by the launcher.

Run cleanup commands from a host terminal while Docker is running.

| Target | Scope |
|---|---|
| `make devcontainer-clean` | Removes this checkout's Compose containers, networks, and local workspace images. Keeps downloaded Ollama models for the next run. |
| `make docker-clean-all` | Shows disk usage on each selected engine and asks once before removing **every project's containers, images, local volumes (including models), unused networks, and build cache**. |

On Ubuntu, `make docker-clean-all` targets native Docker (`default`) and also Docker Desktop when its `desktop-linux` context exists. Each selected engine must be running. Windows and WSL target Docker Desktop. To purge just one engine, use `make docker-clean-all PURGE_CONTEXT=default` or `make docker-clean-all PURGE_CONTEXT=desktop-linux`.

## Choose what to measure

| Setting | Usage | Default |
|---|---|---|
| Execution mode | `MODE=cpu`, `gpu`, or `both` | CPU |
| Models | Repeat `--model` in `ARGS` | All models in [benchmark/config.json](benchmark/config.json) |
| Cases | Repeat `--case` in `ARGS` | All registered [tasks](app/tasks) |
| Context window | `BENCHMARK_NUM_CTX` | 32,768 tokens |
| Maximum response length | `BENCHMARK_NUM_PREDICT` | 256 tokens |
| Thinking | `ARGS="--think"` | Off |

## Read the results

Every run prints its report path and writes Markdown, JSON, and CSV under `benchmark/results/` (or `benchmark/results-local/` if the original directory is read-only). A full run without model or case filters also updates the [tracked results table](benchmark/RESULTS.md).

Compare the same model and case across modes. Zero GPU placement indicates CPU execution. Nonzero placement shows that Ollama offloaded some or all of the model. The answer check is independent of placement. `passed` and `failed` describe the answer, while `NA` marks a manual review or a run error. RAM and swap figures reflect what the workspace can see.

For grading rules, warmup behavior, and measurement details, see the [benchmark reference](benchmark/README.md).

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

Start `pi`, `qwen`, or `opencode` in the terminal. Each uses the model selected by `make run`. Cline is available in the VS Code sidebar with its own local Ollama settings.
