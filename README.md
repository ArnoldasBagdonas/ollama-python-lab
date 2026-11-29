# Ollama Python Lab

Start with a small Python agent in [app/main.py](app/main.py), then benchmark local Ollama models with one command. The benchmark checks reasoning and generated code, compares CPU and GPU execution, and records host RAM and swap use. A complete run writes a model table to [benchmark/RESULTS.md](benchmark/RESULTS.md).

## Workflow

1. **Start Docker on the host.** This setup uses native Docker Engine on Linux and passes `/dev/dri` and `/dev/kfd` to the Ollama service. Confirm that `docker version` shows a **Server** section.

   If it shows only **Client** and reports that `/var/run/docker.sock` is missing, fix the host connection before rebuilding. Stop Docker Desktop if it is installed, start native Docker Engine, select its default context, and check again:

   ```sh
   systemctl --user stop docker-desktop
   sudo systemctl enable --now docker
   docker context use default
   docker version
   ```

   Skip the first command if Docker Desktop is not installed. The final command must show both **Client** and **Server**.

2. **Rebuild the devcontainer.** Open this repository in VS Code and run **Dev Containers: Rebuild and Reopen in Container**. If VS Code returns to the host window, run **Dev Containers: Reopen in Container**. The rebuild installs Python dependencies and `lspci`, which the benchmark uses to identify the GPU. See the [VS Code devcontainer guide](https://code.visualstudio.com/docs/devcontainers/create-dev-container) for these commands.
3. **Try the agent.** In the devcontainer terminal at `/workspace`, run `python app/main.py`. It selects a passing model from a recent benchmark when possible, otherwise starts with `llama3.2:3b`, downloads it if needed, and solves one graded reasoning task.
4. **Debug with one benchmark command.** Run `make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"` to compare CPU and GPU on one small model and case. The run prints the path to a local Markdown report and JSON/CSV data under Git-ignored `benchmark/results/`.
5. **Run the complete benchmark.** Run `make benchmark` without overrides. It downloads missing models, runs every configured case on the GPU path, and updates [benchmark/RESULTS.md](benchmark/RESULTS.md) with the complete model table and host details. Read that report to compare models and task outcomes.

The Ollama model volume persists across devcontainer rebuilds. Pulling an installed model is skipped.

## Benchmark settings

| Setting | Where to change it | Default |
|---|---|---|
| Models | [benchmark/config.json](benchmark/config.json) | Nine models |
| Prompts and observations | [app/tasks](app/tasks) | Seven cases, one Python file each |
| Debug scope | Repeat `--model` and `--case` inside `ARGS` | All models and cases |
| CPU/GPU mode | `MODE=cpu`, `MODE=gpu`, or `MODE=both` | GPU |
| Context window | `BENCHMARK_NUM_CTX` | 32,768 tokens |
| Maximum generated tokens | `BENCHMARK_NUM_PREDICT` | 256 tokens per model response |
| Thinking | `--think` with `app/benchmark.py` | Off |
| Report timezone | `BENCHMARK_TIMEZONE` | `Europe/Vilnius` |

Examples, each on one line:

```sh
make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --model qwen2.5:0.5b-instruct --case reasoning_discount"
make benchmark MODE=both
BENCHMARK_NUM_CTX=65536 make benchmark
BENCHMARK_NUM_PREDICT=512 make benchmark
```

`make benchmark` writes the tracked report only when you omit model and case overrides. A scoped run keeps its report local. A full CPU/GPU run can take a long time for the largest models. See [benchmark/README.md](benchmark/README.md) for case formats, grading, and measurement details.

## Read the results

`benchmark/RESULTS.md` records the host CPU, GPU, Linux-visible RAM, kernel, swap, Ollama version, and run settings. It has a summary row for every configured model and mode, followed by every task result. CPU/GPU runs also show generation-speed comparisons. Host RAM and swap include other processes and the integrated GPU's shared memory; GPU placement describes loaded model memory, not live utilization.

`passed` and `failed` refer to each prompt's answer check. `NA` means the case needs manual review or a run error prevented grading. The task table shows the observation detail; local JSON/CSV also records structured facts such as expected and actual values or failed code tests. An API response can succeed while its answer fails a check. Warmup loads the model before timing each case; loading time remains in the local JSON/CSV files.

## Run a task on its own

Each task is a runnable Python module. From the devcontainer workspace, choose an installed model and run the discount example. It prints the model’s answer and the observation, including the expected and actual total.

```sh
OLLAMA_HOST=http://ollama:11434 OLLAMA_MODEL=llama3.2:3b python -m app.tasks.reasoning_discount
```

Open [reasoning_discount.py](app/tasks/reasoning_discount.py) to see the prompt, the `chat(model=model, ...)` call, and the answer check. Change `OLLAMA_MODEL` to try the same prompt with another model. The standalone command sends one user message. For model downloads, tool calls, and a CPU/GPU comparison, use `make benchmark`.

## Extend the agent example

The small example reuses the benchmark's [Ollama adapter](app/adapter.py), prompt factory, calculator or Python checker, and task observations. Choose another task or model with one-line commands:

```sh
python app/main.py programming_top_k
OLLAMA_MODEL=qwen3.5:35b python app/main.py reasoning_discount
MODE=cpu python app/main.py reasoning_discount
```

The benchmark calls each task’s `ask(model, **chat_options)` with the selected model and settings, then grades the answer with the same `observe(answer)` used by the standalone example. To add a task, copy a task file and register its module name and category in [the task factory](app/tasks/__init__.py). Generated code runs with time and memory limits in a child process, which is not a hardened security sandbox.

The AMD NPU is outside this Ollama benchmark. The [Ollama NPU support request](https://github.com/ollama/ollama/issues/5186) remains open.
