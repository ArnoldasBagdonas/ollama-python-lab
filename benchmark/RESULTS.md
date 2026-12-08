# Complete Ollama model benchmark

Generated: 2026-12-08T23:01:01+02:00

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
| Execution mode | both |

The initial warmup is excluded from case latency; any later load during a case remains included. GPU placement is the model's resident memory share, not live GPU utilization. RAM and swap are host-wide measurements.

## Model results

| Model | Mode | Quantization | Run | Passed/graded | Median latency s | Median tokens/s | GPU % | Peak host RAM GiB | Peak host swap GiB |
|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | Q4_0 | complete | 0/5 | 0.69 | 159.52 | 0.0 | 2.943 | 0.0 |
| gemma3:270m-it-qat | gpu | Q4_0 | complete | 0/5 | 0.39 | 295.65 | 100.0 | 2.911 | 0.0 |
| qwen2.5:0.5b-instruct | cpu | Q4_K_M | complete | 0/5 | 0.7 | 105.28 | 0.0 | 3.474 | 0.0 |
| qwen2.5:0.5b-instruct | gpu | Q4_K_M | complete | 0/5 | 0.29 | 233.16 | 100.0 | 2.958 | 0.0 |
| llama3.2:1b | cpu | Q8_0 | incomplete | 1/5 | 2.2 | 38.47 | 0.0 | 5.172 | 0.0 |
| llama3.2:1b | gpu | Q8_0 | incomplete | 1/5 | 0.59 | 110.41 | 100.0 | 3.202 | 0.0 |
| llama3.2:3b | cpu | Q4_K_M | complete | 1/5 | 3.71 | 19.58 | 0.0 | 8.256 | 0.0 |
| llama3.2:3b | gpu | Q4_K_M | complete | 2/5 | 0.92 | 63.26 | 100.0 | 3.411 | 0.0 |
| qwen2.5-coder:3b | cpu | Q4_K_M | complete | 1/5 | 3.32 | 20.23 | 0.0 | 5.721 | 0.0 |
| qwen2.5-coder:3b | gpu | Q4_K_M | complete | 1/5 | 1.1 | 63.1 | 100.0 | 3.196 | 0.0 |
| qwen3:4b | cpu | Q4_K_M | complete | 0/5 | 14.15 | 18.75 | 0.0 | 9.767 | 0.0 |
| qwen3:4b | gpu | Q4_K_M | complete | 0/5 | 4.92 | 54.93 | 100.0 | 3.259 | 0.0 |
| gemma3:4b | cpu | Q4_K_M | complete | 2/5 | 3.28 | 19.07 | 0.0 | 6.905 | 0.0 |
| gemma3:4b | gpu | Q4_K_M | complete | 2/5 | 0.84 | 55.36 | 100.0 | 3.279 | 0.0 |
| qwen3.5:35b | cpu | Q4_K_M | incomplete | 4/5 | 5.05 | 20.98 | 0.0 | 24.278 | 3.226 |
| qwen3.5:35b | gpu | Q4_K_M | incomplete | 4/5 | 1.98 | 42.47 | 100.0 | 3.644 | 0.369 |
| llama3.3:70b-instruct-q2_K | cpu | Q2_K | complete | 3/5 | 49.21 | 1.6 | 0.0 | 30.96 | 7.999 |
| llama3.3:70b-instruct-q2_K | gpu | Q2_K | complete | 3/5 | 11.12 | 5.58 | 100.0 | 2.706 | 1.051 |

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

## GPU generation speedup

| Model | Median GPU/CPU tokens per second |
|---|---|
| gemma3:270m-it-qat | 1.86× |
| qwen2.5:0.5b-instruct | 2.23× |
| llama3.2:1b | 2.87× |
| llama3.2:3b | 3.22× |
| qwen2.5-coder:3b | 3.15× |
| qwen3:4b | 2.91× |
| gemma3:4b | 2.88× |
| qwen3.5:35b | 2.06× |
| llama3.3:70b-instruct-q2_K | 3.47× |

