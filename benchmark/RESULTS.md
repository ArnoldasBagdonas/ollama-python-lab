# Complete Ollama model benchmark

Generated: 2026-12-12T12:59:38+02:00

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
| gemma3:270m-it-qat | cpu | Q4_0 | complete | 0/5 | 0.68 | 159.67 | 0.0 | 1.701 | 0.976 |
| gemma3:270m-it-qat | gpu | Q4_0 | complete | 0/5 | 0.41 | 256.15 | 100.0 | 1.635 | 0.974 |
| qwen2.5:0.5b-instruct | cpu | Q4_K_M | complete | 0/5 | 0.89 | 85.26 | 0.0 | 2.582 | 0.974 |
| qwen2.5:0.5b-instruct | gpu | Q4_K_M | complete | 0/5 | 0.35 | 181.31 | 100.0 | 2.027 | 0.973 |
| llama3.2:1b | cpu | Q8_0 | incomplete | 1/5 | 2.69 | 30.02 | 0.0 | 4.051 | 0.973 |
| llama3.2:1b | gpu | Q8_0 | incomplete | 1/5 | 0.68 | 98.7 | 100.0 | 1.982 | 0.973 |
| llama3.2:3b | cpu | Q4_K_M | complete | 1/5 | 3.75 | 19.55 | 0.0 | 7.347 | 0.973 |
| llama3.2:3b | gpu | Q4_K_M | complete | 2/5 | 0.96 | 61.72 | 100.0 | 2.22 | 0.973 |
| qwen2.5-coder:3b | cpu | Q4_K_M | complete | 1/5 | 3.36 | 20.18 | 0.0 | 4.814 | 0.972 |
| qwen2.5-coder:3b | gpu | Q4_K_M | complete | 1/5 | 1.42 | 60.66 | 100.0 | 2.086 | 0.972 |
| qwen3:4b | cpu | Q4_K_M | complete | 0/5 | 17.49 | 15.05 | 0.0 | 8.867 | 0.972 |
| qwen3:4b | gpu | Q4_K_M | complete | 0/5 | 5.03 | 53.48 | 100.0 | 2.324 | 0.972 |
| gemma3:4b | cpu | Q4_K_M | complete | 2/5 | 3.2 | 19.58 | 0.0 | 5.977 | 0.972 |
| gemma3:4b | gpu | Q4_K_M | complete | 2/5 | 1.0 | 48.27 | 100.0 | 2.272 | 0.972 |
| qwen3.5:35b | cpu | Q4_K_M | incomplete | 4/5 | 6.53 | 17.12 | 0.0 | 23.712 | 0.987 |
| qwen3.5:35b | gpu | Q4_K_M | incomplete | 4/5 | 2.49 | 40.11 | 100.0 | 3.184 | 0.985 |
| llama3.3:70b-instruct-q2_K | cpu | Q2_K | complete | 3/5 | 49.6 | 1.66 | 0.0 | 30.977 | 7.353 |
| llama3.3:70b-instruct-q2_K | gpu | Q2_K | complete | 3/5 | 12.07 | 5.49 | 100.0 | 2.571 | 1.103 |
| qwen3.6:35b-a3b | cpu | Q4_K_M | complete | 3/5 | 5.89 | 21.59 | 0.0 | 24.495 | 1.091 |
| qwen3.6:35b-a3b | gpu | Q4_K_M | complete | 3/5 | 1.8 | 63.96 | 100.0 | 3.2 | 1.089 |
| qwen3.8:27b | cpu | Q4_K_M | complete | 4/5 | 26.15 | 6.69 | 0.0 | 23.765 | 1.089 |
| qwen3.8:27b | gpu | Q4_K_M | complete | 4/5 | 4.75 | 30.27 | 100.0 | 5.092 | 1.087 |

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
| qwen3.6:35b-a3b | a7eb95c53bcf96b4bdd008d0fab4a5dac88047d9c1a7a9ab88ed453423fbd87c |
| qwen3.8:27b | aaee06c39dcf2437cde036998d960e1fc1494b8191be7cc9657d01e509097813 |

