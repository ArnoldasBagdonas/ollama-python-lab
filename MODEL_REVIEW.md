# GPU and NPU model settings

26 December 2026 · Linux AMD profile · Ryzen AI MAX+ 388 with about 61 GiB of system memory shared with the integrated GPU.

## GPU model inventory and Ollama settings

Installed status comes from the Linux AMD Ollama volume. Package sizes are downloads in decimal GB. MolmoWeb2 lists a size range because the same tag has multiple package variants. Both context columns are in tokens. Supported context is the ceiling in `max_context`, and starting context is the allocation in `context`. [GPU catalog](model-config/models.gpu.json)

| Model tag | Release | Package, GB | Installed | Supported context | Starting context | Role |
|---|---|---:|:---:|---:|---|---|
| `qwen4:35b-a3b-q4_K_M` | 2026-12-04 | 36.98 | Yes | 1,048,576 | 262,144 | General reasoning, CAD authoring, coding, and vision. |
| `muse-glimmer-1.5:30b` | 2026-12-18 | 19.23 | Yes | 1,048,576 | 32,768 | Multimodal coding and tool use. Requires Ollama 0.40.25 or newer. |
| `qwen3.6:35b` | 2026-04-16 | 22.62 | Yes | 262,144 | 262,144 | Everyday GPU model for general reasoning and tool use. |
| `qwen3-vl:8b-instruct-q4_K_M` | 2025-10-15 | 6.19 | No | 262,144 | 8,192 | Spatial reasoning and visual grounding across rendered views. |
| `molmoweb2:9b` | 2026-12-02 | 6.6–9.8 | No | 262,144 | 262,144 | Visual browser automation and screenshot-based web tasks. |
| `qwen3.8:27b-q4_K_M` | 2026-08-14 | 17.74 | No | 262,144 | 262,144 | Scientific reasoning baseline. Compare Q8 only on close cases. |
| `gemma4:31b-it-q4_K_M` | 2026-04-02 | 20.39 | No | 262,144 | 262,144 | Writing and vision candidate. |
| `gpt-oss:20b` | 2025-08-05 | 13.79 | No | 131,072 | 131,072 | Compact baseline for fast text and reasoning. |
| `qwen3.6:35b-a3b-q8_0` | 2026-04-16 | 38.70 | No | 262,144 | 262,144 | Optional. Higher precision costs 16.08 GB more than the standard tag. |
| `qwen3.6:35b-a3b-mtp-q8_0` | 2026-04-16 | 38.71 | No | 262,144 | 262,144 | Optional. Keep for measuring supported speculative decoding. |
| `qwen3-next:80b-a3b-instruct-q4_K_M` | 2025-09-11 | 50.08 | No | 262,144 | 262,144 | Retirement candidate. Use for an explicit writing comparison. |
| `inkling-2-mini:26b-a5b-iq4_NL` | 2026-11-20 | 19.02 | No | 1,048,576 | 1,048,576 | Document and agent challenger. Validate long inputs before choosing higher allocation. |
| `qwen3.6:35b-a3b-coding` | 2026-04-16 base | 22.62 | No | 262,144 | 262,144 | Optional. The registry reports identical primary weights and model config to `qwen3.6:35b`. Package layers differ. |
| `flint-1.1:40b-a2b-q4_K_M` | 2026-12-02 GGUF repository | 24.17 | No | 262,144 | 262,144 | Optional. Coding and tool-use challenger. |
| `glm-4.7-flash:q4_K_M` | 2026-01-19 | 19.02 | No | 202,752 | 202,752 | Optional. Compact fallback if it wins on local tools or latency. |
| `qwen3.8:27b-q8_0` | 2026-08-14 | 29.98 | No | 262,144 | 262,144 | Optional. Higher precision costs 12.24 GB over Q4. |
| `deepseek-r1:32b` | 2025-01-20 | 19.85 | No | 131,072 | 131,072 | Retirement candidate. Keep as a legacy math comparator only if it solves cases the current models miss. |
| `deepseek-r1:32b-qwen-distill-q8_0` | 2025-01-20 | 34.82 | No | 131,072 | 131,072 | Retirement candidate. 14.97 GB above the base 32B package. A useful win needs to justify that cost. |
| `qwq:32b` | 2025-03-06 | 19.85 | No | 40,960 | 40,960 | Retirement candidate. Legacy math comparator. |
| `ornith-1.5:35b` | 2026-08-18 repository | 22.62 | No | 262,144 | 262,144 | Optional. Agentic coding challenger. Compare repository task completion. |
| `gemma4:31b-it-q8_0` | 2026-04-02 | 33.84 | No | 262,144 | 262,144 | Optional. Higher precision costs 13.45 GB over Q4. |
| `gemma4:26b-a4b-it-qat` | 2026-04-02 | 15.63 | No | 262,144 | 262,144 | Smaller writing and vision candidate. |
| `nemotron-3.5-lightning:30b` | 2026-08-11 | 25.43 | No | 1,048,576 | 1,048,576 | Optional. Agent latency candidate. The published maximum alone gives no local latency evidence. |
| `gemma4:26b-a4b-it-q8_0` | 2026-04-02 | 28.05 | No | 262,144 | 262,144 | Optional. Compare with 26B QAT only when the smaller package misses cases. |
| `translategemma:27b-it-q4_K_M` | 2026-01-15 | 17.36 | Yes | 131,072 | 131,072 | Installed translation specialist. Passed the English-to-Lithuanian smoke check. |
| `translategemma:27b-it-q8_0` | 2026-01-15 | 29.53 | No | 131,072 | 131,072 | Optional. Higher precision costs 12.17 GB over Q4. |
| `translategemma:12b-it-bf16` | 2026-01-15 | 24.39 | No | 131,072 | 131,072 | Optional. Full-precision reference for translation evaluation. |
| `translategemma:12b-it-q8_0` | 2026-01-15 | 13.33 | No | 131,072 | 131,072 | Optional. Alternative if 12B Q4 misses translation requirements. |
| `translategemma:12b-it-q4_K_M` | 2026-01-15 | 8.11 | No | 131,072 | 131,072 | Smallest configured dedicated translation tag. |

