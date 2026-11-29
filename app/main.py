"""A small agent example: run one graded task with a local Ollama model."""

import os
import sys

from adapter import OllamaAdapter
from benchmark import RESULTS, choose_model
from tasks import create_cases


name = sys.argv[1] if len(sys.argv) > 1 else "reasoning_discount"
mode = os.getenv("MODE", "gpu")
try:
    case = create_cases([name])[0]
except ValueError as exc:
    raise SystemExit(str(exc)) from exc

try:
    model = os.getenv("OLLAMA_MODEL") or choose_model(name, mode, RESULTS)
except ValueError:
    model = "llama3.2:3b"

adapter = OllamaAdapter()
adapter.ensure_model(model)
try:
    result = adapter.run(model, case, mode=mode, context=int(os.getenv("BENCHMARK_NUM_CTX", "32768")), num_predict=256)
    observation = case["observe"](result["answer"])
    print(f"Model: {model} | tool calls: {result['tool_calls']}")
    print(result["answer"])
    print(f"Observation: {observation.as_row()}")
finally:
    adapter.unload(model)