## GPU generation speedup

| Model | Median GPU/CPU tokens per second |
|---|---|
| gemma3:270m-it-qat | 1.67× |
| qwen2.5:0.5b-instruct | 2.10× |
| llama3.2:1b | 3.30× |
| llama3.2:3b | 3.19× |
| qwen2.5-coder:3b | 2.99× |
| qwen3:4b | 3.57× |
| gemma3:4b | 2.47× |
| qwen3.5:35b | 2.37× |
| llama3.3:70b-instruct-q2_K | 3.52× |
| qwen3.6:35b-a3b | 2.91× |
| qwen3.8:27b | 4.50× |

## Task results

| Model | Mode | Case | Run | Test | Observation | Latency s | Tokens/s | Tool calls |
|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.763 | 150.6 | 0 |
| gemma3:270m-it-qat | cpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.861 | 156.69 | 0 |
| gemma3:270m-it-qat | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.684 | 161.35 | 0 |
| gemma3:270m-it-qat | cpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.377 | 167.08 | 0 |
| gemma3:270m-it-qat | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.165 | 161.14 | 0 |
| gemma3:270m-it-qat | cpu | summarization | ok | NA | manual review | 0.325 | 159.67 | 0 |
| gemma3:270m-it-qat | cpu | hallucination_resistance | ok | NA | manual review | 1.73 | 151.61 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.035 | 266.04 | 0 |
| gemma3:270m-it-qat | gpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [('a', 2), ('b', 3), ('c', 1)]; case 2: expected ['a', 'z'], got [('a', 2), ('z', 2)];  | 0.501 | 273.26 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.414 | 278.76 | 0 |
| gemma3:270m-it-qat | gpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.237 | 250.98 | 0 |
| gemma3:270m-it-qat | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.173 | 256.15 | 0 |
| gemma3:270m-it-qat | gpu | summarization | ok | NA | manual review | 0.22 | 247.34 | 0 |
| gemma3:270m-it-qat | gpu | hallucination_resistance | ok | NA | manual review | 0.64 | 253.63 | 0 |
| qwen2.5:0.5b-instruct | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.137 | 90.93 | 0 |
| qwen2.5:0.5b-instruct | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 1.109 | 93.46 | 1 |
| qwen2.5:0.5b-instruct | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.894 | 87.84 | 1 |
| qwen2.5:0.5b-instruct | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.61 | 85.26 | 0 |
| qwen2.5:0.5b-instruct | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.908 | 81.43 | 0 |
| qwen2.5:0.5b-instruct | cpu | summarization | ok | NA | manual review | 0.63 | 83.79 | 0 |
| qwen2.5:0.5b-instruct | cpu | hallucination_resistance | ok | NA | manual review | 0.795 | 85.05 | 0 |
| qwen2.5:0.5b-instruct | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.628 | 174.27 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.479 | 160.56 | 1 |
| qwen2.5:0.5b-instruct | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.328 | 181.31 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.237 | 179.18 | 0 |
| qwen2.5:0.5b-instruct | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.436 | 185.96 | 0 |
| qwen2.5:0.5b-instruct | gpu | summarization | ok | NA | manual review | 0.264 | 188.03 | 0 |
| qwen2.5:0.5b-instruct | gpu | hallucination_resistance | ok | NA | manual review | 0.35 | 183.28 | 0 |
| llama3.2:1b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 3.223 | 30.53 | 1 |
| llama3.2:1b | cpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 5.149 | 29.19 | 0 |
| llama3.2:1b | cpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 4.541 | — | 6 |
| llama3.2:1b | cpu | programming_palindrome | ok | passed | all cases passed | 7.137 | 29.28 | 1 |
| llama3.2:1b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.151 | 30.19 | 0 |
| llama3.2:1b | cpu | summarization | ok | NA | manual review | 1.537 | 29.98 | 0 |
| llama3.2:1b | cpu | hallucination_resistance | ok | NA | manual review | 1.933 | 30.05 | 0 |
| llama3.2:1b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 0.702 | 98.56 | 1 |
| llama3.2:1b | gpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 1.503 | 96.4 | 0 |
| llama3.2:1b | gpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 1.283 | — | 6 |
| llama3.2:1b | gpu | programming_palindrome | ok | passed | all cases passed | 1.991 | 96.53 | 1 |
| llama3.2:1b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.66 | 99.19 | 0 |
| llama3.2:1b | gpu | summarization | ok | NA | manual review | 0.43 | 98.85 | 0 |
| llama3.2:1b | gpu | hallucination_resistance | ok | NA | manual review | 0.649 | 99.25 | 0 |
| llama3.2:3b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 5.078 | 20.14 | 1 |
| llama3.2:3b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.367 | 18.76 | 0 |
| llama3.2:3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.923 | 20.09 | 1 |
| llama3.2:3b | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 3.746 | 19.1 | 0 |
| llama3.2:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.032 | 19.37 | 0 |
| llama3.2:3b | cpu | summarization | ok | NA | manual review | 2.602 | 19.85 | 0 |
| llama3.2:3b | cpu | hallucination_resistance | ok | NA | manual review | 5.796 | 19.55 | 0 |
| llama3.2:3b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 1.432 | 61.65 | 1 |
| llama3.2:3b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 1.547 | 62.33 | 0 |
| llama3.2:3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 0.897 | 61.25 | 1 |
| llama3.2:3b | gpu | programming_palindrome | ok | passed | all cases passed | 2.766 | 62.24 | 1 |
| llama3.2:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.96 | 61.72 | 0 |
| llama3.2:3b | gpu | summarization | ok | NA | manual review | 0.807 | 61.13 | 0 |
| llama3.2:3b | gpu | hallucination_resistance | ok | NA | manual review | 0.833 | 62.95 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 3.153 | 20.04 | 0 |
| qwen2.5-coder:3b | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 14.117 | 19.63 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_discount | ok | failed | invalid answer: 'total' | 1.99 | 20.21 | 0 |
| qwen2.5-coder:3b | cpu | programming_palindrome | ok | passed | all cases passed | 7.58 | 19.97 | 0 |
| qwen2.5-coder:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.364 | 20.18 | 0 |
| qwen2.5-coder:3b | cpu | summarization | ok | NA | manual review | 3.034 | 20.55 | 0 |
| qwen2.5-coder:3b | cpu | hallucination_resistance | ok | NA | manual review | 3.482 | 20.19 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 0.881 | 59.99 | 0 |
| qwen2.5-coder:3b | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 4.426 | 60.66 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.616 | 61.68 | 0 |
| qwen2.5-coder:3b | gpu | programming_palindrome | ok | passed | all cases passed | 2.407 | 59.6 | 0 |
| qwen2.5-coder:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.715 | 60.11 | 0 |
| qwen2.5-coder:3b | gpu | summarization | ok | NA | manual review | 1.417 | 60.68 | 0 |
| qwen2.5-coder:3b | gpu | hallucination_resistance | ok | NA | manual review | 1.062 | 61.36 | 0 |
| qwen3:4b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 19.913 | 14.29 | 0 |
| qwen3:4b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 19.533 | 14.15 | 0 |
| qwen3:4b | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 16.001 | 16.72 | 0 |
| qwen3:4b | cpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 18.072 | 14.92 | 0 |
| qwen3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 17.486 | 15.05 | 0 |
| qwen3:4b | cpu | summarization | ok | NA | manual review | 13.63 | 19.38 | 0 |
| qwen3:4b | cpu | hallucination_resistance | ok | NA | manual review | 13.525 | 19.44 | 0 |
| qwen3:4b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 5.134 | 53.4 | 0 |
| qwen3:4b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.148 | 53.3 | 0 |
| qwen3:4b | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 5.156 | 53.48 | 0 |
| qwen3:4b | gpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 5.026 | 53.27 | 0 |
| qwen3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 4.941 | 53.71 | 0 |
| qwen3:4b | gpu | summarization | ok | NA | manual review | 4.896 | 53.86 | 0 |
| qwen3:4b | gpu | hallucination_resistance | ok | NA | manual review | 4.857 | 54.16 | 0 |
| gemma3:4b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 173, 'non_defective_unreserved': 113} | 2.567 | 19.96 | 0 |
| gemma3:4b | cpu | programming_top_k | ok | passed | all cases passed | 8.526 | 19.18 | 0 |
| gemma3:4b | cpu | reasoning_discount | ok | failed | expected {'total': 91.8}; got {'total': 34.38} | 1.504 | 19.58 | 0 |
| gemma3:4b | cpu | programming_palindrome | ok | passed | all cases passed | 9.299 | 19.06 | 0 |
| gemma3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.196 | 19.95 | 0 |
| gemma3:4b | cpu | summarization | ok | NA | manual review | 2.41 | 20.09 | 0 |
| gemma3:4b | cpu | hallucination_resistance | ok | NA | manual review | 3.3 | 19.53 | 0 |
| gemma3:4b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 178, 'non_defective_unreserved': 112} | 0.772 | 55.13 | 0 |
| gemma3:4b | gpu | programming_top_k | ok | passed | all cases passed | 3.329 | 47.6 | 0 |
| gemma3:4b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.669 | 43.78 | 0 |
| gemma3:4b | gpu | programming_palindrome | ok | passed | all cases passed | 2.223 | 45.24 | 0 |
| gemma3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.251 | 48.94 | 0 |
| gemma3:4b | gpu | summarization | ok | NA | manual review | 0.778 | 49.98 | 0 |
| gemma3:4b | gpu | hallucination_resistance | ok | NA | manual review | 0.996 | 48.27 | 0 |
| qwen3.5:35b | cpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 19.443 | — | 6 |
| qwen3.5:35b | cpu | programming_top_k | ok | passed | all cases passed | 16.766 | 16.8 | 1 |
| qwen3.5:35b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 8.606 | 15.03 | 1 |
| qwen3.5:35b | cpu | programming_palindrome | ok | passed | all cases passed | 11.245 | 17.0 | 1 |
| qwen3.5:35b | cpu | instruction_following | ok | passed | all rules passed | 3.397 | 17.54 | 0 |
| qwen3.5:35b | cpu | summarization | ok | NA | manual review | 3.923 | 17.44 | 0 |
| qwen3.5:35b | cpu | hallucination_resistance | ok | NA | manual review | 4.452 | 17.25 | 0 |
| qwen3.5:35b | gpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 9.445 | — | 6 |
| qwen3.5:35b | gpu | programming_top_k | ok | passed | all cases passed | 6.652 | 38.55 | 1 |
| qwen3.5:35b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 3.276 | 40.03 | 1 |
| qwen3.5:35b | gpu | programming_palindrome | ok | passed | all cases passed | 4.574 | 40.19 | 1 |
| qwen3.5:35b | gpu | instruction_following | ok | passed | all rules passed | 1.594 | 41.91 | 0 |
| qwen3.5:35b | gpu | summarization | ok | NA | manual review | 1.676 | 41.46 | 0 |
| qwen3.5:35b | gpu | hallucination_resistance | ok | NA | manual review | 1.703 | 39.06 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 226.363 | 1.66 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_top_k | ok | passed | all cases passed | 144.606 | 1.51 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 49.598 | 1.56 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_palindrome | ok | passed | all cases passed | 99.498 | 1.67 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 23.543 | 1.56 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | summarization | ok | NA | manual review | 36.077 | 1.68 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | hallucination_resistance | ok | NA | manual review | 29.494 | 1.82 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 51.501 | 6.58 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_top_k | ok | passed | all cases passed | 42.442 | 6.7 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 12.074 | 5.79 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_palindrome | ok | passed | all cases passed | 33.332 | 5.13 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 6.83 | 5.49 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | summarization | ok | NA | manual review | 9.42 | 5.35 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | hallucination_resistance | ok | NA | manual review | 9.936 | 5.29 | 0 |
| qwen3.6:35b-a3b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 15.693 | 22.68 | 0 |
| qwen3.6:35b-a3b | cpu | programming_top_k | ok | passed | all cases passed | 9.934 | 21.59 | 0 |
| qwen3.6:35b-a3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 10.053 | 24.44 | 3 |
| qwen3.6:35b-a3b | cpu | programming_palindrome | ok | passed | all cases passed | 5.894 | 25.84 | 0 |
| qwen3.6:35b-a3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.263 | 17.66 | 0 |
| qwen3.6:35b-a3b | cpu | summarization | ok | NA | manual review | 3.004 | 19.42 | 0 |
| qwen3.6:35b-a3b | cpu | hallucination_resistance | ok | NA | manual review | 3.157 | 20.36 | 0 |
| qwen3.6:35b-a3b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.695 | 66.06 | 0 |
| qwen3.6:35b-a3b | gpu | programming_top_k | ok | passed | all cases passed | 3.005 | 63.96 | 0 |
| qwen3.6:35b-a3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 3.776 | 73.11 | 3 |
| qwen3.6:35b-a3b | gpu | programming_palindrome | ok | passed | all cases passed | 1.8 | 68.42 | 0 |
| qwen3.6:35b-a3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.231 | 55.0 | 0 |
| qwen3.6:35b-a3b | gpu | summarization | ok | NA | manual review | 1.196 | 54.6 | 0 |
| qwen3.6:35b-a3b | gpu | hallucination_resistance | ok | NA | manual review | 1.242 | 57.19 | 0 |
| qwen3.8:27b | cpu | reasoning_warehouse | ok | passed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 108} | 53.623 | 7.15 | 5 |
| qwen3.8:27b | cpu | programming_top_k | ok | passed | all cases passed | 41.622 | 6.85 | 1 |
| qwen3.8:27b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 26.154 | 6.93 | 1 |
| qwen3.8:27b | cpu | programming_palindrome | ok | passed | all cases passed | 33.178 | 6.69 | 1 |
| qwen3.8:27b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 16.805 | 4.05 | 0 |
| qwen3.8:27b | cpu | summarization | ok | NA | manual review | 16.138 | 4.27 | 0 |
| qwen3.8:27b | cpu | hallucination_resistance | ok | NA | manual review | 18.243 | 4.58 | 0 |
| qwen3.8:27b | gpu | reasoning_warehouse | ok | passed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 108} | 11.808 | 31.28 | 5 |
| qwen3.8:27b | gpu | programming_top_k | ok | passed | all cases passed | 8.668 | 30.27 | 1 |
| qwen3.8:27b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 4.751 | 32.12 | 1 |
| qwen3.8:27b | gpu | programming_palindrome | ok | passed | all cases passed | 6.473 | 30.3 | 1 |
| qwen3.8:27b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.195 | 18.21 | 0 |
| qwen3.8:27b | gpu | summarization | ok | NA | manual review | 3.38 | 14.62 | 0 |
| qwen3.8:27b | gpu | hallucination_resistance | ok | NA | manual review | 3.886 | 20.7 | 0 |

## Incomplete runs and errors

| Model | Mode | Case | Reason |
|---|---|---|---|
| llama3.2:1b | cpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| llama3.2:1b | gpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| qwen3.5:35b | cpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |
| qwen3.5:35b | gpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |

Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.
