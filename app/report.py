"""Render the model table and host facts as a reviewable Markdown report."""

from __future__ import annotations

from pathlib import Path
import platform
import re
import shlex
import statistics
import subprocess
from typing import Any

import psutil


GIB = 1024**3


def gpu_names_from_lspci(output: str) -> list[str]:
    """Extract display devices from lspci's machine-readable output."""
    names: list[str] = []
    for line in output.splitlines():
        try:
            parts = shlex.split(line)
        except ValueError:
            continue
        if len(parts) < 4:
            continue
        device_class = parts[1].lower()
        if any(term in device_class for term in ("display controller", "vga compatible controller", "3d controller")):
            names.append(f"{parts[2]} {parts[3]} ({parts[0]})")
    return names


def _gpu_from_sysfs() -> list[str]:
    names: list[str] = []
    for card in sorted(Path("/sys/class/drm").glob("card[0-9]*")):
        if not re.fullmatch(r"card\d+", card.name):
            continue
        device = card / "device"
        try:
            vendor = (device / "vendor").read_text(encoding="ascii").strip()
            identifier = (device / "device").read_text(encoding="ascii").strip()
        except OSError:
            continue
        names.append(f"PCI {vendor.removeprefix('0x')}:{identifier.removeprefix('0x')} ({card.name})")
    return names


def host_capabilities() -> dict[str, str]:
    """Collect host-visible hardware facts from Linux without guessing a SKU."""
    cpu_lines = Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines()
    cpu_name = next((line.split(":", 1)[1].strip() for line in cpu_lines if line.startswith("model name")), "unavailable")
    logical_cpus = sum(line.split(":", 1)[0].strip() == "processor" for line in cpu_lines if ":" in line)
    try:
        process = subprocess.run(["lspci", "-mm"], capture_output=True, text=True, timeout=5, check=False)
        gpus = gpu_names_from_lspci(process.stdout) if process.returncode == 0 else []
    except (OSError, subprocess.TimeoutExpired):
        gpus = []
    if not gpus:
        gpus = _gpu_from_sysfs()
    ram = psutil.virtual_memory().total
    return {
        "cpu": cpu_name,
        "logical_cpus": str(logical_cpus),
        "ram": f"{ram / GIB:.1f} GiB ({ram / 1e9:.1f} GB)",
        "gpu": "; ".join(gpus) if gpus else "unavailable",
        "kernel": platform.release(),
        "swap": f"{psutil.swap_memory().total / GIB:.1f} GiB",
    }


