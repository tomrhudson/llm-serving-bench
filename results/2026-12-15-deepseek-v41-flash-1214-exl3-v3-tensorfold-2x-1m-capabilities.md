# DeepSeek V4.1 Flash 1214 capability samples

[Serving configuration and performance](2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m.md) · December 15, 2026

The strongest result was retrieval across long prompts. The [RULER sample](https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a) retained 92.69% at 128K, while the model answered 12 of 24 [LongBench questions](https://github.com/THUDM/LongBench/tree/2e00731f8d0bff23dc4325161044d0ed8af94c1e) correctly. The tasks measure different skills. These small samples do not establish full benchmark scores.

## RULER v1

| Target | Macro score | Cases | Served prompt tokens |
|---|---:|---:|---:|
| 4K | 94.62% | 26 | 2,422–4,025 |
| 32K | 93.85% | 26 | 30,637–32,708 |
| 128K | 92.69% | 26 | 123,369–131,007 |

Each length covers 13 task variants with two cases per variant. All 78 requests completed with scorable replies. The adapter used each task's output cap.

The initial source checkout stopped before inference because Git LFS was unavailable. The RULER stage ran separately after the other stages, using the same adapter and settings. The 25 files in the scripts tree matched the pinned Git objects. The adapter downloaded and verified its datasets separately. The combined runner's original incomplete status is retained in the private record.

## LongBench v2

The direct-answer protocol sampled four questions in each of six domains. It used a 130,816-token input cap and a 128-token output cap. Seven prompts needed middle truncation. Four responses reached the output limit without a parseable answer and counted as misses. All 24 requests completed.

| Domain | Correct |
|---|---:|
| Code Repository Understanding | 1/4 |
| Long In-context Learning | 2/4 |
| Long Structured Data Understanding | 3/4 |
| Long-dialogue History Understanding | 0/4 |
| Multi-Document QA | 3/4 |
| Single-Document QA | 3/4 |
| **Total** | **12/24** |

## Local τ²-Bench

[τ²-Bench](https://github.com/sierra-research/tau2-bench/tree/768f3d8fe8528b4f32a5096f9ed008ae50f48ead) graded all nine simulations. Seven earned full reward, for a mean reward of 0.778. Airline scored 2/3, retail 3/3 and telecom 2/3. One telecom simulation reached the 60-step limit.

The agent, simulated customer and language-based assertion judge all used the same local model. This limits independence. The adapter used one trial per task, a 420-second timeout and a 1,024-token output cap per call.

## Reproduction details

The run used [spark-bench-capability-samples-v1](https://github.com/tomrhudson/llm-serving-bench/blob/17e25fcdf8dbd627c3649e7f169f4e2c8ecd5630/scripts/run_capability_benchmarks.py) with seed 42 and thinking disabled per request. The checkpoint tokenizer SHA-256 was `c90dfa01249db1be4245780a052ede752e1361c612ac6d08e2bdada7d599476b`. The RULER essay corpus SHA-256 was `8d31e1b660e0f2180bcca6d238e18f77921df9d158611582b860da1762b6d3dd`.
