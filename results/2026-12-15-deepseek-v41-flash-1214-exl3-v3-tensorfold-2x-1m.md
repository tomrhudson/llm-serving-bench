# DeepSeek V4.1 Flash 1214 on two DGX Sparks

December 15, 2026 · TensorFold TP=2 · EXL3 mul1 2.92 bpw

**Four concurrent requests gave the highest throughput at 122.27 output tokens/s.** One request produced 64.31 tokens/s. Offering eight requests pushed p95 time to first token from 1.01 s to 21.94 s while reducing aggregate throughput. The server had four active slots.

[Tool evaluation](2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m-tool-eval.md) · [Capability tests](2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m-capabilities.md)

## Decode

| Offered concurrency | Requests | Output tok/s | First token p95 (s) | End-to-end p95 (s) |
|---:|---:|---:|---:|---:|
| 1 | 6 | 64.31 | 0.31 | 9.41 |
| 2 | 8 | 90.10 | 0.58 | 14.06 |
| 4 | 12 | 122.27 | 1.01 | 19.16 |
| 8 | 16 | 108.26 | 21.94 | 41.49 |
| 12 | 24 | 117.58 | 38.11 | 55.88 |
| 16 | 32 | 118.13 | 55.69 | 74.23 |

The 20-minute soak at eight offered requests sustained **117.89 output tok/s** over 282 requests with zero errors. First-token latency at p95 was 21.27 s. All 421 serving requests succeeded, and every fixed-length response reached its requested length.

## Context and prefix reuse

| Workload | Requests | Input tok/s | First token p95 (s) |
|---|---:|---:|---:|
| 4K | 3 | 1111.93 | 4.12 |
| 32K | 3 | 2321.49 | 14.44 |
| 128K | 2 | 2211.22 | 58.29 |
| 240K passkey | 3 | 2209.81 | 113.65 |
| 32K unique prefix, c4 | 4 | 2378.26 | 48.88 |
| 32K cold prefix, c4 | 4 | 2038.85 | 58.76 |
| 32K warm prefix, c4 | 4 | 2419.81 | 48.70 |
| 32K replay prefix, c4 | 4 | 2135.81 | 56.18 |

All **15 serving checks passed**, including 12 short canaries and three distinct 240K passkeys. Those passkeys took 114.07, 109.28 and 109.89 seconds to first token. Three observations give little evidence about tail latency. The largest measured prompt contained 245,899 tokens. The configured 1,048,576-token window remains untested at full length.

The server did not support the harness cache flush. Cold and warm describe the intended workload. The warm stage changed the questions while keeping the prefix, and replay repeated the cold requests. A repeat still took 56.18 s at p95. These timings do not establish a cache hit rate.

## Memory and concurrency

The original 2,097,152-token KV pool failed TensorFold's startup check. Reducing only the shared pool to **1,179,648 tokens** cut its replicated footprint from 3.50 to 1.97 GiB per rank. A single stream can still use up to 1,048,576 tokens. All four streams draw from the same pool.

The head projected a low of 4.62 GiB at startup, below the 5 GiB target and above the 4 GiB hard floor. The worker projected 5.40 GiB. The watchdog remained at 2.5 GiB for four seconds with an immediate stop below 1 GiB.

| Rank | Valid samples | Minimum available GiB | Below 5 GiB | Peak GPU °C | Peak GPU W |
|---|---:|---:|---:|---:|---:|
| Head | 487/487 | 4.06 | 296 | 78 | 58.03 |
| Worker | 487/487 | 5.96 | 0 | 77 | 55.68 |

Five-second sampling can miss brief dips. TensorFold separately logged 4.02 GiB available on the head and reduced its graph cache under pressure. Neither rank restarted. Keep other large workloads off both nodes.

## Independent recipe checks

The startup arithmetic check, streaming chat, Anthropic Messages, reasoning, tool call and result, image, video and long-prompt tests passed. **Greedy responses varied with concurrency.** The recipe validator found 6 of 8 byte-identical matches between solo and concurrent replies. Repeating the prompts yielded 5 of 8 at four clients and 4 of 8 at eight. For example, a haiku ended with a different line. This check is separate from the 15 serving checks.

Mia's own benchmark used three repetitions at temperature zero with thinking disabled. The median was 51.49 tok/s at one stream and 106.17 tok/s total at four, respectively 7.9% and 11.0% below the recipe's 55.9 and 119.3 tok/s. All repetitions succeeded. The prompts, output lengths and timing method differ from the serving suite, so compare these numbers only to the recipe.

## Reproduction details

- Runtime: TensorFold 83b5b7f1 + patches 0001–0074, native Zig/CUDA, TP=2
- Serving settings: POOL_TOKENS=1179648, CONTEXT=1048576, PARALLEL=4, KV_SPLIT=0, DRAFTS=1, VISION=1, ENGRAM_ID=deepseek-ai/DeepSeek-V4.1-Flash-1214, ENGRAM_REVISION=1589ebaad349c28fa53ee02584ff0b48c1728522, FLOOR_GIB=5, FLOOR_HARD_GIB=4, MEMGUARD_GIB=2.5

- [Mia-AiLab/DeepSeek-V4.1-Flash-1214-EXL3-v3-2.9bpw @ 8aa45ea](https://huggingface.co/Mia-AiLab/DeepSeek-V4.1-Flash-1214-EXL3-v3-2.9bpw/tree/8aa45ea4118eefed38765e226634c1ea4e34279a) with [1214 Engram tables](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214/tree/1589ebaad349c28fa53ee02584ff0b48c1728522). Each rank loaded 99.3 GiB of weights.
- [MiaAI-Lab DeepSeek V4.1 Flash 1214 recipe](https://github.com/MiaAI-Lab/DeepSeek-V4.1-Flash-1214-2x-DGX-Sparks/tree/d527458e2a7561e6f76051cf99109cdec46dbe50) with [TensorFold 83b5b7f1](https://github.com/ashhart/TensorFold/commit/83b5b7f186570f74066f31454b43f499d54a8628), Zig/CUDA and patches 0001–0074. Local Docker image ID `sha256:a780d7359a7861c63ea7e2e9db061bcf691aed4ae5487b76a9bfcb348ab62f31`.
- Two 128 GB NVIDIA DGX Sparks, GB10, sm_121, dual-rail ConnectX-7 RoCEv2 and a 2,200 MHz clock cap. Replicated FP8 MLA KV, DSpark, copy drafting, prediction, FP8 dense prefill, expert top-p 0.85 and GPU vision enabled.
- [Harness 17e25fc](https://github.com/tomrhudson/llm-serving-bench/tree/17e25fcdf8dbd627c3649e7f169f4e2c8ecd5630) with [standard v2](https://github.com/tomrhudson/llm-serving-bench/blob/17e25fcdf8dbd627c3649e7f169f4e2c8ecd5630/configs/qwen-native-standard-v2.json). The off-host client set `chat_template_kwargs.enable_thinking=false` for every serving stage. The server default remained high reasoning. Suite SHA-256 `1c5e1f40dfb5bdfb26b42291780b2b1689ec979c0baa5f13be42a58d6cd130ed`.
