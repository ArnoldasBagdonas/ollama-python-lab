"""Run comparable CPU/GPU benchmarks of small tool-using Ollama agents."""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
import json
import os
from pathlib import Path
import threading
import time
from typing import Any
from zoneinfo import ZoneInfo

import psutil

from adapter import AgentLimitError, OllamaAdapter
from report import host_capabilities, render_full
from tasks import create_cases


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmark" / "results"
LOCAL_RESULTS = RESULTS.with_name("results-local")
GIB = 1024**3
MIB = 1024**2


def choose_model(case_name: str, mode: str, results_dir: Path | None = None) -> str:
    """Use the fastest passing tool-capable model in the newest relevant run."""
    directories = (results_dir,) if results_dir is not None else (RESULTS, LOCAL_RESULTS)
    reports = (path for directory in directories for path in directory.glob("*/results.json"))
    for path in sorted(reports, key=lambda report: report.parent.name, reverse=True):
        rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
        passed = [
            row for row in rows
            if row.get("case") == case_name and row.get("mode") == mode
            and row.get("test") == "passed" and row.get("status") == "ok"
            and row.get("tools_supported") is True
        ]
        if passed:
            return min(passed, key=lambda row: row["latency_s"])["model"]
    raise ValueError(f"no passing tool-capable {mode} benchmark for {case_name}")


class MemorySampler:
    """Sample host RAM and swap across warmup and each case."""

    def __init__(self, interval: float = 0.2) -> None:
        self.interval = interval
        self.samples: list[dict[str, float]] = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._sample_loop, daemon=True)

    def _add(self) -> int:
        memory = psutil.virtual_memory()
        swap = psutil.swap_memory()
        sample = {
            "ram_used": memory.total - memory.available,
            "ram_available": memory.available,
            "swap_used": swap.used,
            "swap_in": swap.sin,
            "swap_out": swap.sout,
        }
        with self._lock:
            self.samples.append(sample)
            return len(self.samples) - 1

    def _sample_loop(self) -> None:
        while not self._stop.wait(self.interval):
            self._add()

    def start(self) -> None:
        self._add()
        self._thread.start()

    def mark(self) -> int:
        return self._add()

    def summary_since(self, index: int) -> dict[str, float]:
        self._add()
        with self._lock:
            values = self.samples[index:].copy()
        first, last = values[0], values[-1]
        return {
            "host_ram_used_start_gib": round(first["ram_used"] / GIB, 3),
            "host_ram_used_peak_gib": round(max(item["ram_used"] for item in values) / GIB, 3),
            "host_ram_available_min_gib": round(min(item["ram_available"] for item in values) / GIB, 3),
            "host_swap_used_start_gib": round(first["swap_used"] / GIB, 3),
            "host_swap_used_peak_gib": round(max(item["swap_used"] for item in values) / GIB, 3),
            "host_swap_in_mib": round((last["swap_in"] - first["swap_in"]) / MIB, 3),
            "host_swap_out_mib": round((last["swap_out"] - first["swap_out"]) / MIB, 3),
        }

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2)


def report_now() -> datetime:
    return datetime.now(ZoneInfo(os.getenv("BENCHMARK_TIMEZONE", "Europe/Vilnius")))


def load_config(models: list[str] | None = None, names: list[str] | None = None) -> tuple[list[str], list[dict[str, Any]]]:
    config = json.loads((ROOT / "benchmark" / "config.json").read_text(encoding="utf-8"))
    return models or config["models"], create_cases(names)


