import time
import os
import requests


OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3")

benchmark_prompts = [
    {
        "name": "instruction_following",
        "prompt": """You are given this constraint set:

- Answer in exactly 7 bullet points.
- Each bullet must be 8 to 12 words.
- Do not use the words "AI", "model", or "system".
- End with a one-sentence summary of exactly 15 words.

Topic: Why database indexes improve query performance."""
    },
    {
        "name": "reasoning_arithmetic",
        "prompt": """A warehouse has 240 items.
- 25% are defective.
- Of the non-defective items, 40% are reserved.
- 18 reserved non-defective items are shipped.
- Then 12 defective items are discarded.

How many items remain in the warehouse, and how many of them are non-defective and not reserved?

Show the calculation step by step."""
    },
    {
        "name": "code_generation",
        "prompt": """Write a Python function `top_k_frequent(words: list[str], k: int) -> list[str]` that returns the k most frequent words.

Rules:
- Sort by descending frequency.
- If frequencies tie, sort alphabetically.
- Do not use external libraries.
- Include 3 test cases with expected output.
- Briefly state time complexity."""
    },
    {
        "name": "summarization",
        "prompt": """Summarize the following text in three forms:
1. One sentence for an executive.
2. Three bullet points for an engineer.
3. Five keywords only.

Text:
Artificial intelligence adoption in enterprises has accelerated over the last three years, driven by improvements in model quality, API availability, and cloud integration. However, many deployments fail to reach production value because organizations underestimate data quality issues, integration overhead, governance requirements, and change management. In practice, the highest-return use cases are often not the most ambitious ones, but the ones that fit existing workflows, reduce repetitive effort, and have clear evaluation criteria. Teams that succeed usually establish narrow pilot scopes, define measurable success metrics early, and involve both technical and operational stakeholders. They also create fallback procedures for low-confidence outputs and continuously review failure cases. As the technology matures, the competitive advantage is shifting away from simply using models and toward building reliable human-in-the-loop processes, strong internal tooling, and proprietary feedback loops."""
    },
    {
        "name": "hallucination_resistance",
        "prompt": """Answer the following question carefully:

"What were the three biggest architectural decisions in the software project described in the document above, and why were they chosen?"

If the document does not actually provide enough information, do not invent details.
Instead:
1. State exactly what is missing.
2. List the assumptions you would need.
3. Provide a safe partial answer only from available information."""
    },
]

results = []

for i, item in enumerate(benchmark_prompts, 1):
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "user",
                "content": item["prompt"]
            }
        ],
        "stream": False,
    }

    print(f"\n===== Benchmark {i}: {item['name']} =====")

    try:
        start = time.perf_counter()
        response = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=600)
        response.raise_for_status()
        elapsed = time.perf_counter() - start

        data = response.json()
        content = data["message"]["content"]

        results.append({
            "name": item["name"],
            "status": "ok",
            "latency_sec": round(elapsed, 3),
        })

        print(f"[latency] {elapsed:.3f}s\n")
        print(content)

    except Exception as e:
        results.append({
            "name": item["name"],
            "status": "error",
            "latency_sec": None,
        })
        print(f"[error] {e}")

print("\n===== Summary =====")
for result in results:
    print(result)