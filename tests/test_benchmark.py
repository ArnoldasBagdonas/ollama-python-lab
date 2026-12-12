"""Check grading, the Ollama client boundary, and report completeness."""

import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

import httpx
from ollama import ChatResponse, Client


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from adapter import OllamaAdapter  # noqa: E402
from benchmark import choose_model, load_config, one_run, write_reports  # noqa: E402
import benchmark  # noqa: E402
from report import gpu_names_from_lspci, render_full  # noqa: E402
from tasks import create_cases  # noqa: E402
from tasks.base import Observation, calculate  # noqa: E402


META = {
    "finished_at": "2026-11-29T18:00:00+02:00",
    "host": {"cpu": "Example CPU", "logical_cpus": "8", "ram": "64 GiB", "gpu": "Example GPU", "kernel": "example", "swap": "8 GiB"},
    "ollama_version": "0.40.19", "context": 32768, "num_predict": 256,
    "think": False, "mode": "gpu",
}


class BenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.models, cases = load_config()
        cls.cases = {case["name"]: case for case in cases}

    def test_config_and_graders(self) -> None:
        self.assertEqual(len(self.models), len(set(self.models)))
        self.assertIn("qwen3.6:35b-a3b", self.models)
        self.assertIn("qwen3.8:27b", self.models)
        self.assertEqual(len(self.cases), 7)
        self.assertEqual(calculate("(100 * 0.85) * 1.08"), "91.8")
        with self.assertRaises(ValueError):
            calculate("__import__('os').getcwd()")
        case = self.cases["reasoning_discount"]
        passed = case["observe"]('{"total": 91.8}')
        self.assertIsInstance(passed, Observation)
        self.assertEqual(passed.test, "passed")
        self.assertEqual(passed.facts["actual"]["total"], 91.8)
        self.assertEqual(case["observe"]('{"total": 90}').test, "failed")
        code = "def is_palindrome(text):\n    clean = ''.join(c.lower() for c in text if c.isalnum())\n    return clean == clean[::-1]"
        self.assertEqual(self.cases["programming_palindrome"]["observe"](code).test, "passed")
        failed_code = "def is_palindrome(text):\n    return False"
        failed = self.cases["programming_palindrome"]["observe"](failed_code)
        self.assertEqual(failed.test, "failed")
        self.assertIn("case 1", failed.facts["failures"][0])
        self.assertEqual(self.cases["summarization"]["observe"]("summary").test, "NA")
        self.assertEqual([case["name"] for case in load_config(["demo"], ["reasoning_discount"])[1]], ["reasoning_discount"])
        with self.assertRaises(ValueError):
            create_cases(["missing"])

    def test_standalone_tasks_use_the_selected_model_and_print_the_grade(self) -> None:
        reply = ChatResponse(message={"role": "assistant", "content": '{"total": 91.8}'})
        for case in self.cases.values():
            with self.subTest(case=case["name"]):
                with (
                    patch.dict(os.environ, OLLAMA_MODEL="selected-model"),
                    patch("ollama.chat", return_value=reply) as chat,
                    patch("builtins.print") as output,
                ):
                    task = runpy.run_module(f"app.tasks.{case['name']}", run_name="__main__")
                chat.assert_called_once_with(model="selected-model", messages=[{"role": "user", "content": task["PROMPT"]}])
                self.assertEqual(output.call_args_list[0].args, ('{"total": 91.8}',))
                self.assertIn(output.call_args.args[0]["test"], {"passed", "failed", "NA"})

    def test_official_client_runs_tool_and_records_cpu_mode(self) -> None:
        chat_requests = []

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"model": "demo"}]})
            if request.url.path == "/api/show":
                return httpx.Response(200, json={"capabilities": ["tools"], "model_info": {}})
            if request.url.path == "/api/ps":
                return httpx.Response(200, json={"models": [{"name": "demo", "model": "demo", "size": 100, "size_vram": 0, "digest": "abc", "details": {"quantization_level": "Q4"}}]})
            if request.url.path == "/api/generate":
                return httpx.Response(200, json={"response": "", "done": True})
            if request.url.path == "/api/chat":
                body = json.loads(request.content)
                chat_requests.append(body)
                if body["messages"][0]["role"] == "user":
                    message = {"role": "assistant", "content": "READY"}
                elif any(item["role"] == "tool" for item in body["messages"]):
                    message = {"role": "assistant", "content": '{"total": 91.8}'}
                else:
                    message = {"role": "assistant", "tool_calls": [{"function": {"name": "calculate", "arguments": {"expression": "100 * .85 * 1.08"}}}]}
                return httpx.Response(200, json={"message": message, "done": True, "total_duration": 100000000, "load_duration": 0, "prompt_eval_count": 4, "prompt_eval_duration": 10000000, "eval_count": 5, "eval_duration": 50000000})
            return httpx.Response(404, json={"error": "unexpected endpoint"})

        client = Client(host="http://ollama:11434", transport=httpx.MockTransport(handler))
        agent = OllamaAdapter(client=client)
        agent.ensure_model("demo")
        rows = one_run(agent, "demo", "cpu", [self.cases["reasoning_discount"]], 32768, 256)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "ok")
        self.assertEqual(rows[0]["test"], "passed")
        self.assertEqual(rows[0]["observations"]["actual"]["total"], 91.8)
        self.assertEqual(rows[0]["gpu_placement_percent"], 0)
        self.assertEqual(rows[0]["tool_calls"], 1)
        self.assertEqual(rows[0]["generated_tokens"], 10)
        self.assertEqual(chat_requests[1]["options"]["num_ctx"], 32768)
        self.assertEqual(chat_requests[1]["options"]["num_gpu"], 0)
        self.assertEqual([msg["role"] for msg in chat_requests[1]["messages"]], ["system", "user"])
        self.assertEqual(chat_requests[2]["messages"][:2], chat_requests[1]["messages"])
        self.assertEqual(chat_requests[2]["messages"][-1]["content"], "91.8")

    def test_palindrome_tool_executes_and_returns_failures_to_the_model(self) -> None:
        candidate = "def is_palindrome(text): return True"
        case = self.cases["programming_palindrome"]

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/api/show":
                return httpx.Response(200, json={"capabilities": ["tools"], "model_info": {}})
            self.assertEqual(request.url.path, "/api/chat")
            body = json.loads(request.content)
            tool = body["tools"][0]["function"]
            self.assertEqual(tool["name"], "check_python")
            self.assertEqual(set(tool["parameters"]["properties"]), {"source"})
            last = body["messages"][-1]
            if last["role"] == "user":
                call = {"name": "check_python", "arguments": {"source": candidate}}
                message = {"role": "assistant", "tool_calls": [{"function": call}]}
            else:
                self.assertEqual(last["role"], "tool")
                result = json.loads(last["content"])
                self.assertFalse(result["passed"])
                self.assertEqual(result["failures"], ["case 2: expected False, got True"])
                message = {"role": "assistant", "content": candidate}
            return httpx.Response(200, json={"message": message, "done": True})

        client = Client(host="http://ollama:11434", transport=httpx.MockTransport(handler))
        result = OllamaAdapter(client=client).run("demo", case, mode="gpu", context=32768, num_predict=256)
        self.assertEqual(result["tool_calls"], 1)
        self.assertEqual(case["observe"](result["answer"]).test, "failed")

    def test_missing_model_is_pulled_through_official_client(self) -> None:
        paths = []

        def handler(request: httpx.Request) -> httpx.Response:
            paths.append(request.url.path)
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": []})
            if request.url.path == "/api/pull":
                return httpx.Response(200, text='{"status":"pulling","total":10,"completed":10}\n{"status":"success"}\n')
            return httpx.Response(404, json={"error": "unexpected endpoint"})

        agent = OllamaAdapter(client=Client(host="http://ollama:11434", transport=httpx.MockTransport(handler)))
        agent.ensure_model("demo")
        self.assertEqual(paths, ["/api/tags", "/api/pull"])

    def test_reports_and_model_selection(self) -> None:
        line = 'c2:00.0 "Display controller" "Advanced Micro Devices, Inc. [AMD/ATI]" "Strix Halo [Radeon 8060S]" -rc6\n'
        self.assertIn("Radeon 8060S", gpu_names_from_lspci(line)[0])
        cases = [{"name": "math"}]
        rows = [{"model": "small", "mode": "gpu", "case": "math", "status": "ok", "test": "passed", "latency_s": 1.2, "tokens_per_s": 20.0, "tools_supported": True}]
        report = render_full(rows, ["small", "large"], cases, META)
        self.assertIn("Example CPU", report)
        self.assertIn("| large | gpu |", report)
        self.assertIn("| small | gpu | math | ok | passed |", report)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "run"
            write_reports(rows, output, ["small"], cases, META, full_run=False)
            self.assertEqual(json.loads((output / "results.json").read_text())["scope"], "scoped")
            self.assertIn("Scoped Ollama benchmark", (output / "report.md").read_text())
            self.assertEqual(choose_model("math", "gpu", Path(directory)), "small")
            temporary_root = Path(directory) / "project"
            (temporary_root / "benchmark").mkdir(parents=True)
            with patch.object(benchmark, "ROOT", temporary_root):
                write_reports(rows, Path(directory) / "full", ["small"], cases, META, full_run=True)
            self.assertIn("Complete Ollama model benchmark", (temporary_root / "benchmark" / "RESULTS.md").read_text())


if __name__ == "__main__":
    unittest.main()
