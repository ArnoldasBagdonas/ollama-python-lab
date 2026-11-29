"""Observation types and safe checks shared by prompt modules."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
from typing import Any, Literal


_PYTHON_RUNNER = r'''
import contextlib
import json
import os
import sys

payload = json.load(sys.stdin)
namespace = {}
try:
    with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink):
        exec(compile(payload["source"], "<model-output>", "exec"), namespace)
        function = namespace[payload["function"]]
        failures = []
        for index, item in enumerate(payload["tests"], 1):
            try:
                actual = function(*item["args"])
                if actual != item["expected"]:
                    failures.append(f"case {index}: expected {item['expected']!r}, got {actual!r}")
            except Exception as exc:
                failures.append(f"case {index}: {type(exc).__name__}: {exc}")
    print(json.dumps({"passed": not failures, "details": "; ".join(failures) or "all cases passed", "failures": failures}))
except Exception as exc:
    print(json.dumps({"passed": False, "details": f"{type(exc).__name__}: {exc}"}))
'''


def calculate(expression: str) -> str:
    """Evaluate only basic arithmetic; never use eval on model arguments."""
    if len(expression) > 120:
        raise ValueError("expression is too long")
    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > 50:
        raise ValueError("expression is too complex")

    def visit(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = float(node.value)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = visit(node.operand)
            value = operand if isinstance(node.op, ast.UAdd) else -operand
        elif isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Add):
                value = left + right
            elif isinstance(node.op, ast.Sub):
                value = left - right
            elif isinstance(node.op, ast.Mult):
                value = left * right
            else:
                value = left / right
        else:
            raise ValueError("only +, -, *, / and parentheses are supported")
        if not -1e15 <= value <= 1e15:
            raise ValueError("result is outside the supported range")
        return value

    return format(visit(tree.body), ".12g")


def extract_code(answer: str) -> str:
    match = re.search(r"```(?:python)?\s*\n(.*?)```", answer, re.IGNORECASE | re.DOTALL)
    return (match.group(1) if match else answer).strip()


def _limit_child() -> None:
    resource.setrlimit(resource.RLIMIT_CPU, (4, 4))
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024**2, 384 * 1024**2))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024**2, 1024**2))


def run_python_tests(source: str, function: str, tests: list[dict[str, Any]]) -> dict[str, Any]:
    """Run fixed cases in a temporary, resource-limited child process.

    This limits accidental hangs and resource use; it is not a security sandbox.
    """
    source = extract_code(source)
    if len(source) > 20_000:
        return {"passed": False, "details": "source exceeds 20,000 characters"}
    payload = {"source": source, "function": function, "tests": tests}
    try:
        with tempfile.TemporaryDirectory(prefix="ollama-code-check-") as directory:
            completed = subprocess.run(
                [sys.executable, "-I", "-S", "-c", _PYTHON_RUNNER],
                input=json.dumps(payload),
                text=True,
                capture_output=True,
                timeout=6,
                cwd=directory,
                env={"PATH": os.environ.get("PATH", "")},
                preexec_fn=_limit_child,
                check=False,
            )
    except subprocess.TimeoutExpired:
        return {"passed": False, "details": "code timed out"}
    if completed.returncode != 0:
        return {"passed": False, "details": f"code process exited {completed.returncode}: {completed.stderr[-300:]}"}
    try:
        result = json.loads(completed.stdout)
        return {"passed": bool(result["passed"]), "details": str(result["details"])[:500], "failures": result.get("failures", [])}
    except (ValueError, KeyError):
        return {"passed": False, "details": "code checker returned invalid output"}


@dataclass(frozen=True)
class Observation:
    test: Literal["passed", "failed", "NA"]
    details: str
    facts: dict[str, Any] = field(default_factory=dict)

    def as_row(self) -> dict[str, Any]:
        return {"test": self.test, "details": self.details, "observations": self.facts}


def json_fields(answer: str, expected: dict[str, float]) -> Observation:
    try:
        match = re.search(r"\{.*\}", answer, re.DOTALL)
        actual = json.loads(match.group(0) if match else answer)
        passed = all(float(actual[key]) == float(value) for key, value in expected.items())
        return Observation("passed" if passed else "failed", f"expected {expected}; got {actual}", {"expected": expected, "actual": actual})
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        return Observation("failed", f"invalid answer: {exc}", {"expected": expected})


def python_observation(result: dict[str, Any], test_count: int) -> Observation:
    return Observation(
        "passed" if result["passed"] else "failed",
        result["details"],
        {"tests": test_count, "failures": result.get("failures", [])},
    )


def bullet_rules(answer: str, case: dict[str, Any]) -> Observation:
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    bullets = [line[2:] for line in lines if line.startswith("- ")]
    word_counts = [len(line.split()) for line in bullets]
    forbidden = [word for word in case["forbidden"] if re.search(rf"\b{re.escape(word)}\b", answer, re.IGNORECASE)]
    valid = len(lines) == len(bullets) == case["bullets"]
    valid &= all(case["min_words"] <= count <= case["max_words"] for count in word_counts)
    valid &= not forbidden
    details = "all rules passed" if valid else "bullet count, length, or forbidden word rule"
    return Observation("passed" if valid else "failed", details, {"bullet_count": len(bullets), "word_counts": word_counts, "forbidden": forbidden})


def ungraded(answer: str) -> Observation:
    return Observation("NA", "manual review", {"characters": len(answer)})


