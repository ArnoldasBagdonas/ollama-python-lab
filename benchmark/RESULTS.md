# Complete Ollama model benchmark

Generated: 2026-12-12T02:09:24+02:00

## Host and run configuration

| Item | Value |
|---|---|
| CPU | AMD RYZEN AI MAX+ 388 w/ Radeon 8060S |
| Logical CPU threads | 16 |
| RAM reported by Linux | 61.1 GiB (65.6 GB) |
| GPU | PCI 1002:1586 (card1) |
| Host kernel | 7.0.0-44-generic |
| Swap configured | 8.0 GiB |
| Ollama version | 0.40.22 |
| Context window | 32,768 tokens |
| Maximum generated tokens | 256 |
| Temperature / seed / thinking | 0 / 42 / false |
| Execution mode | both |

The initial warmup is excluded from case latency; any later load during a case remains included. GPU placement is the model's resident memory share, not live GPU utilization. RAM and swap are host-wide measurements.

## Model results

| Model | Mode | Quantization | Run | Passed/graded | Median latency s | Median tokens/s | GPU % | Peak host RAM GiB | Peak host swap GiB |
|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | Q4_0 | complete | 0/5 | 0.69 | 163.06 | 0.0 | 11.39 | 0.399 |
| gemma3:270m-it-qat | gpu | Q4_0 | complete | 0/5 | 0.44 | 267.37 | 100.0 | 11.625 | 0.399 |
| qwen2.5:0.5b-instruct | cpu | Q4_K_M | complete | 0/5 | 0.71 | 101.7 | 0.0 | 11.662 | 0.399 |
| qwen2.5:0.5b-instruct | gpu | Q4_K_M | complete | 0/5 | 0.27 | 235.12 | 100.0 | 11.879 | 0.399 |
| llama3.2:1b | cpu | Q8_0 | incomplete | 1/5 | 2.16 | 35.39 | 0.0 | 13.177 | 0.399 |
| llama3.2:1b | gpu | Q8_0 | incomplete | 1/5 | 0.54 | 126.76 | 100.0 | 13.579 | 0.399 |
| llama3.2:3b | cpu | Q4_K_M | complete | 1/5 | 3.06 | 23.57 | 0.0 | 16.436 | 0.399 |
| llama3.2:3b | gpu | Q4_K_M | complete | 2/5 | 0.75 | 77.56 | 100.0 | 16.836 | 0.399 |
| qwen2.5-coder:3b | cpu | Q4_K_M | complete | 1/5 | 2.66 | 25.3 | 0.0 | 13.933 | 0.399 |
| qwen2.5-coder:3b | gpu | Q4_K_M | complete | 1/5 | 1.12 | 79.56 | 100.0 | 14.062 | 0.399 |
| qwen3:4b | cpu | Q4_K_M | complete | 0/5 | 13.4 | 19.74 | 0.0 | 17.882 | 0.399 |
| qwen3:4b | gpu | Q4_K_M | complete | 0/5 | 4.4 | 60.48 | 100.0 | 18.306 | 0.399 |
| gemma3:4b | cpu | Q4_K_M | complete | 2/5 | 3.29 | 19.13 | 0.0 | 14.966 | 0.399 |
| gemma3:4b | gpu | Q4_K_M | complete | 2/5 | 0.77 | 56.97 | 100.0 | 15.384 | 0.399 |
| qwen3.5:35b | cpu | Q4_K_M | incomplete | 4/5 | 5.02 | 21.5 | 0.0 | 30.589 | 3.269 |
| qwen3.5:35b | gpu | Q4_K_M | incomplete | 4/5 | 1.69 | 54.11 | 100.0 | 29.15 | 4.735 |
| llama3.3:70b-instruct-q2_K | cpu | Q2_K | complete | 3/5 | 39.58 | 1.77 | 0.0 | 41.529 | 4.84 |
| llama3.3:70b-instruct-q2_K | gpu | Q2_K | complete | 3/5 | 13.09 | 4.08 | 79.7 | 36.122 | 6.467 |
| qwen3.6:35b-a3b | cpu | Q4_K_M | complete | 3/5 | 5.27 | 24.6 | 0.0 | 29.136 | 4.818 |
| qwen3.6:35b-a3b | gpu | Q4_K_M | complete | 3/5 | 1.78 | 71.01 | 100.0 | 29.739 | 4.832 |
| qwen3.8:27b | cpu | Q4_K_M | complete | 4/5 | 22.34 | 7.21 | 0.0 | 28.644 | 4.703 |
| qwen3.8:27b | gpu | Q4_K_M | complete | 4/5 | 4.46 | 27.25 | 100.0 | 28.433 | 4.836 |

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
| gemma3:270m-it-qat | 1.70× |
| qwen2.5:0.5b-instruct | 2.30× |
| llama3.2:1b | 3.64× |
| llama3.2:3b | 3.32× |
| qwen2.5-coder:3b | 3.15× |
| qwen3:4b | 3.03× |
| gemma3:4b | 2.91× |
| qwen3.5:35b | 2.52× |
| llama3.3:70b-instruct-q2_K | 2.31× |
| qwen3.6:35b-a3b | 2.86× |
| qwen3.8:27b | 3.74× |

