# Benchmark Tests for Local Model Evaluation

This document describes five practical benchmark prompts designed for robust local model testing. Each benchmark is crafted to be difficult to fake and targets a specific capability.

---

## 1. Instruction Following + Structure

**Prompt:**

You are given this constraint set:

- Answer in exactly 7 bullet points.
- Each bullet must be 8 to 12 words.
- Do not use the words "AI", "model", or "system".
- End with a one-sentence summary of exactly 15 words.

**Topic:** Why database indexes improve query performance.

**What it tests:** Constraint adherence, formatting precision, token-level control.

---

## 2. Reasoning + Arithmetic Consistency

**Prompt:**

A warehouse has 240 items.
- 25% are defective.
- Of the non-defective items, 40% are reserved.
- 18 reserved non-defective items are shipped.
- Then 12 defective items are discarded.

How many items remain in the warehouse, and how many of them are non-defective and not reserved?

Show the calculation step by step.

**What it tests:** Multi-step reasoning, arithmetic, internal consistency.

---

## 3. Code Generation + Correctness

**Prompt:**

Write a Python function `top_k_frequent(words: list[str], k: int) -> list[str]` that returns the k most frequent words.

**Rules:**
- Sort by descending frequency.
- If frequencies tie, sort alphabetically.
- Do not use external libraries.
- Include 3 test cases with expected output.
- Briefly state time complexity.

**What it tests:** Code quality, edge handling, type hints, algorithmic clarity.

---

## 4. Summarization + Information Compression

**Prompt:**

Summarize the following text in three forms:
1. One sentence for an executive.
2. Three bullet points for an engineer.
3. Five keywords only.

**Text:**

[PASTE A 500–1500 WORD ARTICLE HERE]

**What it tests:** Summarization fidelity, audience adaptation, compression without drift.

---

## 5. Hallucination Resistance + Epistemic Discipline

**Prompt:**

Answer the following question carefully:

"What were the three biggest architectural decisions in the software project described in the document above, and why were they chosen?"

If the document does not actually provide enough information, do not invent details.
Instead:
1. State exactly what is missing.
2. List the assumptions you would need.
3. Provide a safe partial answer only from available information.

**What it tests:** Refusal to hallucinate, uncertainty handling, grounding.

### Run the same test with different models
Once main.py reads OLLAMA_MODEL, run the same script with different model names.

Absolute minimum resource usage:
```sh
OLLAMA_MODEL=gemma3:270m-it-qat python app/benchmark2.py
```

Fastest tiny model for normal chat/testing:
```sh
OLLAMA_MODEL=qwen2.5:0.5b-instruct python app/benchmark2.py
```

Good for quick tests on low-resource machines:
```sh
OLLAMA_MODEL=llama3.2:1b python app/benchmark2.py
```

Solid default beginner model:
```sh
OLLAMA_MODEL=llama3.2:3b python app/benchmark2.py
```

Useful when testing Python or debugging prompts:
```sh
OLLAMA_MODEL=qwen2.5-coder:3b python app/benchmark2.py
```

Good general comparison model:
```sh
OLLAMA_MODEL=qwen3:4b python app/benchmark2.py
```

Useful for broader experiments:
```sh
OLLAMA_MODEL=gemma3:4b python app/benchmark2.py
```

#### Model Comparison Table

| Model                 | following | reasoning | code    |summarization | hallucination | Notes                                           |
|-----------------------|-----------|-----------|---------|--------------|---------------|-------------------------------------------------|
| gemma3:270m-it-qat    |  1.1 sec  |  8.4 sec  | 16.5 sec|  3.5 sec     |  0.6 sec      | Absolute minimum resource usage                 |
| qwen2.5:0.5b-instruct |  3.4 sec  |  8.3 sec  |  9.5 sec|  6.3 sec     |  3.3 sec      | Fastest tiny model for normal chat/testing      |
| llama3.2:1b           | 10.0 sec  | 22.2 sec  | 29.7 sec|  8.7 sec     | 16.9 sec      | Good for quick tests on low-resource machines   |
| llama3.2:3b           | 17.7 sec  | 34.3 sec  | 26.2 sec| 16.4 sec     |  6.6 sec      | Solid default beginner model                    |
| qwen2.5-coder:3b      | 10.0 sec  | 45.8 sec  | 41.2 sec|  6.6 sec     |  3.5 sec      | Useful when testing Python or debugging prompts |
| gemma3:4b             | 25.2 sec  | 43.1 sec  | 51.2 sec| 38.0 sec     | 33.6 sec      | Useful for broader experiments                  |
| qwen3:4b              | N/A       |231.5 sec  |564.9 sec|143.8 sec     |106.3 sec      | Good general comparison model                   |
