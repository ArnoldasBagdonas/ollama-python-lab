# Repository map

The root `Makefile` is the command index. The devcontainer provisions the lab, `workspace/` holds working files and examples, and `packages/` holds reusable code. Full local benchmark runs live under the Git-ignored `benchmark-artifacts/` directory.

## Top-level directories

| Directory | Purpose |
| --- | --- |
| [.devcontainer/](../.devcontainer/) | Docker images, Compose services, model startup and client bridges. The base profile uses CPU. The AMD overlays opt into acceleration. |
| [.github/](../.github/) | Repository instructions for GitHub coding tools. |
| [.qwen/](../.qwen/) | Project settings for the Qwen command-line client. |
| [.vscode/](../.vscode/) | Recommended VS Code extensions for this checkout. |
| [benchmarks/](../benchmarks/) | Reproducible experiments. `views3d/` contains the real provider harness, offline regressions, fixtures, evaluator and report generator. |
| [docs/](.) | Lab-wide setup, operating instructions and cross-package guides. |
| [model-config/](../model-config/) | GPU and NPU model catalogs, context limits, model menus and GPU benchmark deadline settings. |
| [packages/](../packages/) | Reusable implementation code. `views3d/` contains the installable Python package, its implementation guide and its benchmark report. |
| [prompts/](../prompts/) | The editable Open WebUI prompt template and the fixed blind-benchmark prompt. |
| [tests/](../tests/) | Lab and host integration tests. `views3d/` tests the reconstruction API, fitting policy, geometry and native CAD operations. |
| [workspace/](../workspace/) | Files available to the main devcontainer at `/workspace`. Machine-specific subdirectories are mounted separately into their respective runners. |
| `benchmark-artifacts/` | Local run outputs, logs, full evidence bundles and delivery archives. `matrix-final/` is the repeated GPU/NPU matrix, `regression-final/` holds the offline references, and `delivery/` contains the verified downloads. |
| `.venv-views3d/` | Local, Git-ignored Python environment for running reconstruction tools on the host. |

Hidden directories such as `.git/`, `.agents/`, `.aws/` and `.codex/` belong to Git or local tooling. They are outside the reconstruction source and its evidence bundles.

## Devcontainer services and profiles

| Directory | Purpose |
| --- | --- |
| `.devcontainer/3d_from_views/` | Internal machine gateway, runner help and Python dependency locks for the reconstruction sandbox. |
| `.devcontainer/sandbox/` | Gateway and help for the original general-purpose terminal sandbox. |
| `.devcontainer/cad/` | FreeCAD and KiCad provisioning, desktop support and CAD integrations. |
| `.devcontainer/n8n/` | n8n initialization and the existing **Lab Ollama Starter** example. |
| `.devcontainer/lemonade/` | Local Lemonade/FastFlowLM image and service startup for the optional NPU provider. |
| `.devcontainer/linux-amd/` | ROCm GPU profile for Linux. |
| `.devcontainer/linux-amd-npu/` | Optional Linux AMD XDNA2 overlay. |
| `.devcontainer/windows-amd/` | AMD hardware profile for Windows and WSL. |

## Workspace examples and machine data

| Directory | Purpose |
| --- | --- |
| `workspace/01_ollama_client/`, `02_openai_client/` | Direct Ollama and OpenAI-compatible client examples. |
| `workspace/03_first_agent/`, `04_model_settings/` | First agent example and its model settings exercises. |
| `workspace/05_structured_output/`, `06_tool_calling/`, `07_tools_and_handoffs/` | Examples for schemas, tool calls and handing tasks between agents. |
| `workspace/example_support/` | Helpers shared by the numbered examples. |
| `workspace/ikea_kitchen_cad_benchmark/` | Existing kitchen CAD benchmark and its independent fixtures. |
| `workspace/3d_from_views/` | Photo uploads and published files for the dedicated reconstruction machine. |
| `workspace/sandbox/` | Working files for the original terminal sandbox. |
| `workspace/.cad-output/` | Local output files from CAD operations. |

The [package guide](../packages/views3d/README.md) traces a reconstruction through the code. The [benchmark report](../packages/views3d/BENCHMARK_REPORT.md) shows the recorded outputs.
