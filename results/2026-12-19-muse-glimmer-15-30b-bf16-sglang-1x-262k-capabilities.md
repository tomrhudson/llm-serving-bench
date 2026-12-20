# Muse Glimmer 1.5 30B capability samples

[Single-Spark serving results](2026-12-19-muse-glimmer-15-30b-bf16-sglang-1x-262k.md) · December 19, 2026 · BF16 · Low reasoning effort

**Output limits affected the results.** Glimmer answered three of 24 LongBench questions correctly. Twenty replies used all 128 output tokens without returning a final answer. Five of nine local agent simulations timed out. These samples describe this configuration under the benchmark limits.

## RULER v1

| Target | Macro score | Cases | Empty replies | Served prompt tokens |
|---|---:|---:|---:|---:|
| 4K | 43.27% | 26 | 10 | 2,720–4,174 |
| 32K | 50.96% | 26 | 10 | 30,509–32,857 |
| 128K | 50.00% | 26 | 11 | 122,922–131,157 |

The [RULER sample](https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a) ran two cases per task for each of 13 task variants at each length. All 78 requests completed. The scores average the 13 task scores at each length. Each task used its own output limit. All 31 empty replies reached that limit before producing a final answer.

The initial checkout stopped before inference because Git LFS was unavailable. The adapter ran separately after the other samples using the same pinned revision and settings. It downloaded the datasets separately and checked their hashes.

## LongBench v2

The [direct-answer sample](https://github.com/THUDM/LongBench/tree/2e00731f8d0bff23dc4325161044d0ed8af94c1e) used a 130,816-token input cap. Seven questions needed middle truncation. All requests completed. The 20 replies with no final answer counted as misses.

| Domain | Correct |
|---|---:|
| Code Repository Understanding | 1/4 |
| Long In-context Learning | 0/4 |
| Long Structured Data Understanding | 0/4 |
| Long-dialogue History Understanding | 1/4 |
| Multi-Document QA | 0/4 |
| Single-Document QA | 1/4 |
| **Total** | **3/24** |

## Local τ²-Bench

**Incomplete coverage.** [τ²-Bench](https://github.com/sierra-research/tau2-bench/tree/768f3d8fe8528b4f32a5096f9ed008ae50f48ead) graded four of nine simulations. Two earned full reward. The five timeouts prevent a comparable aggregate score.

| Domain | Attempted | Graded | Full reward | Timed out |
|---|---:|---:|---:|---:|
| Airline | 3 | 1 | 1 | 2 |
| Retail | 3 | 3 | 1 | 0 |
| Telecom | 3 | 0 | 0 | 3 |

The same local model acted as the agent, simulated user and language-based assertion judge. This limits independence. Each task had one trial, a 420-second timeout and a 1,024-token output cap per call.

## Reproduction

The [capability adapter](https://github.com/tomrhudson/llm-serving-bench/blob/4c9c6fc60294365f3b87fdb64aedf0e1ff2216d9/scripts/run_capability_benchmarks.py) used seed 42 and the server's low reasoning default. The tokenizer SHA-256 was `c9dbee66967b58f31a7c27f723c3760da3526ccd0427578e8905b0abb0031c4d`. The RULER essay corpus SHA-256 was `8d31e1b660e0f2180bcca6d238e18f77921df9d158611582b860da1762b6d3dd`.