## Task results

| Model | Mode | Case | Run | Test | Observation | Latency s | Tokens/s | Tool calls |
|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.732 | 152.15 | 0 |
| gemma3:270m-it-qat | cpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.851 | 153.81 | 0 |
| gemma3:270m-it-qat | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.69 | 156.29 | 0 |
| gemma3:270m-it-qat | cpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.327 | 167.29 | 0 |
| gemma3:270m-it-qat | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.15 | 165.52 | 0 |
| gemma3:270m-it-qat | cpu | summarization | ok | NA | manual review | 0.31 | 163.06 | 0 |
| gemma3:270m-it-qat | cpu | hallucination_resistance | ok | NA | manual review | 1.532 | 171.12 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.927 | 282.63 | 0 |
| gemma3:270m-it-qat | gpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.524 | 261.64 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.439 | 268.69 | 0 |
| gemma3:270m-it-qat | gpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.228 | 267.37 | 0 |
| gemma3:270m-it-qat | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.089 | 288.1 | 0 |
| gemma3:270m-it-qat | gpu | summarization | ok | NA | manual review | 0.192 | 261.67 | 0 |
| gemma3:270m-it-qat | gpu | hallucination_resistance | ok | NA | manual review | 0.65 | 258.45 | 0 |
| qwen2.5:0.5b-instruct | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 1.08 | 98.67 | 0 |
| qwen2.5:0.5b-instruct | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.981 | 99.95 | 1 |
| qwen2.5:0.5b-instruct | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.743 | 101.23 | 1 |
| qwen2.5:0.5b-instruct | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.47 | 101.7 | 0 |
| qwen2.5:0.5b-instruct | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.709 | 102.26 | 0 |
| qwen2.5:0.5b-instruct | cpu | summarization | ok | NA | manual review | 0.505 | 103.7 | 0 |
| qwen2.5:0.5b-instruct | cpu | hallucination_resistance | ok | NA | manual review | 0.646 | 103.18 | 0 |
| qwen2.5:0.5b-instruct | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.378 | 238.42 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.392 | 222.55 | 1 |
| qwen2.5:0.5b-instruct | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.252 | 235.12 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 0.206 | 228.68 | 0 |
| qwen2.5:0.5b-instruct | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.303 | 234.74 | 0 |
| qwen2.5:0.5b-instruct | gpu | summarization | ok | NA | manual review | 0.215 | 236.41 | 0 |
| qwen2.5:0.5b-instruct | gpu | hallucination_resistance | ok | NA | manual review | 0.269 | 240.2 | 0 |
| llama3.2:1b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 3954, 'non_defective_unreserved': 1910} | 2.534 | 34.36 | 1 |
| llama3.2:1b | cpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 4.173 | 35.45 | 0 |
| llama3.2:1b | cpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 3.766 | — | 6 |
| llama3.2:1b | cpu | programming_palindrome | ok | passed | all cases passed | 5.596 | 36.55 | 1 |
| llama3.2:1b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.79 | 35.32 | 0 |
| llama3.2:1b | cpu | summarization | ok | NA | manual review | 1.279 | 35.03 | 0 |
| llama3.2:1b | cpu | hallucination_resistance | ok | NA | manual review | 1.597 | 35.58 | 0 |
| llama3.2:1b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 5724, 'non_defective_unreserved': 1872} | 0.587 | 128.36 | 1 |
| llama3.2:1b | gpu | programming_top_k | ok | failed | SyntaxError: '{' was never closed (<model-output>, line 1) | 1.263 | 115.56 | 0 |
| llama3.2:1b | gpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 1.021 | — | 6 |
| llama3.2:1b | gpu | programming_palindrome | ok | passed | all cases passed | 1.568 | 125.13 | 1 |
| llama3.2:1b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.501 | 125.15 | 0 |
| llama3.2:1b | gpu | summarization | ok | NA | manual review | 0.336 | 130.67 | 0 |
| llama3.2:1b | gpu | hallucination_resistance | ok | NA | manual review | 0.49 | 134.29 | 0 |
| llama3.2:3b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 4.269 | 21.95 | 1 |
| llama3.2:3b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 4.243 | 23.57 | 0 |
| llama3.2:3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.442 | 22.28 | 1 |
| llama3.2:3b | cpu | programming_palindrome | ok | failed | KeyError: 'is_palindrome' | 3.059 | 23.02 | 0 |
| llama3.2:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.409 | 24.11 | 0 |
| llama3.2:3b | cpu | summarization | ok | NA | manual review | 2.093 | 24.22 | 0 |
| llama3.2:3b | cpu | hallucination_resistance | ok | NA | manual review | 4.464 | 25.27 | 0 |
| llama3.2:3b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 1.21 | 69.01 | 1 |
| llama3.2:3b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 1.259 | 78.3 | 0 |
| llama3.2:3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 0.718 | 76.42 | 1 |
| llama3.2:3b | gpu | programming_palindrome | ok | passed | all cases passed | 2.267 | 77.56 | 1 |
| llama3.2:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.747 | 77.52 | 0 |
| llama3.2:3b | gpu | summarization | ok | NA | manual review | 0.618 | 81.25 | 0 |
| llama3.2:3b | gpu | hallucination_resistance | ok | NA | manual review | 0.662 | 81.33 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 2.547 | 22.79 | 0 |
| qwen2.5-coder:3b | cpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 10.885 | 25.47 | 0 |
| qwen2.5-coder:3b | cpu | reasoning_discount | ok | failed | invalid answer: 'total' | 1.663 | 23.31 | 0 |
| qwen2.5-coder:3b | cpu | programming_palindrome | ok | passed | all cases passed | 5.999 | 25.17 | 0 |
| qwen2.5-coder:3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.657 | 25.34 | 0 |
| qwen2.5-coder:3b | cpu | summarization | ok | NA | manual review | 2.445 | 25.3 | 0 |
| qwen2.5-coder:3b | cpu | hallucination_resistance | ok | NA | manual review | 2.702 | 25.86 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 0.697 | 71.8 | 0 |
| qwen2.5-coder:3b | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 3.441 | 79.56 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.52 | 73.85 | 0 |
| qwen2.5-coder:3b | gpu | programming_palindrome | ok | passed | all cases passed | 1.851 | 80.48 | 0 |
| qwen2.5-coder:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.125 | 76.25 | 0 |
| qwen2.5-coder:3b | gpu | summarization | ok | NA | manual review | 1.161 | 82.38 | 0 |
| qwen2.5-coder:3b | gpu | hallucination_resistance | ok | NA | manual review | 0.813 | 81.53 | 0 |
| qwen3:4b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 14.622 | 19.39 | 0 |
| qwen3:4b | cpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 14.16 | 19.53 | 0 |
| qwen3:4b | cpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 13.401 | 19.74 | 0 |
| qwen3:4b | cpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 13.873 | 19.67 | 0 |
| qwen3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 12.953 | 20.3 | 0 |
| qwen3:4b | cpu | summarization | ok | NA | manual review | 13.006 | 20.27 | 0 |
| qwen3:4b | cpu | hallucination_resistance | ok | NA | manual review | 12.938 | 20.3 | 0 |
| qwen3:4b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.642 | 59.02 | 0 |
| qwen3:4b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 4.575 | 59.47 | 0 |
| qwen3:4b | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.399 | 59.87 | 0 |
| qwen3:4b | gpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 4.464 | 60.48 | 0 |
| qwen3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 4.337 | 60.5 | 0 |
| qwen3:4b | gpu | summarization | ok | NA | manual review | 4.295 | 61.24 | 0 |
| qwen3:4b | gpu | hallucination_resistance | ok | NA | manual review | 4.18 | 61.4 | 0 |
| gemma3:4b | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 173, 'non_defective_unreserved': 113} | 2.66 | 17.95 | 0 |
| gemma3:4b | cpu | programming_top_k | ok | passed | all cases passed | 8.228 | 19.89 | 0 |
| gemma3:4b | cpu | reasoning_discount | ok | failed | expected {'total': 91.8}; got {'total': 34.38} | 1.549 | 18.43 | 0 |
| gemma3:4b | cpu | programming_palindrome | ok | passed | all cases passed | 8.835 | 20.13 | 0 |
| gemma3:4b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.285 | 19.13 | 0 |
| gemma3:4b | cpu | summarization | ok | NA | manual review | 2.543 | 18.56 | 0 |
| gemma3:4b | cpu | hallucination_resistance | ok | NA | manual review | 3.342 | 19.17 | 0 |
| gemma3:4b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 178, 'non_defective_unreserved': 112} | 0.77 | 50.18 | 0 |
| gemma3:4b | gpu | programming_top_k | ok | passed | all cases passed | 2.85 | 56.97 | 0 |
| gemma3:4b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.503 | 53.65 | 0 |
| gemma3:4b | gpu | programming_palindrome | ok | passed | all cases passed | 1.724 | 57.37 | 0 |
| gemma3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.049 | 56.13 | 0 |
| gemma3:4b | gpu | summarization | ok | NA | manual review | 0.634 | 58.39 | 0 |
| gemma3:4b | gpu | hallucination_resistance | ok | NA | manual review | 0.613 | 58.55 | 0 |
| qwen3.5:35b | cpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 15.667 | — | 6 |
| qwen3.5:35b | cpu | programming_top_k | ok | passed | all cases passed | 13.363 | 20.38 | 1 |
| qwen3.5:35b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 6.684 | 19.53 | 1 |
| qwen3.5:35b | cpu | programming_palindrome | ok | passed | all cases passed | 8.646 | 21.72 | 1 |
| qwen3.5:35b | cpu | instruction_following | ok | passed | all rules passed | 2.579 | 21.33 | 0 |
| qwen3.5:35b | cpu | summarization | ok | NA | manual review | 3.01 | 21.68 | 0 |
| qwen3.5:35b | cpu | hallucination_resistance | ok | NA | manual review | 3.346 | 22.08 | 0 |
| qwen3.5:35b | gpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 5.886 | — | 6 |
| qwen3.5:35b | gpu | programming_top_k | ok | passed | all cases passed | 5.063 | 53.74 | 1 |
| qwen3.5:35b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.142 | 54.7 | 1 |
| qwen3.5:35b | gpu | programming_palindrome | ok | passed | all cases passed | 3.218 | 54.01 | 1 |
| qwen3.5:35b | gpu | instruction_following | ok | passed | all rules passed | 1.041 | 54.35 | 0 |
| qwen3.5:35b | gpu | summarization | ok | NA | manual review | 1.236 | 53.9 | 0 |
| qwen3.5:35b | gpu | hallucination_resistance | ok | NA | manual review | 1.245 | 54.21 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 105} | 203.352 | 1.71 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_top_k | ok | passed | all cases passed | 118.831 | 1.73 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 39.579 | 1.8 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | programming_palindrome | ok | passed | all cases passed | 88.502 | 1.74 | 1 |
| llama3.3:70b-instruct-q2_K | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 18.77 | 1.81 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | summarization | ok | NA | manual review | 32.759 | 1.77 | 0 |
| llama3.3:70b-instruct-q2_K | cpu | hallucination_resistance | ok | NA | manual review | 29.589 | 1.77 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 72} | 82.854 | 3.96 | 4 |
| llama3.3:70b-instruct-q2_K | gpu | programming_top_k | ok | passed | all cases passed | 48.356 | 4.01 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 13.09 | 4.17 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_palindrome | ok | passed | all cases passed | 33.55 | 4.01 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 7.501 | 4.16 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | summarization | ok | NA | manual review | 11.614 | 4.09 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | hallucination_resistance | ok | NA | manual review | 12.363 | 4.08 | 0 |
| qwen3.6:35b-a3b | cpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 12.599 | 25.8 | 0 |
| qwen3.6:35b-a3b | cpu | programming_top_k | ok | passed | all cases passed | 8.548 | 24.6 | 0 |
| qwen3.6:35b-a3b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 8.374 | 28.87 | 3 |
| qwen3.6:35b-a3b | cpu | programming_palindrome | ok | passed | all cases passed | 5.274 | 27.45 | 0 |
| qwen3.6:35b-a3b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 2.848 | 19.34 | 0 |
| qwen3.6:35b-a3b | cpu | summarization | ok | NA | manual review | 2.721 | 20.16 | 0 |
| qwen3.6:35b-a3b | cpu | hallucination_resistance | ok | NA | manual review | 2.808 | 21.89 | 0 |
| qwen3.6:35b-a3b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 4.036 | 78.67 | 0 |
| qwen3.6:35b-a3b | gpu | programming_top_k | ok | passed | all cases passed | 3.116 | 71.01 | 0 |
| qwen3.6:35b-a3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 3.184 | 77.93 | 3 |
| qwen3.6:35b-a3b | gpu | programming_palindrome | ok | passed | all cases passed | 1.784 | 76.48 | 0 |
| qwen3.6:35b-a3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 1.083 | 55.38 | 0 |
| qwen3.6:35b-a3b | gpu | summarization | ok | NA | manual review | 1.049 | 59.5 | 0 |
| qwen3.6:35b-a3b | gpu | hallucination_resistance | ok | NA | manual review | 1.079 | 61.34 | 0 |
| qwen3.8:27b | cpu | reasoning_warehouse | ok | passed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 108} | 46.974 | 7.45 | 5 |
| qwen3.8:27b | cpu | programming_top_k | ok | passed | all cases passed | 38.615 | 7.21 | 1 |
| qwen3.8:27b | cpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 22.336 | 7.49 | 1 |
| qwen3.8:27b | cpu | programming_palindrome | ok | passed | all cases passed | 30.377 | 7.28 | 1 |
| qwen3.8:27b | cpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 14.053 | 4.34 | 0 |
| qwen3.8:27b | cpu | summarization | ok | NA | manual review | 14.533 | 4.15 | 0 |
| qwen3.8:27b | cpu | hallucination_resistance | ok | NA | manual review | 17.858 | 4.59 | 0 |
| qwen3.8:27b | gpu | reasoning_warehouse | ok | passed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 108} | 11.329 | 28.01 | 5 |
| qwen3.8:27b | gpu | programming_top_k | ok | passed | all cases passed | 8.775 | 27.9 | 1 |
| qwen3.8:27b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 4.465 | 28.89 | 1 |
| qwen3.8:27b | gpu | programming_palindrome | ok | passed | all cases passed | 6.774 | 27.25 | 1 |
| qwen3.8:27b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.496 | 13.16 | 0 |
| qwen3.8:27b | gpu | summarization | ok | NA | manual review | 3.131 | 14.04 | 0 |
| qwen3.8:27b | gpu | hallucination_resistance | ok | NA | manual review | 4.175 | 17.08 | 0 |

## Incomplete runs and errors

| Model | Mode | Case | Reason |
|---|---|---|---|
| llama3.2:1b | cpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| llama3.2:1b | gpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| qwen3.5:35b | cpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |
| qwen3.5:35b | gpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |

Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.
