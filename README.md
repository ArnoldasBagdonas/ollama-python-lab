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
