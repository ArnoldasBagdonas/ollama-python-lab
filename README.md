# Ollama Python Lab

Start with a small Python agent in [app/main.py](app/main.py), then benchmark local Ollama models. The default CPU devcontainer runs on Linux and Windows. The benchmark checks reasoning and generated code, records RAM and swap visible to the workspace, and writes a model table to [benchmark/RESULTS.md](benchmark/RESULTS.md) after a complete run.

## Workflow

1. **Start Docker on the host.** Use Docker Engine or Docker Desktop on Linux, or Docker Desktop in Linux container mode on Windows. Check that `docker version` shows both **Client** and **Server**.
2. **Rebuild the devcontainer.** Open this repository in VS Code with the Dev Containers extension, run **Dev Containers: Rebuild and Reopen in Container**, and select **Portable CPU only**. The rebuild installs the Python dependencies and starts Ollama. See the [VS Code devcontainer guide](https://code.visualstudio.com/docs/devcontainers/create-dev-container) for setup details.
3. **Try the agent.** In the devcontainer terminal at `/workspace`, run `python app/main.py`. It selects a passing model from a recent benchmark when possible, otherwise starts with `llama3.2:3b`, downloads it if needed, and solves one graded reasoning task.
4. **Try one benchmark case.** Run `make benchmark ARGS="--model gemma3:270m-it-qat --case reasoning_discount"` in the same terminal. The run prints the path to a local Markdown report and JSON/CSV data under Git-ignored `benchmark/results/`.
5. **Run the complete benchmark.** Run `make benchmark` without overrides. It downloads missing models, runs every configured case on the CPU, and updates [benchmark/RESULTS.md](benchmark/RESULTS.md) with the complete model table and host details.

The Ollama model volume persists across devcontainer rebuilds. Pulling an installed model is skipped.

## GPU devcontainers

Run **Dev Containers: Reopen in Container** and select the option for your host. If you're already in a devcontainer, use **Dev Containers: Switch Container**.

- **Windows AMD GPU (WSL2)** uses Docker Desktop's WSL 2 backend and a compatible AMD Windows driver. The Ollama image bundles ROCm and the AMD ROCDXG bridge. Docker passes in the WSL GPU device and DXCore library. [AMD's ROCDXG container guide](https://github.com/ROCm/librocdxg#using-rocdxg-in-docker-containers)
- **Linux AMD GPU (Ubuntu)** uses native Docker Engine with the Compose plugin and the AMD driver on the host. Check that `/dev/kfd` and a `/dev/dri/renderD*` device exist on Ubuntu. The Ollama service receives those devices and uses the Vulkan backend bundled in the image. [Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/) · [Ollama Vulkan setup](https://docs.ollama.com/docker#vulkan-support)

Run one small model in both modes from the devcontainer terminal:

```sh
make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"
```

The report should show zero GPU placement in the CPU run and nonzero placement in the GPU run. Each GPU devcontainer has its own persistent model volume. The workspace reaches Ollama at `http://ollama:11434`.

## Benchmark settings

| Setting | Where to change it | Default |
|---|---|---|
| Models | [benchmark/config.json](benchmark/config.json) | Nine models |
| Prompts and observations | [app/tasks](app/tasks) | Seven cases, one Python file each |
| Debug scope | Repeat `--model` and `--case` inside `ARGS` | All models and cases |
| Context window | `BENCHMARK_NUM_CTX` | 32,768 tokens |
| Maximum generated tokens | `BENCHMARK_NUM_PREDICT` | 256 tokens per model response |
| Thinking | `--think` with `app/benchmark.py` | Off |
| Report timezone | `BENCHMARK_TIMEZONE` | `Europe/Vilnius` |

Examples, each on one line:

```sh
make benchmark ARGS="--model gemma3:270m-it-qat --model qwen2.5:0.5b-instruct --case reasoning_discount"
BENCHMARK_NUM_CTX=65536 make benchmark
BENCHMARK_NUM_PREDICT=512 make benchmark
```

`make benchmark` writes the tracked report only when you omit model and case overrides. A scoped run keeps its report local. The largest models can take a long time on CPU and need enough memory and disk space to load. See [benchmark/README.md](benchmark/README.md) for case formats, grading, and measurement details.

## Read the results

`benchmark/RESULTS.md` records the hardware and memory visible to the workspace, the Linux kernel, the Ollama version, and the run settings. It has a summary row for each model, followed by the task results. On Docker Desktop, the workspace sees the Docker VM's Linux kernel, RAM, and swap.

`passed` and `failed` refer to each prompt's answer check. `NA` means the case needs manual review or a run error prevented grading. The task table shows the observation detail; local JSON/CSV also records structured facts such as expected and actual values or failed code tests. An API response can succeed while its answer fails a check. Warmup loads the model before timing each case; loading time remains in the local JSON/CSV files.

## Run a task on its own

Each task is a runnable Python module. From the devcontainer workspace, choose an installed model and run the discount example. It prints the model’s answer and the observation, including the expected and actual total.

```sh
OLLAMA_HOST=http://ollama:11434 OLLAMA_MODEL=llama3.2:3b python -m app.tasks.reasoning_discount
```

Open [reasoning_discount.py](app/tasks/reasoning_discount.py) to see the prompt, the `chat(model=model, ...)` call, and the answer check. Change `OLLAMA_MODEL` to try the same prompt with another model. The standalone command sends one user message. For model downloads and tool calls, use `make benchmark`.

## Extend the agent example

The small example reuses the benchmark's [Ollama adapter](app/adapter.py), prompt factory, calculator or Python checker, and task observations. Choose another task or model with one-line commands:

```sh
python app/main.py programming_top_k
OLLAMA_MODEL=qwen3.5:35b python app/main.py reasoning_discount
```

The benchmark calls each task’s `ask(model, **chat_options)` with the selected model and settings, then grades the answer with the same `observe(answer)` used by the standalone example. To add a task, copy a task file and register its module name and category in [the task factory](app/tasks/__init__.py). Generated code runs with time and memory limits in a child process, which is not a hardened security sandbox.