Release dates are for the upstream checkpoint or family. Rows marked repository show the creation date of the publisher's weights repository, and rows marked base show the underlying checkpoint date. Sources include [Muse Glimmer 1.5](https://research.meta.ai/blog/muse-glimmer-1-5), [Qwen](https://github.com/QwenLM/Qwen3.8), [Qwen4](https://github.com/QwenLM/Qwen4), [QwQ](https://qwenlm.github.io/blog/qwq-32b/), [Gemma 4](https://blog.google/innovation-and-ai/technology/developers-tools/gemma-4/), [GPT-OSS](https://openai.com/index/introducing-gpt-oss/), [TranslateGemma](https://blog.google/innovation-and-ai/technology/developers-tools/translategemma/), [DeepSeek-R1](https://www.deepseek.com/en/news/deepseek-r1/), [GLM-4.7-Flash](https://huggingface.co/zai-org/GLM-4.7-Flash/commits/main), [Ornith 1.5](https://huggingface.co/api/models/ornith-ai/Ornith-1.5-35B-A3B), [Flint 1.1](https://huggingface.co/api/models/AtomicChat/Flint-v1.1-GGUF), [Inkling 2 Mini](https://thinkingmachines.ai/model-card/inkling-2-mini/), and [Nemotron 3.5 Lightning](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Lightning-30B-A3B-BF16). The added entries use [Qwen3-VL release](https://github.com/QwenLM/Qwen3-VL), [the Qwen3-VL Ollama package](https://ollama.com/library/qwen3-vl:8b-instruct-q4_K_M), [Ai2’s MolmoWeb 2 announcement](https://allenai.org/blog/molmoweb2), and [the MolmoWeb2 Ollama variants](https://ollama.com/library/molmoweb2:9b).

## NPU model inventory and Lemonade/FastFlowLM settings

Installed status comes from the project's persistent FastFlowLM model volume. Package sizes are approximate upstream downloads in decimal GB. Contexts are in tokens and come from the NPU catalog. Parakeet takes audio and has no text token setting. [NPU catalog](model-config/models.npu.json)

| Model tag | Release | Package, GB | Installed | Supported context | Starting context | Role |
|---|---|---:|:---:|---:|---:|---|
| `qwen3.5:9b` | 2026-03-02 | 8.67 | Yes | 262,144 | 16,384 | First choice for part photos, orthographic drawings, FreeCAD renders, and complex PCB views. |
| `qwen3.5:4b` | 2026-03-02 | 4.98 | No | 262,144 | 8,192 | Lighter fallback for clear views, CAD screenshots, and web banners. |
| `qwen3vl-it:4b` | 2025-10-15 | 4.13 | No | 262,144 | 8,192 | Second opinion on feature location, viewpoint, and occlusion. |
| `minicpm-ocr:1.0` | 2026-10-27 | 2.01 | No | 262,144 | 8,192 | Read dimension callouts, units, and PCB component markings from crops. |
| `parakeet-tdt-v3:0.6b` | 2025-08-14 | 1.26 | No | — | — | Optional transcription, including English and Lithuanian. |

Qwen reports 83.0 versus 81.3 on EmbSpatialBench and 58.5 versus 54.6 on RefSpatialBench for Qwen3.5 9B and 4B, respectively. These evaluations support trying 9B first for complicated reference images. CAD accuracy on the lab's NPU build has yet to be measured. [Qwen3.5 evaluation](https://huggingface.co/Qwen/Qwen3.5-9B#evaluation)

For photo-to-CAD work, provide several views and a known dimension. Ask the agent to inspect each view with the NPU, identify visible features and missing measurements, and check dimensions against the drawing or physical part. Use FreeCAD to build and measure the editable geometry, then compare its renders with the references.

Release sources include [Qwen3.5](https://github.com/QwenLM/Qwen3.8), [Qwen3-VL](https://github.com/QwenLM/Qwen3-VL), [MiniCPM-OCR](https://github.com/OpenBMB/MiniCPM-OCR), and [Parakeet](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v3). Package data come from FastFlowLM's [Qwen3.5 9B](https://huggingface.co/FastFlowLM/Qwen3.5-9B-NPU2/tree/main), [Qwen3.5 4B](https://huggingface.co/FastFlowLM/Qwen3.5-4B-NPU2/tree/main), [Qwen3-VL 4B](https://huggingface.co/FastFlowLM/Qwen3-VL-4B-Instruct-NPU2/tree/main), [MiniCPM-OCR](https://huggingface.co/FastFlowLM/MiniCPM-OCR-1.0-NPU2/tree/main), and [Parakeet](https://huggingface.co/FastFlowLM/Parakeet-TDT-0.6B-v3-NPU2/tree/main) repositories.
