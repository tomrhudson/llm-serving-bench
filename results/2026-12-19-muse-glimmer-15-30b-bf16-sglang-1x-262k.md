# Muse Glimmer 1.5 30B on one DGX Spark

2026-12-19 · SGLang TP=1 · BF16 · Low reasoning effort

**4.16 output tokens/s for one request. Peak aggregate throughput reached 63.53 tokens/s at concurrency 16.** At that peak, p95 time to first token was 4.53 s. 15/15 serving checks passed, including 3/3 passkeys.

[Capability results and limitations](2026-12-19-muse-glimmer-15-30b-bf16-sglang-1x-262k-capabilities.md)

## Decode

| Concurrency | Requests | Output tok/s | First token p95 (s) | End-to-end p95 (s) |
|---:|---:|---:|---:|---:|
| 1 | 6 | 4.16 | 1.16 | 123.33 |
| 2 | 8 | 8.28 | 1.73 | 123.90 |
| 4 | 12 | 16.48 | 2.01 | 124.30 |
| 8 | 16 | 32.52 | 3.06 | 126.03 |
| 12 | 24 | 48.13 | 4.26 | 127.92 |
| 16 | 32 | 63.53 | 4.53 | 129.04 |

At concurrency 8, the 20-minute soak sustained 31.53 tokens/s with p95 time to first token of 8.11 s. The soak completed 80 requests. All 219 requests across the serving suite succeeded. Every fixed-length response reached its target and the server reported usage for every response.

## Context and prefix reuse

| Workload | Requests | Input tok/s | First token p95 (s) |
|---|---:|---:|---:|
| 4K | 3 | 229.67 | 4.20 |
| 32K | 3 | 768.56 | 28.70 |
| 128K | 2 | 939.49 | 125.08 |
| 240K passkey | 3 | 864.05 | 271.42 |
| 32K unique, c4 | 4 | 953.26 | 107.52 |
| 32K cold, c4 | 4 | 2264.12 | 28.19 |
| 32K warm, c4 | 4 | 4119.63 | 1.79 |
| 32K replay, c4 | 4 | 4132.73 | 1.76 |

The three distinct passkey prompts took 270.97 s, 271.07 s, and 271.45 s to first token, in run order. Three observations provide little evidence about tail latency. The largest measured prompt had 246,315 tokens.

The warm requests changed the questions while retaining the prefix. Replay repeated the cold prompts exactly. The short canaries passed 4/4 serially and 8/8 concurrently.

## Tool smoke test

The [pinned smoke test](https://github.com/SeraphimSerapis/tool-eval-bench/tree/b60e2f00f6c44352a3680356e7c7948f777c5280) graded 15 scenarios. Thirteen passed, one received partial credit and one failed. The full three-trial evaluation was stopped early. No comparative tool score or safety verdict is reported.

## Reproduction

- Checkpoint [meta-models/Muse-Glimmer-1.5-30B @ 4bc2b40](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B/tree/4bc2b4050e6e7ea0d989131dbe55d7eb5b1a72aa)
- [SGLang ARM64 image](https://hub.docker.com/r/lmsysorg/sglang/tags?name=dev-cu13-muse-glimmer-15) pinned to `sha256:cb274be032b4430ab38383ef7ae80b16ef3e9db783088dc5e64b0aef79ff6b7c`
- One NVIDIA DGX Spark with 128 GB. The client ran off-cluster over a private SSH tunnel.
- Text requests with the `muse` tool and reasoning parsers. The server used low reasoning effort, a maximum of 16 concurrent requests, 4,096-token prefill chunks and a 262,144-token limit. No speculative decoder was enabled.
- [qwen-native-standard-v2](https://github.com/tomrhudson/llm-serving-bench/blob/4c9c6fc60294365f3b87fdb64aedf0e1ff2216d9/configs/qwen-native-standard-v2.json) with SHA-256 `9c0776d6285fd4a36597401b24278bc49d08d6e28607c457fc4ed05aaa4bb342`. Compare with runs using the same suite and topology.
