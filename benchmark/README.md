# Benchmark configuration and output

The root [README.md](../README.md) gives the devcontainer workflow. This page describes what the benchmark runs and how to extend it.

## Models and execution modes

[config.json](config.json) holds the model list. The case factory in [app/tasks/__init__.py](../app/tasks/__init__.py) loads one Python file per task. `make benchmark` runs every model and case. To inspect a smaller scope, pass repeated `--model` and `--case` options through `ARGS`, for example `make benchmark MODE=both ARGS="--model gemma3:270m-it-qat --case reasoning_discount"`. A scoped run writes only local files; the full run updates [RESULTS.md](RESULTS.md).

The [Ollama adapter](../app/adapter.py) checks installed tags, pulls missing models, runs the bounded tool loop, and extracts Ollama timing and placement data. `MODE=cpu` sends `num_gpu=0`; `MODE=gpu` lets Ollama offload layers; `MODE=both` runs each model serially in both modes. The adapter unloads cached running models before each mode to keep the memory baseline clearer without deleting model files.

Set `BENCHMARK_NUM_CTX` to change the context window and `BENCHMARK_NUM_PREDICT` to change the generation cap. The defaults are 32,768 and 256. Temperature is 0, the seed is 42, and thinking is off unless `--think` is passed to `app/benchmark.py`. Keep settings identical when comparing modes.

## Tasks and grading

Each task defines a prompt, an `ask(model, **chat_options)` function that calls Ollama, and an `observe(answer)` function that grades the answer. For a complete example, open [reasoning_discount.py](../app/tasks/reasoning_discount.py).

Run one task from the devcontainer using an installed model:

```sh
OLLAMA_HOST=http://ollama:11434 OLLAMA_MODEL=llama3.2:3b python -m app.tasks.reasoning_discount
```

The standalone entry point reads `OLLAMA_MODEL` and prints the answer and grade. During a benchmark the runner passes each selected model to the same function. An optional keyword-only `chat` argument lets the adapter use its configured client, add shared system instructions, and retain the conversation for tool replies. Reasoning tasks can use the calculator and programming tasks can ask to check a candidate function.

In the [palindrome task](../app/tasks/programming_palindrome.py), `check_python(source)` runs the candidate code against the four examples in `TESTS`. The agent offers this function to models that support tools, executes it when requested, and sends the result back to the model. The standalone command calls it through `observe()` after the answer arrives.

To add a task, copy the closest example and register its module name and category in [the factory](../app/tasks/__init__.py). The observer returns a test status (`passed`, `failed`, or `NA`), a short explanation, and any facts needed to understand the grade.

| Task | What to edit |
|---|---|
| Reasoning | Add the numeric fields the answer should contain to `EXPECTED`. |
| Programming | Set `FUNCTION` and add argument lists and expected return values to `TESTS`. The tool and final grader use these same tests. |
| Instruction following | Edit the bullet count, word limits, and forbidden words in `RULES`. |
| Manual review | Use `ungraded` to record `NA` and the answer length. |

Run `make check` to check changes locally. Model-generated Python runs in a temporary child process with resource limits.

## Reports and metrics

- Every run writes an ignored `benchmark/results/<timestamp>/report.md`, `results.json`, and `results.csv` with answers, observation facts, failure details, warmup, token counts, and resource samples. The Markdown file is useful for debugging a scoped run.
- `make benchmark` without model or case overrides also writes the **complete model table** to [RESULTS.md](RESULTS.md). It includes every configured model and task, even if a model pull or case fails.

The report separates API/run state (`ok`, `incomplete`, `error`) from answer grading (`passed`, `failed`, `NA`). The initial warmup is excluded from case latency. The [official Ollama Python client](https://github.com/ollama/ollama-python) supplies prompt and generation durations and token counts; [psutil](https://psutil.readthedocs.io/stable/#memory) samples host RAM, swap occupancy, and swap-in/out while each case runs. These host-wide values can be affected by other applications. `GPU %` is Ollama's model-memory placement, not GPU compute utilization.

The timing and token fields come from Ollama's [chat response](https://docs.ollama.com/api/chat). The loaded model size and GPU-resident size come from its [running-model endpoint](https://docs.ollama.com/api/ps).

The tracked report records Linux-visible RAM rather than guessing the RAM modules' advertised capacity. It identifies the GPU through `lspci` after the devcontainer rebuild, with a PCI ID fallback if the device name cannot be resolved.