def one_run(
    agent: OllamaAdapter,
    model: str,
    mode: str,
    cases: list[dict[str, Any]],
    context: int,
    num_predict: int,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        agent.unload_loaded_models()
    except Exception as exc:
        return [{"model": model, "mode": mode, "case": case["name"], "category": case["category"], "context": context, "status": "error", "test": "NA", "details": f"could not isolate model run: {exc}"} for case in cases]
    sampler = MemorySampler()
    sampler.start()
    session_start = 0
    try:
        started = time.perf_counter()
        warmup = agent.warmup(model, mode=mode, context=context)
        warmup_wall = time.perf_counter() - started
        placement = agent.placement(model)
        model_bytes = int(placement.size or 0) if placement else 0
        gpu_bytes = int(placement.size_vram or 0) if placement else 0
        model_details = placement.details if placement else None
        gpu_percent = round(100 * gpu_bytes / model_bytes, 1) if model_bytes else None
        print(f"[warmup] {model} {mode}: {warmup_wall:.2f}s, GPU placement {gpu_percent}%", flush=True)
        for case in cases:
            case_start = sampler.mark()
            started = time.perf_counter()
            row: dict[str, Any] = {
                "model": model,
                "mode": mode,
                "case": case["name"],
                "category": case["category"],
                "context": context,
                "num_predict": num_predict,
                "think": agent.think,
                "warmup_s": round(warmup_wall, 3),
                "warmup_load_s": round((warmup.load_duration or 0) / 1e9, 3),
                "model_size_gib": round(model_bytes / GIB, 3),
                "model_gpu_gib": round(gpu_bytes / GIB, 3),
                "model_digest": placement.digest if placement else None,
                "quantization": model_details.quantization_level if model_details else None,
                "gpu_placement_percent": gpu_percent,
                "tools_supported": agent.supports_tools(model),
            }
            try:
                result = agent.run(model, case, mode=mode, context=context, num_predict=num_predict)
                row["status"] = "ok"
                row["answer"] = result["answer"]
                row["tool_calls"] = result["tool_calls"]
                row["tool_trace"] = result["tool_trace"]
                row.update(case["observe"](result["answer"]).as_row())
                raw = result["metrics"]
                row.update({
                    "ollama_total_s": round(raw["total_duration"] / 1e9, 3),
                    "ollama_load_s": round(raw["load_duration"] / 1e9, 3),
                    "prompt_tokens": raw["prompt_eval_count"],
                    "prompt_s": round(raw["prompt_eval_duration"] / 1e9, 3),
                    "generated_tokens": raw["eval_count"],
                    "generation_s": round(raw["eval_duration"] / 1e9, 3),
                    "tokens_per_s": round(raw["eval_count"] * 1e9 / raw["eval_duration"], 2) if raw["eval_duration"] else None,
                })
            except AgentLimitError as exc:
                row.update({"status": "incomplete", "test": "failed", "details": str(exc), "answer": "", "tool_calls": len(exc.trace), "tool_trace": exc.trace})
            except Exception as exc:
                row.update({"status": "error", "test": "NA", "details": str(exc), "answer": "", "tool_calls": 0})
            row["latency_s"] = round(time.perf_counter() - started, 3)
            row.update(sampler.summary_since(case_start))
            rows.append(row)
            print(f"[case] {model} {mode} {case['name']}: {row['status']} / {row['test']} / {row['latency_s']}s", flush=True)
        session_metrics = sampler.summary_since(session_start)
        for row in rows:
            row["session_host_ram_peak_gib"] = session_metrics["host_ram_used_peak_gib"]
            row["session_host_swap_peak_gib"] = session_metrics["host_swap_used_peak_gib"]
            row["session_host_ram_delta_gib"] = round(session_metrics["host_ram_used_peak_gib"] - session_metrics["host_ram_used_start_gib"], 3)
    except Exception as exc:
        for case in cases:
            rows.append({"model": model, "mode": mode, "case": case["name"], "category": case["category"], "context": context, "status": "error", "test": "NA", "details": str(exc)})
        print(f"[error] {model} {mode}: {exc}", flush=True)
    finally:
        sampler.stop()
        try:
            agent.unload(model)
        except Exception as exc:
            print(f"[cleanup] could not unload {model}: {exc}", flush=True)
    return rows


def write_reports(
    rows: list[dict[str, Any]], output: Path, models: list[str],
    cases: list[dict[str, Any]], meta: dict[str, Any], full_run: bool,
) -> None:
    output.mkdir(parents=True, exist_ok=True)
    (output / "results.json").write_text(json.dumps({"scope": "full" if full_run else "scoped", "mode": meta["mode"], "metadata": meta, "rows": rows}, indent=2), encoding="utf-8")
    fields = [
        "model", "mode", "case", "category", "status", "test", "details", "observations", "latency_s",
        "tokens_per_s", "generated_tokens", "prompt_tokens", "tool_calls", "tools_supported", "context", "think",
        "gpu_placement_percent", "model_size_gib", "model_gpu_gib", "model_digest", "quantization", "warmup_s", "warmup_load_s",
        "ollama_total_s", "ollama_load_s", "prompt_s", "generation_s",
        "host_ram_used_start_gib", "host_ram_used_peak_gib", "host_ram_available_min_gib",
        "host_swap_used_start_gib", "host_swap_used_peak_gib", "host_swap_in_mib", "host_swap_out_mib",
        "session_host_ram_peak_gib", "session_host_swap_peak_gib", "session_host_ram_delta_gib",
    ]
    with (output / "results.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    report = render_full(rows, models, cases, meta, title="Complete Ollama model benchmark" if full_run else "Scoped Ollama benchmark")
    (output / "report.md").write_text(report, encoding="utf-8")
    print(f"[report] {output / 'report.md'}", flush=True)
    if full_run:
        aggregate = ROOT / "benchmark" / "RESULTS.md"
        aggregate.write_text(report, encoding="utf-8")
        print(f"[tracked report] {aggregate}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("cpu", "gpu", "both"), default="cpu")
    parser.add_argument("--model", action="append", help="Run only this model; repeat for multiple models")
    parser.add_argument("--case", action="append", help="Run only this case; repeat for multiple cases")
    parser.add_argument("--context", type=int, default=int(os.getenv("BENCHMARK_NUM_CTX", "32768")))
    parser.add_argument("--num-predict", type=int, default=int(os.getenv("BENCHMARK_NUM_PREDICT", "256")))
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--think", action="store_true", help="Enable model thinking; off by default for comparable output limits")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.context < 1 or args.num_predict < 1:
        parser.error("context and num-predict must be positive")
    try:
        models, cases = load_config(args.model, args.case)
    except ValueError as exc:
        parser.error(str(exc))
    full_run = not (args.model or args.case)
    output = args.output or RESULTS / report_now().strftime("%Y%m%d-%H%M%S-%f")
    try:
        output.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        if args.output is not None:
            raise
        output = LOCAL_RESULTS / output.name
        output.mkdir(parents=True, exist_ok=True)
        print(f"[report] {RESULTS} is read-only for this user. Writing to {output}.", flush=True)
    agent = OllamaAdapter(timeout=args.timeout, think=args.think)
    started_at = report_now().isoformat(timespec="seconds")
    try:
        ollama_version = agent.version()
    except Exception:
        ollama_version = "unavailable"
    host = host_capabilities()
    modes = ("cpu", "gpu") if args.mode == "both" else (args.mode,)
    rows: list[dict[str, Any]] = []
    for model in models:
        try:
            agent.ensure_model(model)
        except Exception as exc:
            print(f"[error] cannot prepare {model}: {exc}", flush=True)
            rows.extend({"model": model, "mode": mode, "case": case["name"], "status": "error", "test": "NA", "details": str(exc)} for mode in modes for case in cases)
            continue
        for mode in modes:
            rows.extend(one_run(agent, model, mode, cases, args.context, args.num_predict))
    meta = {
        "started_at": started_at,
        "finished_at": report_now().isoformat(timespec="seconds"),
        "host": host,
        "ollama_version": ollama_version,
        "context": args.context,
        "num_predict": args.num_predict,
        "think": args.think,
        "mode": args.mode,
    }
    write_reports(rows, output, models, cases, meta, full_run)
    return int(any(row["status"] == "error" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
