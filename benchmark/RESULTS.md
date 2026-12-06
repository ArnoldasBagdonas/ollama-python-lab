# Complete Ollama model benchmark

Generated: 2026-12-06T23:42:34+02:00

## Host and run configuration

| Item | Value |
|---|---|
| CPU | AMD RYZEN AI MAX+ 388 w/ Radeon 8060S |
| Logical CPU threads | 16 |
| RAM reported by Linux | 31.0 GiB (33.3 GB) |
| GPU | unavailable |
| Host kernel | 6.18.58.1-microsoft-standard-WSL2 |
| Swap configured | 8.0 GiB |
| Ollama version | 0.40.21 |
| Context window | 32,768 tokens |
| Maximum generated tokens | 256 |
| Temperature / seed / thinking | 0 / 42 / false |
| Execution mode | cpu |

The initial warmup is excluded from case latency; any later load during a case remains included. GPU placement is the model's resident memory share, not live GPU utilization. RAM and swap are host-wide measurements.

## Model results

| Model | Mode | Quantization | Run | Passed/graded | Median latency s | Median tokens/s | GPU % | Peak host RAM GiB | Peak host swap GiB |
|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | Q4_0 | complete | 0/5 | 0.67 | 162.8 | 0.0 | 2.641 | 0.0 |
| qwen2.5:0.5b-instruct | cpu | Q4_K_M | complete | 0/5 | 0.74 | 100.39 | 0.0 | 3.08 | 0.0 |
| llama3.2:1b | cpu | Q8_0 | incomplete | 1/5 | 2.64 | 31.31 | 0.0 | 4.725 | 0.0 |
| llama3.2:3b | cpu | Q4_K_M | complete | 1/5 | 3.55 | 20.16 | 0.0 | 8.133 | 0.0 |
| qwen2.5-coder:3b | cpu | Q4_K_M | complete | 1/5 | 3.17 | 21.48 | 0.0 | 5.533 | 0.0 |
| qwen3:4b | cpu | Q4_K_M | complete | 0/5 | 16.66 | 16.14 | 0.0 | 9.692 | 0.0 |
| gemma3:4b | cpu | Q4_K_M | complete | 2/5 | 3.89 | 16.64 | 0.0 | 6.803 | 0.0 |
| qwen3.5:35b | cpu | Q4_K_M | incomplete | 4/5 | 6.06 | 17.83 | 0.0 | 24.461 | 1.275 |
| llama3.3:70b-instruct-q2_K | cpu | Q2_K | complete | 3/5 | 48.54 | 1.54 | 0.0 | 30.964 | 7.455 |

`Passed/graded` excludes cases without an automatic grader. Medians summarize cases with successful API responses; the task table below retains each result.

## Model versions

| Model tag | Ollama digest |
|---|---|
| gemma3:270m-it-qat | b16d6d39dfbd65e6b248c649ee2e29cffbcdad472e90a7054340ea6df0ab8085 |
| qwen2.5:0.5b-instruct | a8b0c51577010a279d933d14c2a8ab4b268079d44c5c8830c0a93900f1827c67 |
| llama3.2:1b | baf6a787fdffd633537aa2eb51cfd54cb93ff08e28040095462bb63daf552878 |
| llama3.2:3b | a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72 |
| qwen2.5-coder:3b | f72c60cabf6237b07f6e632b2c48d533cef25eda2efbd34bed21c5e9c01e6225 |
| qwen3:4b | 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7 |
| gemma3:4b | 68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7 |
| qwen3.5:35b | 72aac7c28be8ff9b81c2a270eb489c88e6d822a76ec0cb7bf34d965768848567 |
| llama3.3:70b-instruct-q2_K | a6f03da15cbcc8b4969ffaeffb68456f83934ea189bfa7eac26a6bbed57bb7f8 |

## Task results