## Task results

| Model | Mode | Case | Run | Test | Observation | Latency s | Tokens/s | Tool calls |
|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.82 | 148.25 | 0 |
| gemma3:270m-it-qat | cpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.88 | 153.42 | 0 |
| gemma3:270m-it-qat | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.689 | 159.12 | 0 |
| gemma3:270m-it-qat | cpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.369 | 160.69 | 0 |
| gemma3:270m-it-qat | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.159 | 169.66 | 0 |
| gemma3:270m-it-qat | cpu | summarization | ok | NA | manual review | 0.33 | 160.37 | 0 |
| gemma3:270m-it-qat | cpu | hallucination_resistance | ok | NA | manual review | 1.649 | 159.52 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.951 | 295.65 | 0 |
| gemma3:270m-it-qat | gpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [('a', 2), ('b', 3), ('c', 1)]; case 2: expected ['a', 'z'], got [('a', 2), ('z', 2)];  | 0.474 | 294.0 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.39 | 296.23 | 0 |
| gemma3:270m-it-qat | gpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.209 | 302.77 | 0 |
| gemma3:270m-it-qat | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.15 | 298.7 | 0 |
| gemma3:270m-it-qat | gpu | summarization | ok | NA | manual review | 0.189 | 279.7 | 0 |
| gemma3:270m-it-qat | gpu | hallucination_resistance | ok | NA | manual review | 0.558 | 291.12 | 0 |
| qwen2.5:0.5b-instruct | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.068 | 104.36 | 0 |
| qwen2.5:0.5b-instruct | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.999 | 105.28 | 1 |
| qwen2.5:0.5b-instruct | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.733 | 107.67 | 1 |
| qwen2.5:0.5b-instruct | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.487 | 107.24 | 0 |
| qwen2.5:0.5b-instruct | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.704 | 106.89 | 0 |
| qwen2.5:0.5b-instruct | cpu | summarization | ok | NA | manual review | 0.524 | 101.55 | 0 |
| qwen2.5:0.5b-instruct | cpu | hallucination_resistance | ok | NA | manual review | 0.647 | 104.31 | 0 |
| qwen2.5:0.5b-instruct | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.419 | 237.64 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.324 | 242.56 | 1 |
| qwen2.5:0.5b-instruct | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.24 | 246.68 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.191 | 233.16 | 0 |
| qwen2.5:0.5b-instruct | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.354 | 226.97 | 0 |
| qwen2.5:0.5b-instruct | gpu | summarization | ok | NA | manual review | 0.222 | 225.27 | 0 |
| qwen2.5:0.5b-instruct | gpu | hallucination_resistance | ok | NA | manual review | 0.29 | 232.44 | 0 |
| llama3.2:1b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 2.693 | 38.39 | 1 |
| llama3.2:1b | cpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 4.049 | 37.33 | 0 |
| llama3.2:1b | cpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 3.665 | — | 6 |
| llama3.2:1b | cpu | programming_palindrome | ok | passed | all cases passed | 5.601 | 37.5 | 1 |
| llama3.2:1b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.703 | 38.55 | 0 |
| llama3.2:1b | cpu | summarization | ok | NA | manual review | 1.209 | 38.92 | 0 |
| llama3.2:1b | cpu | hallucination_resistance | ok | NA | manual review | 1.517 | 38.72 | 0 |
| llama3.2:1b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 0.565 | 120.97 | 1 |
| llama3.2:1b | gpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 1.254 | 114.77 | 0 |
| llama3.2:1b | gpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 1.137 | — | 6 |
| llama3.2:1b | gpu | programming_palindrome | ok | passed | all cases passed | 1.795 | 106.9 | 1 |
| llama3.2:1b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.587 | 111.51 | 0 |
| llama3.2:1b | gpu | summarization | ok | NA | manual review | 0.394 | 109.12 | 0 |
| llama3.2:1b | gpu | hallucination_resistance | ok | NA | manual review | 0.59 | 109.31 | 0 |
| llama3.2:3b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 4.912 | 21.13 | 1 |
| llama3.2:3b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.203 | 19.42 | 0 |
| llama3.2:3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.926 | 19.66 | 1 |
| llama3.2:3b | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 3.705 | 19.47 | 0 |
| llama3.2:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.945 | 20.02 | 0 |
| llama3.2:3b | cpu | summarization | ok | NA | manual review | 2.64 | 19.58 | 0 |
| llama3.2:3b | cpu | hallucination_resistance | ok | NA | manual review | 5.886 | 19.22 | 0 |
| llama3.2:3b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 1.425 | 61.53 | 1 |
| llama3.2:3b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 1.698 | 62.43 | 0 |
| llama3.2:3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 0.802 | 63.8 | 1 |
| llama3.2:3b | gpu | programming_palindrome | ok | passed | all cases passed | 2.768 | 62.74 | 1 |
| llama3.2:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.918 | 63.61 | 0 |
| llama3.2:3b | gpu | summarization | ok | NA | manual review | 0.775 | 63.49 | 0 |
| llama3.2:3b | gpu | hallucination_resistance | ok | NA | manual review | 0.831 | 63.26 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 2.547 | 24.75 | 0 |
| qwen2.5-coder:3b | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 13.855 | 19.62 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_discount | ok | failed | invalid answer: 'total' | 1.99 | 20.06 | 0 |
| qwen2.5-coder:3b | cpu | programming_palindrome | ok | passed | all cases passed | 7.665 | 19.75 | 0 |
| qwen2.5-coder:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.323 | 20.44 | 0 |
| qwen2.5-coder:3b | cpu | summarization | ok | NA | manual review | 3.084 | 20.23 | 0 |
| qwen2.5-coder:3b | cpu | hallucination_resistance | ok | NA | manual review | 3.395 | 20.65 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 0.853 | 60.8 | 0 |
| qwen2.5-coder:3b | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 4.417 | 60.98 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.614 | 63.1 | 0 |
| qwen2.5-coder:3b | gpu | programming_palindrome | ok | passed | all cases passed | 2.377 | 60.06 | 0 |
| qwen2.5-coder:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.55 | 67.81 | 0 |
| qwen2.5-coder:3b | gpu | summarization | ok | NA | manual review | 1.102 | 77.72 | 0 |
| qwen2.5-coder:3b | gpu | hallucination_resistance | ok | NA | manual review | 0.849 | 76.84 | 0 |
| qwen3:4b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 15.346 | 18.68 | 0 |
| qwen3:4b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 14.765 | 18.65 | 0 |
| qwen3:4b | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 14.153 | 18.75 | 0 |
| qwen3:4b | cpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 14.548 | 18.73 | 0 |
| qwen3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 13.813 | 19.06 | 0 |
| qwen3:4b | cpu | summarization | ok | NA | manual review | 13.727 | 19.24 | 0 |
| qwen3:4b | cpu | hallucination_resistance | ok | NA | manual review | 13.645 | 19.28 | 0 |
| qwen3:4b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.951 | 55.28 | 0 |
| qwen3:4b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.026 | 54.73 | 0 |
| qwen3:4b | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.962 | 54.92 | 0 |
| qwen3:4b | gpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 4.915 | 54.59 | 0 |
| qwen3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 4.782 | 55.35 | 0 |
| qwen3:4b | gpu | summarization | ok | NA | manual review | 4.778 | 54.93 | 0 |
| qwen3:4b | gpu | hallucination_resistance | ok | NA | manual review | 4.742 | 55.43 | 0 |
| gemma3:4b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 173, 'non_defective_unreserved': 113} | 2.7 | 19.89 | 0 |
| gemma3:4b | cpu | programming_top_k | ok | passed | all cases passed | 8.569 | 19.07 | 0 |
| gemma3:4b | cpu | reasoning_discount | ok | failed | expected {'total': 91.8}; got {'total': 34.38} | 1.556 | 18.91 | 0 |
| gemma3:4b | cpu | programming_palindrome | ok | passed | all cases passed | 9.409 | 18.87 | 0 |
| gemma3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.376 | 18.7 | 0 |
| gemma3:4b | cpu | summarization | ok | NA | manual review | 2.481 | 19.62 | 0 |
| gemma3:4b | cpu | hallucination_resistance | ok | NA | manual review | 3.282 | 19.61 | 0 |
| gemma3:4b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 178, 'non_defective_unreserved': 112} | 0.744 | 57.35 | 0 |
| gemma3:4b | gpu | programming_top_k | ok | passed | all cases passed | 3.065 | 54.99 | 0 |
| gemma3:4b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.514 | 59.48 | 0 |
| gemma3:4b | gpu | programming_palindrome | ok | passed | all cases passed | 1.796 | 54.33 | 0 |
| gemma3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.11 | 54.73 | 0 |
| gemma3:4b | gpu | summarization | ok | NA | manual review | 0.683 | 55.37 | 0 |
| gemma3:4b | gpu | hallucination_resistance | ok | NA | manual review | 0.842 | 55.36 | 0 |
| qwen3.5:35b | cpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 26.218 | — | 6 |
| qwen3.5:35b | cpu | programming_top_k | ok | passed | all cases passed | 14.831 | 20.0 | 1 |
| qwen3.5:35b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 6.57 | 21.49 | 1 |
| qwen3.5:35b | cpu | programming_palindrome | ok | passed | all cases passed | 9.209 | 20.71 | 1 |
| qwen3.5:35b | cpu | instruction_following | ok | passed | all rules passed | 2.879 | 21.02 | 0 |
| qwen3.5:35b | cpu | summarization | ok | NA | manual review | 3.268 | 20.93 | 0 |
| qwen3.5:35b | cpu | hallucination_resistance | ok | NA | manual review | 3.532 | 21.6 | 0 |
| qwen3.5:35b | gpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 7.808 | — | 6 |
| qwen3.5:35b | gpu | programming_top_k | ok | passed | all cases passed | 5.615 | 41.84 | 1 |
| qwen3.5:35b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.458 | 44.38 | 1 |
| qwen3.5:35b | gpu | programming_palindrome | ok | passed | all cases passed | 3.646 | 42.51 | 1 |
| qwen3.5:35b | gpu | instruction_following | ok | passed | all rules passed | 1.269 | 43.36 | 0 |
| qwen3.5:35b | gpu | summarization | ok | NA | manual review | 1.508 | 42.44 | 0 |
| qwen3.5:35b | gpu | hallucination_resistance | ok | NA | manual review | 1.507 | 42.3 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 233.284 | 1.54 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_top_k | ok | passed | all cases passed | 141.131 | 1.57 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 49.206 | 1.61 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_palindrome | ok | passed | all cases passed | 105.264 | 1.55 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 22.409 | 1.64 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | summarization | ok | NA | manual review | 37.295 | 1.61 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | hallucination_resistance | ok | NA | manual review | 34.036 | 1.6 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 47.598 | 6.72 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_top_k | ok | passed | all cases passed | 37.204 | 6.55 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 11.123 | 5.58 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_palindrome | ok | passed | all cases passed | 28.85 | 5.31 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 5.866 | 5.57 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | summarization | ok | NA | manual review | 8.935 | 5.36 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | hallucination_resistance | ok | NA | manual review | 8.119 | 6.29 | 0 |

## Incomplete runs and errors

| Model | Mode | Case | Reason |
|---|---|---|---|
| llama3.2:1b | cpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| llama3.2:1b | gpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| qwen3.5:35b | cpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |
| qwen3.5:35b | gpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |

Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.
