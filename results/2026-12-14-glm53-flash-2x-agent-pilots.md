# GLM-5.3 Flash on two DGX Sparks · Agent pilots

December 14, 2026 · TensorFold 1.3.0 · Thinking off · Terminus 2

**Terminal-Bench 4.1 yielded 0 full passes in 10 graded tasks.** Eight tasks
ran out of time. One reached the 32-turn limit. The agent submitted the
remaining task after seven turns, but four checks failed.

**SWE-sweep credited 0 of 10 dateutil subtasks.** The agent reached
32 turns with an empty patch. This was a single repository pilot.

## What the limits tell us

The pilot measures what this configuration finished in ten minutes per task.
The upstream Terminal-Bench tasks here allow eight hours each. This small
sample with a different agent and budget cannot establish the model's
full-suite score. The most useful follow-up is a longer run of the timed-out
tasks with the same agent, model and concurrency. Keep those results separate.

On `wal-recovery-ordering`, the verifier passed 93 of 97 checks after the
timeout. In contrast, `mvcc-lsm-compaction` ended with over six minutes left
and passed 11 of 15. A longer time limit alone would leave that early
submission unchanged. The [mock-tool benchmark](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md)
used the same deployment with a different task and scoring protocol.

## Terminal-Bench 4.1

All ten separate verifiers returned zero reward. Check counts are diagnostics.
Some checks already pass on an unchanged task and some run only after earlier
checks pass. Pooling them would give a misleading success rate.

| Task | Ended by | Checks passed | Agent seconds | Turns | Shell calls | Input tokens | Output tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `batched-eval-parity` | Turn limit | 0/5 | 321.7 | 32 | 45 | 409,654 | 3,924 |
| `data-anonymization` | Time limit | 0/8 | 602.1 | 11 | 40 | 199,059 | 8,490 |
| `embedding-drift-monitor` | Time limit | 3/11 | 602.1 | 13 | 40 | 173,717 | 7,687 |
| `mvcc-lsm-compaction` | Submitted | 11/15 | 186.2 | 7 | 20 | 67,699 | 2,744 |
| `pretrain-shard-corruption` | Time limit | 4/12 | 602.1 | 14 | 67 | 356,388 | 10,863 |
| `risk-scorer-replay` | Time limit | 1/5 | 602.1 | 10 | 36 | 176,562 | 12,311 |
| `session-window-debug` | Time limit | 5/9 | 602.1 | 15 | 24 | 195,711 | 9,455 |
| `telecom-entity-resolution` | Time limit | 0/10 | 602.1 | 14 | 16 | 238,000 | 8,870 |
| `vf2-speedup-networkx` | Time limit | 0/60 | 602.1 | 29 | 29 | 375,970 | 13,785 |
| `wal-recovery-ordering` | Time limit | 93/97 | 602.1 | 19 | 33 | 305,759 | 11,898 |

The job took **34 minutes 1 second** with up to three trials running at once.
Across 164 turns, the agent issued 350 shell calls. Harbor recorded 2,498,519
input tokens including repeated context and 90,027 output tokens. Agent
duration excludes setup and grading. Cancellation can take about two seconds
beyond the deadline. Token totals cover recorded responses and may omit
unfinished requests. Completion markers are excluded from shell calls.

## SWE-sweep

The separate dateutil verifier found zero resolved subtasks, zero partial
resolutions and zero new regressions. The collected patch was zero bytes.
The turn limit stopped the run after 209.45 agent seconds, well before
the ten-minute deadline. Raising the time limit alone would leave the
32-turn constraint in place.

The agent issued 48 shell calls. Harbor recorded 686,111 input tokens and
4,944 output tokens. The full job took 4 minutes 8 seconds including
setup and grading. The score covers dateutil 2.6.0 only.

## Energy and timing

The two GPUs drew an estimated **43.5 Wh** combined during the terminal job.
The SWE-sweep job used an estimated **4.6 Wh** on the same basis.
We sampled GPU power about every ten seconds, integrated successive readings
with the trapezoidal rule and extended the first and last samples to each job
boundary. These estimates include setup, verification and any overlapping
GPU activity. They exclude the evaluation VM and do not measure total system
power at the outlet. With no terminal successes, time, tokens and energy per
successful terminal task are undefined.

## Reproduction

- [Runner](https://github.com/tomrhudson/llm-serving-bench/blob/8130fa4a0fad02ca69dedf1636531f228a78ddd8/scripts/run_agent_benchmarks.py) and [pilot instructions](../README.md#agent-pilots)
- [Terminal-Bench 4.1](https://github.com/harbor-framework/terminal-bench/tree/4070d6cef56a7d20cb5dc98d5e10ada88a6b9440) and [SWE-sweep](https://github.com/facebookresearch/swe-sweep/tree/3cd65a2d8dd9275da8ec24963aa807ebff9243f2)
- [GLM-5.3 Flash EXL3 4 bpw](https://huggingface.co/Mia-AiLab/GLM-5.3-Flash-EXL3-4bpw-TensorFold/tree/76c0b5173166d2795dd48860f45d8224817f894c), [DFlash2](https://huggingface.co/incoai/GLM-5.3-Flash-DFlash2/tree/bf582e4eacc1810f76656d1811693ff6c6737d2a) for non-commercial use and [deployment recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2)
- Two DGX Sparks, tensor parallelism 2, four serving slots, FP8 KV, 1M configured window. TensorFold used the tool-policy-v1 template. All 196 completed requests logged during the cycle showed thinking off. Terminus 2 used its own prompt.
- Harbor 0.28.0, Terminus 2, LiteLLM 1.113.4, OpenAI-compatible chat completions, temperature 0, one attempt per task, 600 seconds and 32 turns. The runner supplied 131,072 input and 8,192 output tokens as model metadata.
- Linux ARM64 VM with 8 CPUs and 20 GiB of memory. Docker ran isolated agent and verifier phases with networking disabled and job overrides of two CPUs and 6 GiB. The SWE-sweep verifier used the matching ARM64 CPython 3.12.14 build. The grading code was unchanged.
- Image SHA-256 `a7e44c42b478e861b4b99438a0493d210adc75449114fe185036d6287656adcb`
- Template SHA-256 `e475ecf35c5d6e38e7757209781899da27f8783b46822ef73c0098e6d705aa88`
