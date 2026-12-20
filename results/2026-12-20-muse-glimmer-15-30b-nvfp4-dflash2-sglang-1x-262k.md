# Muse Glimmer 1.5 30B NVFP4 with DFlash-2 on one DGX Spark

2026-12-20 · SGLang TP=1 · NVFP4 + DFlash-2 · Low reasoning effort

**38.87 output tokens/s for one request. In the short decode sweep, aggregate throughput peaked at 199.67 tokens/s at concurrency 8.** At that peak, p95 time to first token was 2.61 s. 14/15 serving checks passed, including 2/3 passkeys.

[Capability results and limitations](2026-12-20-muse-glimmer-15-30b-nvfp4-dflash2-sglang-1x-262k-capabilities.md)

## Decode

| Concurrency | Requests | Output tok/s | First token p95 (s) | End-to-end p95 (s) |
|---:|---:|---:|---:|---:|
| 1 | 6 | 38.87 | 0.67 | 15.57 |
| 2 | 8 | 69.85 | 1.33 | 16.04 |
| 4 | 12 | 136.83 | 1.89 | 18.78 |
| 8 | 16 | 199.67 | 2.61 | 26.16 |
| 12 | 24 | 188.14 | 4.58 | 37.04 |
| 16 | 32 | 191.69 | 9.06 | 44.27 |

At concurrency 8, the 20-minute soak sustained 284.37 tokens/s with p95 time to first token of 1.54 s. The soak completed 673 requests. All 812 serving requests completed without request errors. Every fixed-length response reached its target and the server reported usage for every response.

## Context and prefix reuse

| Workload | Requests | Input tok/s | First token p95 (s) |
|---|---:|---:|---:|
| 4K | 3 | 606.76 | 4.56 |
| 32K | 3 | 953.97 | 33.42 |
| 128K | 2 | 884.75 | 146.63 |
| 240K passkey | 3 | 777.12 | 312.89 |
| 32K unique, c4 | 4 | 966.80 | 128.18 |
| 32K cold, c4 | 4 | 3413.48 | 33.29 |
| 32K warm, c4 | 4 | 20405.79 | 0.76 |
| 32K replay, c4 | 4 | 23202.63 | 0.83 |

The three distinct passkey prompts took 312.33 s, 312.41 s, and 312.94 s to first token, in run order. Three observations provide little evidence about tail latency. The largest measured prompt had 246,315 tokens.

The warm requests changed the questions while retaining the prefix. Replay repeated the cold prompts exactly. The short canaries passed 4/4 serially and 8/8 concurrently.

## Comparison with BF16

The [BF16 run](2026-12-19-muse-glimmer-15-30b-bf16-sglang-1x-262k.md) used the same Spark, SGLang image, suite, tokenizer, context limit and reasoning setting. NVFP4 with DFlash-2 changed both weight precision and speculative decoding, so these results measure their combined effect.

| Workload | BF16 | NVFP4 + DFlash-2 |
|---|---:|---:|
| Single request, output tok/s | 4.16 | 38.87 |
| Eight concurrent requests, output tok/s | 32.52 | 199.67 |
| 20-minute soak at eight requests, output tok/s | 31.53 | 284.37 |
| 16 concurrent requests, first token p95 (s) | 4.53 | 9.06 |
| Fresh 128K prompt, first token p95 (s) | 125.08 | 146.63 |
| 240K passkeys recovered | 3/3 | 2/3 |

Single-request throughput rose 9.34×. The second 240K request used the full 128-token output budget without returning a final answer. The sustained test uses longer prompts than the short decode sweep and includes requests still running at the cutoff.

## Tool smoke test

The [pinned smoke test](https://github.com/SeraphimSerapis/tool-eval-bench/tree/b60e2f00f6c44352a3680356e7c7948f777c5280) graded 15 scenarios. Thirteen passed, one received partial credit and one failed. The full three-trial evaluation was skipped. No comparative tool score or safety verdict is reported.

## Reproduction

- [DFlash-2 assistant @ 29586ef](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-NVFP4-assistant/tree/29586efd3008f8df8f0c6fd573ec283e3cd85e43)
- Checkpoint [meta-models/Muse-Glimmer-1.5-30B-NVFP4 @ 10be8b0](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-NVFP4/tree/10be8b0abc62ea899ac715f7d9ad29517b203604)
- [SGLang ARM64 image](https://hub.docker.com/r/lmsysorg/sglang/tags?name=dev-cu13-muse-glimmer-15) pinned to `sha256:cb274be032b4430ab38383ef7ae80b16ef3e9db783088dc5e64b0aef79ff6b7c`
- One NVIDIA DGX Spark with 128 GB. The client ran off-cluster over a private SSH tunnel.
- Text requests with the `muse` tool and reasoning parsers. The server defaulted to low reasoning effort, 16 running requests, 4,096-token prefill chunks and a 262,144-token limit. The server used a BF16 KV cache, a static memory fraction of 0.81 and DFlash-2 with 16 draft tokens and `modelopt_fp4` draft quantization.
- [qwen-native-standard-v2](https://github.com/tomrhudson/llm-serving-bench/blob/4c9c6fc60294365f3b87fdb64aedf0e1ff2216d9/configs/qwen-native-standard-v2.json) with SHA-256 `9c0776d6285fd4a36597401b24278bc49d08d6e28607c457fc4ed05aaa4bb342`. Compare with runs using the same suite and topology.