def _cell(value: Any) -> str:
    if value is None or value == "":
        return "—"
    return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _table(headers: list[str], rows: list[list[Any]]) -> list[str]:
    return [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
        *("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows),
    ]


def _header(title: str, meta: dict[str, Any]) -> list[str]:
    hardware = meta["host"]
    lines = [f"# {title}", "", f"Generated: {meta['finished_at']}", "", "## Host and run configuration", ""]
    lines.extend(_table(["Item", "Value"], [
        ["CPU", hardware["cpu"]],
        ["Logical CPU threads", hardware["logical_cpus"]],
        ["RAM reported by Linux", hardware["ram"]],
        ["GPU", hardware["gpu"]],
        ["Host kernel", hardware["kernel"]],
        ["Swap configured", hardware["swap"]],
        ["Ollama version", meta["ollama_version"]],
        ["Context window", f"{meta['context']:,} tokens"],
        ["Maximum generated tokens", meta["num_predict"]],
        ["Temperature / seed / thinking", f"0 / 42 / {str(meta['think']).lower()}"],
        ["Execution mode", meta["mode"]],
    ]))
    lines.extend(["", "The initial warmup is excluded from case latency; any later load during a case remains included. GPU placement is the model's resident memory share, not live GPU utilization. RAM and swap are host-wide measurements.", ""])
    return lines


def _summary_for(rows: list[dict[str, Any]]) -> dict[str, Any]:
    successful = [row for row in rows if row.get("status") == "ok"]
    graded = [row for row in rows if row.get("test") in ("passed", "failed")]
    latencies = [row["latency_s"] for row in successful if row.get("latency_s") is not None]
    median_latency = statistics.median(latencies) if latencies else None
    rates = [row["tokens_per_s"] for row in successful if row.get("tokens_per_s") is not None]
    first = next((row for row in rows if row.get("model_size_gib") is not None), {})
    return {
        "state": "error" if any(row.get("status") == "error" for row in rows) else "incomplete" if any(row.get("status") == "incomplete" for row in rows) else "complete",
        "tests": f"{sum(row.get('test') == 'passed' for row in graded)}/{len(graded)}",
        "median_latency": round(median_latency, 2) if median_latency is not None else None,
        "median_tps": round(statistics.median(rates), 2) if rates else None,
        "gpu_percent": first.get("gpu_placement_percent"),
        "quantization": first.get("quantization"),
        "peak_ram": max((row["session_host_ram_peak_gib"] for row in rows if row.get("session_host_ram_peak_gib") is not None), default=None),
        "peak_swap": max((row["session_host_swap_peak_gib"] for row in rows if row.get("session_host_swap_peak_gib") is not None), default=None),
    }


def render_full(rows: list[dict[str, Any]], models: list[str], cases: list[dict[str, Any]], meta: dict[str, Any], *, title: str = "Complete Ollama model benchmark") -> str:
    """Render every selected model and case, including failed runs."""
    modes = ("cpu", "gpu") if meta["mode"] == "both" else (meta["mode"],)
    by_key = {(row["model"], row["mode"], row["case"]): row for row in rows}
    lines = _header(title, meta)
    lines.extend(["## Model results", ""])
    summary_rows = []
    for model in models:
        for mode in modes:
            selected = [by_key.get((model, mode, case["name"]), {"status": "error", "test": "NA"}) for case in cases]
            summary = _summary_for(selected)
            summary_rows.append([
                model, mode, summary["quantization"], summary["state"], summary["tests"],
                summary["median_latency"], summary["median_tps"], summary["gpu_percent"],
                summary["peak_ram"], summary["peak_swap"],
            ])
    lines.extend(_table(
        ["Model", "Mode", "Quantization", "Run", "Passed/graded", "Median latency s", "Median tokens/s", "GPU %", "Peak host RAM GiB", "Peak host swap GiB"],
        summary_rows,
    ))
    lines.extend(["", "`Passed/graded` excludes cases without an automatic grader. Medians summarize cases with successful API responses; the task table below retains each result.", ""])
    provenance = []
    for model in models:
        row = next((item for item in rows if item["model"] == model and item.get("model_digest")), {})
        provenance.append([model, row.get("model_digest")])
    lines.extend(["## Model versions", ""])
    lines.extend(_table(["Model tag", "Ollama digest"], provenance))
    lines.append("")
    if meta["mode"] == "both":
        speedups = []
        for model in models:
            ratios = []
            for case in cases:
                cpu = by_key.get((model, "cpu", case["name"]), {})
                gpu = by_key.get((model, "gpu", case["name"]), {})
                if cpu.get("tokens_per_s") and gpu.get("tokens_per_s"):
                    ratios.append(gpu["tokens_per_s"] / cpu["tokens_per_s"])
            speedups.append([model, f"{statistics.median(ratios):.2f}×" if ratios else None])
        lines.extend(["## GPU generation speedup", ""])
        lines.extend(_table(["Model", "Median GPU/CPU tokens per second"], speedups))
        lines.append("")
    lines.extend(["## Task results", ""])
    task_rows = []
    for model in models:
        for mode in modes:
            for case in cases:
                row = by_key.get((model, mode, case["name"]), {})
                task_rows.append([model, mode, case["name"], row.get("status", "missing"), row.get("test"), str(row.get("details", ""))[:120], row.get("latency_s"), row.get("tokens_per_s"), row.get("tool_calls")])
    lines.extend(_table(["Model", "Mode", "Case", "Run", "Test", "Observation", "Latency s", "Tokens/s", "Tool calls"], task_rows))
    problems = [row for row in rows if row.get("status") != "ok"]
    if problems:
        lines.extend(["", "## Incomplete runs and errors", ""])
        lines.extend(_table(["Model", "Mode", "Case", "Reason"], [[row.get("model"), row.get("mode"), row.get("case"), str(row.get("details", ""))[:180]] for row in problems]))
    lines.extend(["", "Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.", ""])
    return "\n".join(lines)
