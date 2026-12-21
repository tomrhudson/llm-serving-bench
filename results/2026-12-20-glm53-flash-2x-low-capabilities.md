# GLM-5.3 Flash capability samples on two DGX Sparks

December 20, 2026 · TensorFold 1.3.0 · EXL3 4 bpw · DFlash2 · Low reasoning effort

**GLM earned full credit on eight of nine agent tasks and answered nine of 24 LongBench questions correctly.** It got all four questions Qwen4 answered correctly and five more. On RULER at 128K, GLM scored 73.08%, ahead of Qwen4 by 26.9 percentage points.

| Capability | GLM-5.3 Flash | [Qwen4 35B-A3B BF16](2026-12-20-qwen4-35b-a3b-bf16-sglang-2x-262k-capabilities.md) | [DeepSeek V4.1 Flash 1214](2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m-capabilities.md) |
|---|---:|---:|---:|
| RULER 4K | 84.62% | 61.54% | 94.62% |
| RULER 32K | 80.77% | 54.62% | 93.85% |
| RULER 128K | 73.08% | 46.15% | 92.69% |
| LongBench v2 | 9/24 | 4/24 | 12/24 |
| τ² full reward | 8/9 | 8/9 | 7/9 |

The Qwen4 and DeepSeek columns show earlier runs. DeepSeek ran with thinking disabled. The GLM and Qwen4 capability profiles matched apart from the model tokenizer and configured window. These small samples compare deployments with different runtimes, checkpoints and prompt templates.

## RULER v1

The [RULER sample](https://github.com/NVIDIA/RULER/tree/db43f92ff634bbce1c33d1fb15858aec4bba509a) targets 4K, 32K and 128K tokens. Each score averages 13 tasks with two cases each. All 78 requests completed. Six responses were empty at the task-specific output limits. The generator adjusts text to the model tokenizer, so only eight of the 78 GLM prompts exactly matched Qwen4's prompts.

| Target | Actual prompt token range | Empty answers |
|---|---:|---:|
| 4K | 2,730–4,036 | 1/26 |
| 32K | 29,725–32,716 | 1/26 |
| 128K | 115,687–131,020 | 4/26 |

## LongBench v2

GLM scored 37.5% on the same 24 [LongBench v2](https://github.com/THUDM/LongBench/tree/2e00731f8d0bff23dc4325161044d0ed8af94c1e) questions as Qwen4. Seven GLM prompts were truncated to the 130,816-token cap. Nine GLM answers and 19 Qwen4 answers were empty at the 128-token output limit. The scores count these as misses.

| Domain | GLM correct | Qwen4 correct |
|---|---:|---:|
| Code Repository Understanding | 2/4 | 1/4 |
| Long In-context Learning | 2/4 | 0/4 |
| Long Structured Data Understanding | 1/4 | 0/4 |
| Long-dialogue History Understanding | 2/4 | 2/4 |
| Multi-Document QA | 1/4 | 0/4 |
| Single-Document QA | 1/4 | 1/4 |

## Local τ²-Bench

GLM and Qwen4 earned full reward on the same seven [τ²-Bench](https://github.com/sierra-research/tau2-bench/tree/768f3d8fe8528b4f32a5096f9ed008ae50f48ead) tasks and each succeeded on one additional task. GLM reached the 60-step limit on a telecom case. Qwen4 missed full credit on an airline case. All nine GLM simulations were graded with no timeouts.

| Domain | GLM full reward | Qwen4 full reward |
|---|---:|---:|
| Airline | 3/3 | 2/3 |
| Retail | 3/3 | 3/3 |
| Telecom | 2/3 | 3/3 |

Each task had one trial with a 420-second timeout and a 1,024-token output limit per call. The candidate model also simulated the user and judged language assertions. These roles limit the independence of the scores.

## Earlier tests on this configuration

The [December 13 tool evaluation](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) scored 99/100 in each of three trials. That evaluation set low effort on each request. The capability run used the same chat template with low effort enabled by default.

The [December 14 coding tests](2026-12-14-glm53-flash-2x-extended-low.md) used Terminus 2. With low effort, 60 minutes and 128 turns, GLM passed two of ten Terminal-Bench tasks and resolved zero of ten SWE-sweep subtasks. The earlier run allowed ten minutes and 32 turns with thinking off. The different budgets prevent attributing the improvement to reasoning effort alone.

## Reproduction

- [Capability adapter](https://github.com/tomrhudson/llm-serving-bench/blob/71cea683e8eacac7bd66ab7cb4e93f01a9bea7b1/scripts/run_capability_benchmarks.py) · `spark-bench-capability-samples-v1` · seed 42
- [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2) · two 128 GB DGX Sparks · tensor parallelism 2 · four streams · `tool-policy-v1`
- The server allowed 1,048,576 tokens. The longest RULER target was 128K. This run covered capability samples only.
- Tokenizer SHA-256 `19e773648cb4e65de8660ea6365e10acca112d42a854923df93db4a6f333a82d`
- Chat template SHA-256 `e475ecf35c5d6e38e7757209781899da27f8783b46822ef73c0098e6d705aa88`
- RULER essay corpus SHA-256 `8d31e1b660e0f2180bcca6d238e18f77921df9d158611582b860da1762b6d3dd`