| Model | Mode | Case | Run | Test | Observation | Latency s | Tokens/s | Tool calls |
|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.683 | 160.19 | 0 |
| gemma3:270m-it-qat | cpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.838 | 163.16 | 0 |
| gemma3:270m-it-qat | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.671 | 164.02 | 0 |
| gemma3:270m-it-qat | cpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.356 | 163.02 | 0 |
| gemma3:270m-it-qat | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.164 | 161.39 | 0 |
| gemma3:270m-it-qat | cpu | summarization | ok | NA | manual review | 0.322 | 162.8 | 0 |
| gemma3:270m-it-qat | cpu | hallucination_resistance | ok | NA | manual review | 1.692 | 155.69 | 0 |
| qwen2.5:0.5b-instruct | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.042 | 105.05 | 0 |
| qwen2.5:0.5b-instruct | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 1.043 | 99.57 | 1 |
| qwen2.5:0.5b-instruct | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.785 | 100.39 | 1 |
| qwen2.5:0.5b-instruct | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.516 | 101.78 | 0 |
| qwen2.5:0.5b-instruct | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.742 | 100.37 | 0 |
| qwen2.5:0.5b-instruct | cpu | summarization | ok | NA | manual review | 0.52 | 102.64 | 0 |
| qwen2.5:0.5b-instruct | cpu | hallucination_resistance | ok | NA | manual review | 0.675 | 100.39 | 0 |
| llama3.2:1b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 3.213 | 31.65 | 1 |
| llama3.2:1b | cpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 4.943 | 30.68 | 0 |
| llama3.2:1b | cpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 4.348 | — | 6 |
| llama3.2:1b | cpu | programming_palindrome | ok | passed | all cases passed | 6.904 | 30.2 | 1 |
| llama3.2:1b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.071 | 31.43 | 0 |
| llama3.2:1b | cpu | summarization | ok | NA | manual review | 1.488 | 31.19 | 0 |
| llama3.2:1b | cpu | hallucination_resistance | ok | NA | manual review | 1.855 | 31.51 | 0 |
| llama3.2:3b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 5.641 | 19.35 | 1 |
| llama3.2:3b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.095 | 20.16 | 0 |
| llama3.2:3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.842 | 20.52 | 1 |
| llama3.2:3b | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 3.553 | 20.18 | 0 |
| llama3.2:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.012 | 19.46 | 0 |
| llama3.2:3b | cpu | summarization | ok | NA | manual review | 2.584 | 19.89 | 0 |
| llama3.2:3b | cpu | hallucination_resistance | ok | NA | manual review | 5.503 | 20.67 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 2.951 | 22.45 | 0 |
| qwen2.5-coder:3b | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 13.221 | 20.93 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_discount | ok | failed | invalid answer: 'total' | 1.894 | 21.2 | 0 |
| qwen2.5-coder:3b | cpu | programming_palindrome | ok | passed | all cases passed | 7.246 | 21.0 | 0 |
| qwen2.5-coder:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.166 | 21.48 | 0 |
| qwen2.5-coder:3b | cpu | summarization | ok | NA | manual review | 2.897 | 21.56 | 0 |
| qwen2.5-coder:3b | cpu | hallucination_resistance | ok | NA | manual review | 3.243 | 21.62 | 0 |
| qwen3:4b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 17.814 | 16.14 | 0 |
| qwen3:4b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 17.408 | 16.03 | 0 |
| qwen3:4b | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 16.657 | 15.97 | 0 |
| qwen3:4b | cpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 17.113 | 16.07 | 0 |
| qwen3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 16.244 | 16.26 | 0 |
| qwen3:4b | cpu | summarization | ok | NA | manual review | 16.189 | 16.3 | 0 |
| qwen3:4b | cpu | hallucination_resistance | ok | NA | manual review | 16.195 | 16.28 | 0 |
| gemma3:4b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 173, 'non_defective_unreserved': 113} | 3.123 | 17.19 | 0 |
| gemma3:4b | cpu | programming_top_k | ok | passed | all cases passed | 9.888 | 16.59 | 0 |
| gemma3:4b | cpu | reasoning_discount | ok | failed | expected {'total': 91.8}; got {'total': 34.38} | 1.824 | 17.28 | 0 |
| gemma3:4b | cpu | programming_palindrome | ok | passed | all cases passed | 10.861 | 16.4 | 0 |
| gemma3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.89 | 16.61 | 0 |
| gemma3:4b | cpu | summarization | ok | NA | manual review | 2.956 | 16.7 | 0 |
| gemma3:4b | cpu | hallucination_resistance | ok | NA | manual review | 3.944 | 16.64 | 0 |
| qwen3.5:35b | cpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 20.518 | — | 6 |
| qwen3.5:35b | cpu | programming_top_k | ok | passed | all cases passed | 16.507 | 17.2 | 1 |
| qwen3.5:35b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 7.82 | 17.87 | 1 |
| qwen3.5:35b | cpu | programming_palindrome | ok | passed | all cases passed | 10.772 | 17.79 | 1 |
| qwen3.5:35b | cpu | instruction_following | ok | passed | all rules passed | 3.25 | 18.12 | 0 |
| qwen3.5:35b | cpu | summarization | ok | NA | manual review | 3.954 | 17.62 | 0 |
| qwen3.5:35b | cpu | hallucination_resistance | ok | NA | manual review | 4.295 | 18.07 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 226.168 | 1.56 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_top_k | ok | passed | all cases passed | 139.872 | 1.54 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 48.54 | 1.6 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_palindrome | ok | passed | all cases passed | 100.618 | 1.56 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 23.58 | 1.54 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | summarization | ok | NA | manual review | 39.295 | 1.52 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | hallucination_resistance | ok | NA | manual review | 35.623 | 1.53 | 0 |

## Incomplete runs and errors

| Model | Mode | Case | Reason |
|---|---|---|---|
| llama3.2:1b | cpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| qwen3.5:35b | cpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |

Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.
