# Qwen4 35B-A3B BF16 capability samples

[Dual-Spark serving results](2026-12-20-qwen4-35b-a3b-bf16-sglang-2x-262k.md) · December 20, 2026 · BF16 · Low reasoning effort

**Output limits affected the results.** Qwen4 answered four of 24 LongBench questions correctly. Nineteen replies used all 128 output tokens without returning a final answer. All nine local agent simulations finished within the time limit. These samples describe this configuration under the benchmark limits.

## RULER v1

| Target | Macro score | Cases | Empty replies | Served prompt tokens |
|---|---:|---:|---:|---:|
| 4K | 61.54% | 26 | 4 | 2,033–4,077 |
| 32K | 54.62% | 26 | 7 | 29,608–32,722 |
| 128K | 46.15% | 26 | 11 | 115,666–131,032 |

The [RULER sample](https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a) ran two cases per task for each of 13 task variants at each length. All 78 requests completed. The scores average the 13 task scores at each length. Each task used its own output limit.

The output limits left 22 of 78 responses without a final answer.

## LongBench v2

The [direct-answer sample](https://github.com/THUDM/LongBench/tree/2e00731f8d0bff23dc4325161044d0ed8af94c1e) used a 130,816-token input cap. Seven questions needed middle truncation. All requests completed. The 19 replies with no final answer counted as misses.

| Domain | Correct |
|---|---:|
| Code Repository Understanding | 1/4 |
| Long In-context Learning | 0/4 |
| Long Structured Data Understanding | 0/4 |
| Long-dialogue History Understanding | 2/4 |
| Multi-Document QA | 0/4 |
| Single-Document QA | 1/4 |
| **Total** | **4/24** |

## Local τ²-Bench

[τ²-Bench](https://github.com/sierra-research/tau2-bench/tree/768f3d8fe8528b4f32a5096f9ed008ae50f48ead) graded all nine simulations. Eight earned full reward. One airline simulation missed full credit.

| Domain | Attempted | Graded | Full reward | Timed out |
|---|---:|---:|---:|---:|
| Airline | 3 | 3 | 2 | 0 |
| Retail | 3 | 3 | 3 | 0 |
| Telecom | 3 | 3 | 3 | 0 |

The same local model acted as the agent, simulated user and language-based assertion judge. This limits independence. Each task had one trial, a 420-second timeout and a 1,024-token output cap per call.

## Reproduction

The [capability adapter](https://github.com/tomrhudson/llm-serving-bench/blob/4c9c6fc60294365f3b87fdb64aedf0e1ff2216d9/scripts/run_capability_benchmarks.py) used seed 42 and the server's low reasoning default. The tokenizer SHA-256 was `acfb8b5f1aefe5b6705cb33f4bd82e0525efcd6c26658f26a15397696983262e`. The RULER essay corpus SHA-256 was `8d31e1b660e0f2180bcca6d238e18f77921df9d158611582b860da1762b6d3dd`.
