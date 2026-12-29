# Local AI lab for VS Code

Chat with an AI model running on your computer, ask an agent to help with project files, or work on a design in KiCad or FreeCAD. You can also build automations with n8n. The lab sets up the apps and command-line tools in a VS Code devcontainer, a workspace with its own tools and settings.

Put your project files in the repository’s `workspace/` folder. Changes you save in that folder also appear on your computer.

## Quick Start

**Before you begin**, install Git, GNU Make, desktop VS Code with the **Dev Containers** extension, and Docker. On Windows, use Docker Desktop with WSL2 in Linux-container mode. On Linux, use Docker Engine with Docker Compose. Start Docker before opening the lab.

**Memory.** Plan for at least 64 GiB of RAM to use the default GPU model with its current settings. If you have less memory, try a smaller model or lower its `model_settings.<tag>.context` in [models.gpu.json](model-config/models.gpu.json).

### 1. Open the devcontainer

In VS Code, open the Command Palette, choose **Git: Clone**, and paste this address.

```text
https://github.com/ArnoldasBagdonas/ollama-python-lab.git
```

Open the cloned folder when prompted. Run the launcher from the checkout in a host terminal, including VS Code’s integrated terminal before the container opens. The launcher uses the Node.js runtime bundled with desktop VS Code and finds standard installations even when `code` is absent from `PATH`.

```sh
make devcontainer
```

Wait for VS Code to reopen the project in the devcontainer. The first launch may take a few minutes while Docker downloads and sets up the tools.

### 2. Start the tools you want

Once VS Code shows the devcontainer is open, choose **Terminal → New Terminal** again. Start with `make gpu` for your first chat.

| Command | What it opens |
| --- | --- |
| `make gpu` | Open WebUI for chat and n8n for automation. If you’re new to the lab, start in the **Open WebUI** tab. |
| `make npu` | The NPU model connection in Open WebUI on supported Linux systems with AMD XDNA2. Use it to inspect part photos, CAD drawings, and screenshots. |
| `make screen` | The sandbox CAD desktop in VS Code. You and the WebUI agent can see the same editor and take turns using the keyboard and mouse. |

## Install or choose a model

Run `make gpu` or `make npu` in the devcontainer terminal to see the categories and recommended models. Both commands accept `r` for recommended models, `d` for category defaults, or exact model names separated by commas. Press Enter to skip downloads. During a GPU download, Ollama reports progress for each layer. During an NPU download, the terminal shows FastFlowLM’s progress messages when available. Lemonade keeps downloading if you close the terminal while the devcontainer stays open.

| Catalog | Where the startup default is set |
| --- | --- |
| [models.gpu.json](model-config/models.gpu.json) | `make gpu` loads the first installed model in the `recommended` list. The first choice is currently `qwen3.6:35b`. |
| [models.npu.json](model-config/models.npu.json) | `make npu` loads the first installed model in the `recommended` list. The first choice for CAD images is `qwen3.5:9b`, followed by the smaller `qwen3.5:4b`. |

To use a specific model for this run, copy its exact name from the appropriate catalog and pass it with `MODEL=`. If it’s missing, the command offers to download it.

```sh
make gpu MODEL=qwen3.6:35b
make npu MODEL=qwen3.5:9b
```

In the GPU catalog, each `model_settings` entry keeps the configured `context` and `max_context` together. The catalog also sets per-request and per-run deadlines for the 3D benchmark. See the [benchmark timeout settings](docs/views3d.md#benchmark-deadlines).

To change your regular startup choice, install the model, move it to the top of the matching list in the JSON file, and run the command again. Rerun `make gpu` before starting a new terminal agent session so it picks up the model you selected.

## Choose a tool

VS Code sets these tools up when it builds the devcontainer. Pick one to start.

| Tool | How to open it | What it’s for |
| --- | --- | --- |
| **Open WebUI** | Opens with `make gpu`. Reopen it with `make webui`. | Chat with a local AI model. Start here for your first conversation. |
| **n8n** | Opens with `make gpu`. Reopen it with `make n8n`. | Build automations by connecting steps. A step can use a local AI model. |
| **Cline** | Open the **Cline** extension in the VS Code sidebar. | Ask an agent to explain or edit files while you work in VS Code. |
| **OpenCode** | Run `opencode` in the devcontainer terminal. | Ask an agent to implement or debug a change across project files. |
| **Qwen Code** | Run `qwen` in the devcontainer terminal. | Work with project files and paste a screenshot to show the agent what you see. |
| **Pi** | Run `pi` in the devcontainer terminal. | Give a terminal agent a task and attach a file or reference image. |
| **Goose CLI** | Run `goose session` in the devcontainer terminal. | Work through a task that involves several steps, tools, or commands. |

For a first conversation, open Open WebUI and send a simple prompt such as “Explain what you can help me with in one sentence.”

The first time you open n8n, create an owner account. Then open **Lab Ollama Starter** to try a workflow.

To work on CAD in Open WebUI, select **sandbox** first, then attach the input files. WebUI saves those attachments in the sandbox's working folder so its CAD and NPU tools can use them. You can also put files directly in `workspace/sandbox/`. The agent sees the same files at `/sandbox` and can look up commands with `cad-help`.

Run `make screen` to see the sandbox desktop. Use `make screen APP=kicad` or `make screen APP=freecad` to open an editor yourself. For work in the main devcontainer with the VS Code agents, run `make screen TARGET=workspace`.

To work from photos, provide several views and a measured dimension for scale. On the supported NPU profile, select **sandbox** and ask which installed NPU model fits the task. The agent can use `npu_models` to check the available tasks and `npu_inspect_reference` to inspect a local drawing or image. Manage model installation and loading with `make npu` in the VS Code devcontainer terminal.

Try the [kitchen CAD benchmark](workspace/ikea_kitchen_cad_benchmark/README.md) to turn dimensioned drawings into an editable kitchen model and check the result against the drawings.

## Reconstruct 3D designs from photos

In Open WebUI, select **Machine → 3d_from_views**, attach the images, and use **/3d_from_views**. Provide one photo showing matching objects from different angles or several photos of the same design. Supply a known measurement, or specify an assumed scale. The tools fit one shared design and export an editable FreeCAD file, STEP, STL, renders and a replay ZIP.

See the [3D reconstruction guide](docs/views3d.md) for Native tool calling, CLI commands, validation and local benchmarks.
See the [views3d benchmark report](packages/views3d/BENCHMARK_REPORT.md) for visual comparisons, CAD downloads, execution times and the accelerator comparison. The [package guide](packages/views3d/README.md) describes the implementation and the proposed n8n example.

## Repository layout

See the [repository map](docs/repository-structure.md) for the purpose of each top-level directory, the devcontainer services, and the workspace examples.

## More help

Run `make help` in the VS Code terminal for the command list. To try the included Python examples, see the [Python example setup guide](workspace/example_support/README.md).
