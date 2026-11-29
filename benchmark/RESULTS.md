# Complete Ollama model benchmark

Generated: 2026-11-29T20:56:07+02:00

## Host and run configuration

| Item | Value |
|---|---|
| CPU | AMD RYZEN AI MAX+ 388 w/ Radeon 8060S |
| Logical CPU threads | 16 |
| RAM reported by Linux | 61.1 GiB (65.6 GB) |
| GPU | Advanced Micro Devices, Inc. [AMD/ATI] Strix Halo [Radeon Graphics / Radeon 8050S Graphics / Radeon 8060S Graphics] (c2:00.0) |
| Host kernel | 7.0.0-44-generic |
| Swap configured | 8.0 GiB |
| Ollama version | 0.40.19 |
| Context window | 32,768 tokens |
| Maximum generated tokens | 256 |
| Temperature / seed / thinking | 0 / 42 / false |
| Execution mode | gpu |

The initial warmup is excluded from case latency; any later load during a case remains included. GPU placement is the model's resident memory share, not live GPU utilization. RAM and swap are host-wide measurements.

## Model results

| Model | Mode | Quantization | Run | Passed/graded | Median latency s | Median tokens/s | GPU % | Peak host RAM GiB | Peak host swap GiB |
|---|---|---|---|---|---|---|---|---|---|
| gemma3:270m-it-qat | gpu | Q4_0 | complete | 0/5 | 0.31 | 386.74 | 100.0 | 7.232 | 3.397 |
| qwen2.5:0.5b-instruct | gpu | Q4_K_M | complete | 0/5 | 0.24 | 294.82 | 100.0 | 7.655 | 3.397 |
| llama3.2:1b | gpu | Q8_0 | incomplete | 2/5 | 0.48 | 146.01 | 100.0 | 9.31 | 3.395 |
| llama3.2:3b | gpu | Q4_K_M | complete | 2/5 | 0.63 | 90.95 | 100.0 | 12.665 | 3.395 |
| qwen2.5-coder:3b | gpu | Q4_K_M | complete | 1/5 | 0.94 | 89.69 | 100.0 | 10.553 | 3.391 |
| qwen3:4b | gpu | Q4_K_M | complete | 0/5 | 3.71 | 70.77 | 100.0 | 15.126 | 3.4 |
| gemma3:4b | gpu | Q4_K_M | complete | 2/5 | 0.68 | 66.24 | 100.0 | 12.375 | 3.4 |
| qwen3.5:35b | gpu | Q4_K_M | incomplete | 4/5 | 1.62 | 53.06 | 100.0 | 29.987 | 3.446 |
| llama3.3:70b-instruct-q2_K | gpu | Q2_K | complete | 3/5 | 11.15 | 4.71 | 79.7 | 37.654 | 4.102 |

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
| gemma3:270m-it-qat | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.682 | 386.74 | 0 |
| gemma3:270m-it-qat | gpu | programming_top_k | ok | failed | case 1: expected ['b', 'a'], got [1, 2, 3]; case 2: expected ['a', 'z'], got [2, 2]; case 3: expected ['x'], got [2]; ca | 0.354 | 384.57 | 0 |
| gemma3:270m-it-qat | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.308 | 386.31 | 0 |
| gemma3:270m-it-qat | gpu | programming_palindrome | ok | failed | case 1: expected True, got False; case 4: expected True, got False | 0.157 | 391.15 | 0 |
| gemma3:270m-it-qat | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.116 | 383.96 | 0 |
| gemma3:270m-it-qat | gpu | summarization | ok | NA | no deterministic grader | 0.132 | 386.96 | 0 |
| gemma3:270m-it-qat | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.679 | 387.08 | 0 |
| qwen2.5:0.5b-instruct | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.318 | 294.93 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_top_k | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.38 | 294.6 | 1 |
| qwen2.5:0.5b-instruct | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 0.2 | 295.5 | 1 |
| qwen2.5:0.5b-instruct | gpu | programming_palindrome | ok | failed | SyntaxError: invalid syntax (<model-output>, line 1) | 0.242 | 290.49 | 1 |
| qwen2.5:0.5b-instruct | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.244 | 292.52 | 0 |
| qwen2.5:0.5b-instruct | gpu | summarization | ok | NA | no deterministic grader | 0.167 | 295.38 | 0 |
| qwen2.5:0.5b-instruct | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.215 | 294.82 | 0 |
| llama3.2:1b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 5724, 'non_defective_unreserved': 1872} | 0.507 | 148.69 | 1 |
| llama3.2:1b | gpu | programming_top_k | ok | passed | all cases passed | 1.72 | 145.8 | 1 |
| llama3.2:1b | gpu | reasoning_discount | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15' | 0.857 | — | 6 |
| llama3.2:1b | gpu | programming_palindrome | ok | passed | all cases passed | 1.294 | 146.23 | 1 |
| llama3.2:1b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.417 | 149.45 | 0 |
| llama3.2:1b | gpu | summarization | ok | NA | no deterministic grader | 0.296 | 145.0 | 0 |
| llama3.2:1b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.459 | 142.22 | 0 |
| llama3.2:3b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 60, 'non_defective_unreserved': 36} | 0.956 | 92.35 | 1 |
| llama3.2:3b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 1.691 | 89.88 | 0 |
| llama3.2:3b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 0.571 | 93.66 | 1 |
| llama3.2:3b | gpu | programming_palindrome | ok | passed | all cases passed | 1.877 | 90.95 | 1 |
| llama3.2:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.629 | 91.56 | 0 |
| llama3.2:3b | gpu | summarization | ok | NA | no deterministic grader | 0.545 | 90.67 | 0 |
| llama3.2:3b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.601 | 89.53 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_warehouse | ok | failed | invalid answer: 'remaining' | 0.549 | 89.69 | 0 |
| qwen2.5-coder:3b | gpu | programming_top_k | ok | passed | all cases passed | 1.503 | 90.38 | 0 |
| qwen2.5-coder:3b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.425 | 90.03 | 0 |
| qwen2.5-coder:3b | gpu | programming_palindrome | ok | failed | NameError: name 'check_python' is not defined | 1.283 | 88.83 | 0 |
| qwen2.5-coder:3b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.943 | 90.82 | 0 |
| qwen2.5-coder:3b | gpu | summarization | ok | NA | no deterministic grader | 1.083 | 87.12 | 0 |
| qwen2.5-coder:3b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.764 | 86.32 | 0 |
| qwen3:4b | gpu | reasoning_warehouse | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 3.775 | 72.17 | 0 |
| qwen3:4b | gpu | programming_top_k | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 3.78 | 71.24 | 0 |
| qwen3:4b | gpu | reasoning_discount | ok | failed | invalid answer: Expecting value: line 1 column 1 (char 0) | 3.694 | 71.21 | 0 |
| qwen3:4b | gpu | programming_palindrome | ok | failed | SyntaxError: unterminated string literal (detected at line 1) (<model-output>, line 1) | 3.767 | 70.65 | 0 |
| qwen3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 3.706 | 70.77 | 0 |
| qwen3:4b | gpu | summarization | ok | NA | no deterministic grader | 3.715 | 70.69 | 0 |
| qwen3:4b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 3.634 | 69.87 | 0 |
| gemma3:4b | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 178, 'non_defective_unreserved': 112} | 0.55 | 70.33 | 0 |
| gemma3:4b | gpu | programming_top_k | ok | passed | all cases passed | 2.648 | 64.47 | 0 |
| gemma3:4b | gpu | reasoning_discount | ok | failed | invalid answer: 'total' | 0.384 | 67.91 | 0 |
| gemma3:4b | gpu | programming_palindrome | ok | passed | all cases passed | 2.187 | 64.51 | 0 |
| gemma3:4b | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 0.889 | 65.48 | 0 |
| gemma3:4b | gpu | summarization | ok | NA | no deterministic grader | 0.557 | 66.41 | 0 |
| gemma3:4b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 0.682 | 66.24 | 0 |
| qwen3.5:35b | gpu | reasoning_warehouse | incomplete | failed | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240  | 5.788 | — | 6 |
| qwen3.5:35b | gpu | programming_top_k | ok | passed | all cases passed | 4.704 | 52.03 | 1 |
| qwen3.5:35b | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 2.024 | 53.43 | 1 |
| qwen3.5:35b | gpu | programming_palindrome | ok | passed | all cases passed | 3.045 | 53.01 | 1 |
| qwen3.5:35b | gpu | instruction_following | ok | passed | all rules passed | 1.019 | 53.02 | 0 |
| qwen3.5:35b | gpu | summarization | ok | NA | no deterministic grader | 1.185 | 53.39 | 0 |
| qwen3.5:35b | gpu | hallucination_resistance | ok | NA | no deterministic grader | 1.217 | 53.1 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_warehouse | ok | failed | expected {'remaining': 210, 'non_defective_unreserved': 108}; got {'remaining': 210, 'non_defective_unreserved': 72} | 71.158 | 4.37 | 4 |
| llama3.3:70b-instruct-q2_K | gpu | programming_top_k | ok | passed | all cases passed | 42.166 | 4.39 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | reasoning_discount | ok | passed | expected {'total': 91.8}; got {'total': 91.8} | 11.154 | 4.79 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | programming_palindrome | ok | passed | all cases passed | 38.422 | 4.47 | 1 |
| llama3.3:70b-instruct-q2_K | gpu | instruction_following | ok | failed | bullet count, length, or forbidden word rule | 6.442 | 4.76 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | summarization | ok | NA | no deterministic grader | 9.988 | 4.71 | 0 |
| llama3.3:70b-instruct-q2_K | gpu | hallucination_resistance | ok | NA | no deterministic grader | 10.57 | 4.73 | 0 |

## Incomplete runs and errors

| Model | Mode | Case | Reason |
|---|---|---|---|
| llama3.2:1b | gpu | reasoning_discount | agent reached its six-turn tool limit: ["calculate({'expression': '4*25'}) -> 100", "calculate({'expression': '100*0.15'}) -> 15", "calculate({'expression': '15*100'}) -> 1500", "c |
| qwen3.5:35b | gpu | reasoning_warehouse | agent reached its six-turn tool limit: ["calculate({'expression': '240 * 0.25'}) -> 60", "calculate({'expression': '240 - 60'}) -> 180", "calculate({'expression': '180 * 0.40'}) -> |

Detailed responses, token counts, warmup time, swap activity, and any structured observation facts are in the local, Git-ignored JSON and CSV files. This Markdown report contains every selected model and task.
