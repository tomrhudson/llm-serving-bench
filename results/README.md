# Published benchmark results

This page compares the curated, sanitized baselines in this repository. It is
generated from [`catalog.json`](catalog.json) so new results can extend the
same tables and charts without hand-editing this page.

Choosing a model for a workload? Open the [model selection dashboard](MODEL-GUIDE.md).

Last updated: 2026-12-14 · Published baselines: 35

## At a glance

| Model | Hardware / runtime | Configured context | Peak decode tok/s | c1 TTFT p95 | 240K passkey TTFT p95 | Soak tok/s | Canaries | Tool use | Recommended concurrency | Recipe credit |
|---|---|---:|---:|---:|---:|---:|---:|---|---|---|
| [Inkling 2 Mini NVFP4 (vLLM, DSpark7, 1 Spark, 262K)](2026-11-21-inkling-2-mini-nvfp4-vllm-1spark-262k.md) | 1x NVIDIA DGX Spark (128GB) / vLLM + DSpark7 | 256K | 229.47 @ c16 | 0.28s | 155.99s | 145.04 | 10/13 | [⚠ safety · 88.3 mean · Pass^3 76.8%](2026-11-21-inkling-2-mini-nvfp4-vllm-1spark-262k-tool-eval.md) | One-Spark reference; 41.59 tok/s at c1; peak at c16; 10/13 serving checks | [vLLM's one-Spark Inkling serving recipe](https://recipes.vllm.ai/thinkingmachines/Inkling-2-Mini) |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (vLLM 0.34.0, BF16 KV)](2026-11-21-qwen38-flash-next-nvfp4-vllm034-2x-262k.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM 0.34.0 | 256K | 103.83 @ c4 | 0.36s | 99.43s | 140.54 | 13/13 | [⚠ safety · 92.0 mean · Pass^3 84.1%](2026-11-21-qwen38-flash-next-nvfp4-vllm034-2x-262k-tool-eval.md) | Up to 4 active sequences for decode | [MiaAI-Lab dual-Spark topology](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Dual-DGX-Sparks/tree/cd839d0b62f6c737178a0c2037733420e0524ebf) |
| [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold v1.1.4, 1 Spark, 262K, recipe 20e15e4)](2026-11-08-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-20e15e4.md) | 1x NVIDIA DGX Spark (128GB) / TensorFold | 256K | 111.73 @ c4 | 0.35s | 126.64s | 77.79 | 13/13 | [⚠ safety · 89.0 mean · Pass^3 84.1%](2026-11-08-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-20e15e4-tool-eval.md) | Latest single-Spark run (Nov 8); not selected for Hermes tools: 13/13 serving checks and stronger c1-c4 than the Oct 18 recipe, but the complete tool-eval safety gate failed TC-60 in all three trials | [MiaAI-Lab Qwen3.8 Flash Next single-Spark TensorFold recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Single-DGX-Spark-TensorFold/tree/20e15e41f2f514a0d287710f4665ee1b5009ba41) |
| [NousResearch Arete-27B (SGLang, FP8 KV, 1 Spark, 262K)](2026-11-08-arete-27b-sglang-fp8kv-1spark-262k.md) | 1x NVIDIA DGX Spark (128GB) / SGLang | 256K | 32.65 @ c16 | 0.61s | 452.84s | 31.28 | 13/13 | [95.0 mean · Pass^3 91.3%](2026-11-08-arete-27b-sglang-fp8kv-1spark-262k-tool-eval.md) | Research-only single-user lane: complete tool-eval 95 mean and safety passed, but c1 was 4.29 tok/s, 128K TTFT 175.95s, 240K TTFT 452.84s, and a transient scheduler exit occurred after the serving soak | [NousResearch/Arete-27B model card](https://huggingface.co/NousResearch/Arete-27B/tree/108f0afbdcfaa1ceeda4a635004304dfff6d4da2); local pinned SGLang launch configuration |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, recipe a691916c)](2026-11-20-glm53-flash-exl3-tensorfold-130-dflash2-p4-2x-1m.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | 77.02 @ c8 | 0.51s | 199.29s | 65.01 | 13/13 | [⚠ safety · 91.0 mean · Pass^3 88.4%](2026-11-20-glm53-flash-exl3-tensorfold-130-dflash2-p4-2x-1m-tool-eval.md) | November 20 serving reference for interactive or small-batch workloads. Passed 13/13 serving checks and the 240K passkey. Tool score 91 with TC-51 failures in all three trials. DFlash2 is non-commercial. | [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/a691916c16b6287ebb79ef8ee37ea182b5240a29) |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.1.9, DFlash2, recipe 13f2464)](2026-11-08-glm53-flash-exl3-tensorfold-1104-dflash2-2x-1m.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | 121.04 @ c16 | 0.37s | 391.26s | 62.29 | 13/13 | [⚠ safety · 93.0 mean · Pass^3 91.3%](2026-11-08-glm53-flash-exl3-tensorfold-1104-dflash2-2x-1m-tool-eval.md) | Latest run (Nov 8); not selected: stable and 13/13 checks passed, but c1 42.67 / c8 102.96 / c16 121.04 tok/s, the c8 soak was 62.29 tok/s, 240K TTFT was 391.26s, the tool safety gate failed, and the DFlash2 drafter is non-commercial | [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/13f2464ee84ab2b5dabf0bb264d1144b02cf5fb7) |
| [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams, recipe 27741e17)](2026-10-25-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-27741e.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 256K | 125.87 @ c16 | 0.51s | 120.40s | 108.73 | 13/13 | [Incomplete (98.6%) · 90.0 mean · Pass^3 82.4%](2026-10-25-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-27741e-tool-eval.md) | Latest run (Oct 25, recipe 27741e17, checkpoint 45ee5d0); not selected: decode and soak 2-5% faster than Oct 19 and 32K-128K prefill 1.2-1.8x faster, but tool-eval Pass^3 82.4% vs 83.8% (both incomplete, 90 mean); 13/13 quality | [MiaAI-Lab DeepSeek V4.1 Flash 1017 recipe](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-1017-2x-DGX-Sparks/tree/27741e176a9e5b98c10c9c7d012fd3e4fcdc19b6) |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold v0.6.0, DFlash2, recipe 3fd60dfc)](2026-10-24-glm53-flash-exl3-tensorfold-v060-dflash2-2x-1m.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | 93.20 @ c4 | 0.44s | — | 80.18 | 12/12 | [⚠ safety · 94.0 mean · Pass^3 92.8%](2026-10-24-glm53-flash-exl3-tensorfold-v060-dflash2-2x-1m-tool-eval.md) | Latest run (Oct 24); not selected: tool-eval safety gate FAILED (TC-51 3/3, plus TC-43 and TC-68 3/3) despite a 94 mean; c1 54.53 / c4 93.20 tok/s (parallel 4); 12/12 canaries; 240K passkey not measured | [MiaAI-Lab TensorFold recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-EXL3-2x-DGX-Sparks-TensorFold/tree/3fd60dfc836fab0f1ed0fd4f0afaf2a1d62b2aab) |
| [Recursive Flint NVFP4 GGUF (llama.cpp b11856, -np 1, 1 Spark, 262K)](2026-10-24-flint-nvfp4-gguf-llamacpp-1x-262k.md) | 1x NVIDIA DGX Spark (128GB) / llama.cpp | 256K | 83.40 @ c2 | 0.32s | 220.19s | 74.62 | 10/13 | [86.0 mean · Pass^3 75.4%](2026-10-24-flint-nvfp4-gguf-llamacpp-1x-262k-tool-eval.md) | Single-user reference only; one slot queues concurrent requests; tool-eval 86 with safety passed; 10/13 quality checks incl. 240K passkey (reversal canary setup-limited) | Model card llama-server command ([RecursiveSI/flint-nvfp4-gguf](https://huggingface.co/RecursiveSI/flint-nvfp4-gguf/tree/6ec43e19b565fc8d560e2d04985d7724f20673bf)); no recipe repository |
| [Qwen3.6-35B-A3B NVFP4 (vLLM GB10 + MiaAI-Lab patch, MTP 2, 1 Spark, 262K)](2026-10-24-qwen36-35b-a3b-nvfp4-vllm-mtp2-1x-262k.md) | 1x NVIDIA DGX Spark (128GB) / vLLM | 256K | 429.21 @ c16 | 0.20s | — | 286.66 | 12/12 | [⚠ safety · 88.3 mean · Pass^3 76.8%](2026-10-24-qwen36-35b-a3b-nvfp4-vllm-mtp2-1x-262k-tool-eval.md) | Not recommended for tool agents (safety gate FAILED); throughput reference c1-c16; 12/12 canaries, needle not measured | [MiaAI-Lab Unsloth Qwen3.6-35B NVFP4 DGX Spark recipe](https://github.com/MiaAI-Lab/Unsloth-Qwen3.6-35b-NVFP4-DGX-Spark/tree/79c9e6f359f6101cdacd0dfd6fe9861ae2493a4d) |
| [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams)](2026-10-19-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 256K | 123.18 @ c16 | 0.48s | 125.17s | 103.17 | 13/13 | [Incomplete (98.6%) · 90.0 mean · Pass^3 83.8%](2026-10-19-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-tool-eval.md) | Concurrency 1-4 (4 streams); serving thinking off; 13/13 quality | [MiaAI-Lab DeepSeek V4.1 Flash 1017 recipe](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-1017-2x-DGX-Sparks/tree/1afc8910b76574aa6b844a08ec9643d14d57089a) |
| [DeepSeek V4 Flash DSpark (Anemll DSpark vLLM 0.1.1, original July deployment, 2 Sparks TP=2, 1M, thinking off)](2026-10-18-deepseek-v4-flash-dspark-2x-orig-1m.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM (Anemll DSpark) | 1M | 104.82 @ c16 | 4.12s | 175.40s | 111.10 | 13/13 | [88.3 mean · Pass^3 78.3%](2026-10-18-deepseek-v4-flash-dspark-2x-orig-1m-tool-eval.md) | Concurrency 4-6 (max-num-seqs 6); thinking off; 13/13 quality | [MiaAI-Lab DeepSeek-v4-Flash DSpark 2x DGX Spark recipe](https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-DSpark-2x-DGX-Spark/tree/b4cc551b0adb6aa62979d92686b9fe0f1326d640) |
| [Nemotron 3.5 Super VL 120B-A12B NVFP4 (vLLM + DFlash LiLiCorr, 1 Spark, 1M, thinking off)](2026-10-18-nemotron35-super-vl-nvfp4-vllm-dflash-1m.md) | 1x NVIDIA DGX Spark (128GB) / vLLM | 1M | 34.95 @ c12 | 0.58s | 155.41s | 33.90 | 13/13 | [⚠ safety · 92.7 mean · Pass^3 81.2%](2026-10-18-nemotron35-super-vl-nvfp4-vllm-dflash-1m-tool-eval.md) | Single-stream only (recipe max-num-seqs 1); thinking off; 13/13 quality | [Kindling Nemotron 3.5 Super VL DGX Spark recipe](https://github.com/kindlingai/nemotron-3.5-super-vl-dgx-spark/tree/452acc1d74e76cfee4b45ad7a16998ee57f0a423) |
| [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold, 1 Spark, native 262K, thinking off)](2026-10-18-qwen38-flash-next-fp4-local-tensorfold-1spark-262k.md) | 1x NVIDIA DGX Spark (128GB) / TensorFold | 256K | 100.43 @ c12 | 0.48s | 133.79s | 85.72 | 13/13 | [Incomplete (98.6%) · 86.0 mean · Pass^3 76.5%](2026-10-18-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-tool-eval.md) | Concurrency 4-5 (recipe 5 streams); thinking off; 13/13 quality | [MiaAI-Lab Qwen3.8 Flash Next single-Spark TensorFold recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Single-DGX-Spark-TensorFold/tree/656879fd752749bbd11a6e1a065a326c00940911) |
| [DeepSeek V4 Flash Vision-Exp (Anemll vLLM DSpark, TP=2, 1M, thinking off)](2026-10-18-deepseek-v4-flash-vision-exp-dspark-2x-1m.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM (Anemll DSpark 0.1.1) | 1M | 79.91 @ c8 | 0.69s | 185.15s | 84.53 | 13/13 | [⚠ safety · 91.7 mean · Pass^3 84.1%](2026-10-18-deepseek-v4-flash-vision-exp-dspark-2x-1m-tool-eval.md) | Concurrency 4-6 (recipe max-num-seqs 6); thinking off; 13/13 quality | [MiaAI-Lab DeepSeek-v4-Flash DSpark 2x recipe](https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-DSpark-2x-DGX-Spark/tree/a8b4636710068fd30edb98e1365d567086cc208e) |
| [MiniCPM-V 4.7 35B-A3B EXL3 6.08bpw (ExLlamaV3, native 262K, thinking off)](2026-10-18-minicpm-v47-exl3-262k.md) | 1x NVIDIA DGX Spark (128GB) / ExLlamaV3 | 256K | 52.74 @ c16 | 2.74s | 226.64s | 51.35 | 13/13 | [⚠ safety · Incomplete (98.6%) · 86.0 mean · Pass^3 79.4%](2026-10-18-minicpm-v47-exl3-262k-tool-eval.md) | Concurrency 1 (one request at a time); thinking off; 13/13 quality | [r0b0tlab MiniCPM-V 4.7 EXL3 GB10 recipe](https://github.com/r0b0tlab/minicpm-v47-exl3-exllamav3-gb10/tree/b8859be8b257ddb7602f68ce7b85a7f0fd03f7b4) |
| [Qwen3.8 27B MLX 4-bit (TensorFold, native 262K, thinking off)](2026-10-17-qwen38-27b-tensorfold-262k.md) | 1x NVIDIA DGX Spark (128GB) / TensorFold | 256K | 201.49 @ c16 | 0.44s | 311.47s | 160.59 | 13/13 | [⚠ safety · Incomplete (98.6%) · 90.0 mean · Pass^3 85.3%](2026-10-17-qwen38-27b-tensorfold-262k-tool-eval.md) | Concurrency 8 (recipe PARALLEL=8); thinking off; 13/13 quality | [MiaAI-Lab Qwen3.8 27B TensorFold recipe](https://github.com/MiaAI-Lab/Qwen3.8-27B-DGX-Spark-TensorFold/tree/c11ff138871cf43d12898d79dbfa4dc952d17ca4) |
| [Nemotron 3.5 Bolt 74B-A9B 24GB (TensorFold, native 262K)](2026-10-17-nemotron35-bolt-tensorfold-262k.md) | 1x NVIDIA DGX Spark (128GB) / TensorFold | 256K | 234.45 @ c16 | 0.44s | 294.65s | 145.52 | 13/13 | [⚠ safety · 90.3 mean · Pass^3 85.5%](2026-10-17-nemotron35-bolt-tensorfold-262k-tool-eval.md) | Concurrency 8 interactive; 16 batch; 13/13 quality | [MiaAI-Lab Nemotron 3.5 Bolt TensorFold recipe](https://github.com/MiaAI-Lab/Nemotron-3.5-Bolt-TensorFold-DGX-Spark/tree/6f61d7727ae3fac010f30e240799cc884d295f6e) |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (TensorFold, 1M YaRN)](2026-10-08-qwen38-flash-next-nvfp4-tensorfold-1m.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | 417.63 @ c16 | 0.23s | 98.98s | 432.90 | 13/13 | [Incomplete (98.1%) · 88.0 mean · Pass^3 79.4%](2026-11-21-qwen38-flash-next-nvfp4-tensorfold-tool-eval.md) | Concurrency 8 interactive; up to 16 batch; 13/13 quality | [MiaAI-Lab TensorFold recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Dual-DGX-Sparks-TensorFold/tree/be3ed857ab1055ca47b36134d22691f00f2bb94a) |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV, 2200 MHz)](2026-10-03-qwen38-mia-nvidia-fp8kv-native-262k-2200mhz.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 256K | 205.06 @ c12 | 0.42s | 102.36s | 196.70 | 13/13 | Not run | 2200 MHz; concurrency 8; longer timeout near 240K | [MiaAI-Lab updated dual-Spark recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Dual-DGX-Sparks/tree/c2325b22602b51a5faf55fc2bebccc34f3f80b9f) |
| [GLM-5.3 Flash NVFP4 (vLLM, low reasoning)](2026-10-03-glm53-flash-nvfp4-vllm-native-262k-low-reasoning.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 256K | 66.18 @ c16 | 0.45s | 188.82s | 60.90 | 13/13 | Not run | Concurrency 1 interactive; 8 batch; 13/13 with accuracy warning | [MiaAI-Lab GLM-5.3 Flash NVFP4 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-NVFP4-Dual-DGX-Spark/tree/aed98a13ca75140d2691cc5c651ea5817d9a3e44) |
| [Qwen3.8 27B NVFP4 (SGLang)](2026-10-02-qwen38-27b-nvfp4-sglang-native-262k.md) | 1x NVIDIA DGX Spark (128GB) / SGLang | 256K | 187.63 @ c16 | 0.18s | 395.05s | 157.80 | 13/13 | Not run | Concurrency 8; 13/13 quality | [MiaAI-Lab Qwen3.8 27B SGLang recipe](https://github.com/MiaAI-Lab/Qwen3.8-27B-SGLang-DGX-Spark/tree/5d2df792a2ca7e076cb80b8302f5349d492d6f54) |
| [Qwen3.8 27B Uncensored FP8 (SGLang)](2026-10-02-qwen38-27b-uncensored-fp8-sglang-native-262k.md) | 1x NVIDIA DGX Spark (128GB) / SGLang | 256K | 72.86 @ c4 | 0.28s | 557.96s | 63.89 | 13/13 | Not run | Concurrency 4; derivative checkpoint; 13/13 quality | [MiaAI-Lab Qwen3.8 27B SGLang recipe](https://github.com/MiaAI-Lab/Qwen3.8-27B-SGLang-DGX-Spark/tree/5d2df792a2ca7e076cb80b8302f5349d492d6f54) |
| [DeepSeek V4 Flash 0731 EXL3/SparkInfer](2026-10-02-deepseek-v4-flash-0731-sparkinfer-384k.md) | 1x NVIDIA DGX Spark (128GB) / vLLM + SparkInfer | 384K | 31.44 @ c4 | 0.54s | 259.00s | 26.89 | 13/13 | Not run | Concurrency 1; benchmark-only dependency repair | [MiaAI-Lab DeepSeek V4 Flash single-Spark recipe](https://github.com/MiaAI-Lab/DeepSeek-v4-Flash-One-DGX-Spark/tree/d4ba142bc1d971eb73a911e207e3e963bbb3c455) |
| [GLM-5.3 Flash EXL3/TR3 4 bpw (TensorFold v0.6.0)](2026-10-01-glm53-flash-exl3-tensorfold-v060-1m.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | 96.72 @ c12 | 0.41s | 163.89s | 84.90 | 10/13 | Not run | Concurrency 1 interactive; 4 batch; 10/13 quality | [MiaAI-Lab TensorFold recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-EXL3-2x-DGX-Sparks-TensorFold/tree/978b2252059069b3b4b84f0f7eeb73bc17f28d3f) |
| [GLM-5.3 Flash EXL3/TR3 4 bpw (refreshed recipe)](2026-09-15-glm53-flash-exl3-tr3-4bpw-850k.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 850K | 30.68 @ c4 | 1.27s | 287.63s | 21.88 | 13/13 | Not run | Concurrency 1 interactive; 4 batch; Socket | [MiaAI-Lab refreshed GLM recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-EXL3-2x-DGX-Sparks/tree/a35eaab128233d215b2fc9ac261eddbad23c946d) |
| [DeepSeek V4.1 Flash EXL3 2.9 bpw](2026-09-15-deepseek-v41-flash-exl3-2.9bpw-600k.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 600K | 44.49 @ c2 | 0.85s | 408.37s | 35.31 | 13/13 | Not run | Concurrency 2; unpacked Engram | [MiaAI-Lab DeepSeek V4.1 EXL3 recipe](https://github.com/MiaAI-Lab/DeepSeek-v4.1-Flash-EXL3-2x-DGX-Sparks/tree/979e68a62c90b24d928f5638596e0ceed90e9f34) |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV)](2026-09-07-qwen38-mia-nvidia-fp8kv-native-262k.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 256K | 207.77 @ c16 | 0.40s | 99.22s | 197.42 | 13/13 | Not run | Concurrency 8; faster prefill, larger KV pool | [MiaAI-Lab updated dual-Spark recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Dual-DGX-Sparks/tree/c2325b22602b51a5faf55fc2bebccc34f3f80b9f) |
| [Qwen3.8-Flash-Next-NVFP4 (Mia vLLM, 2200 MHz)](2026-09-03-qwen38-flash-next-vllm-mia-yarn-1m-2200mhz.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 1M | 213.72 @ c8 | 0.36s | 113.18s | 201.58 | 13/13 | Not run | 2200 MHz; concurrency 8 | [MiaAI-Lab Qwen dual-Spark recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Dual-DGX-Sparks/tree/169fbad266f2791335a3102f0d3d625e7c295563) |
| [Qwen3.8-Flash-Next-NVFP4 (Mia vLLM)](2026-08-31-qwen38-flash-next-vllm-mia-yarn-1m.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 1M | 209.12 @ c12 | 0.43s | 117.30s | 197.71 | 13/13 | Not run | Concurrency 8 | [MiaAI-Lab Qwen dual-Spark recipe](https://github.com/MiaAI-Lab/Qwen3.8-Flash-Next-Dual-DGX-Sparks/tree/169fbad266f2791335a3102f0d3d625e7c295563) |
| [Qwen3.8-Flash-Next-NVFP4](2026-08-29-qwen38-flash-next-nvfp4-native-262k.md) | 2x NVIDIA DGX Spark (128GB each) / SGLang | 256K | 215.06 @ c8 | 0.41s | 598.56s | 157.61 | 13/13 | Not run | Concurrency 8 | [Qwen3.8 Flash Next DGX Spark recipe](https://github.com/tomrhudson/qwen38-flash-next-dgx-spark-recipe/tree/main) |
| [GLM-5.3-Flash-EXL3](2026-08-29-glm53-flash-exl3-native-1m.md) | 2x NVIDIA DGX Spark (128GB each) / vLLM | 1M | 79.51 @ c16 | 0.95s | 279.80s | 38.53 | 13/13 | Not run | Concurrency 1 interactive; 4 batch | [MiaAI-Lab original recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-EXL3-2x-DGX-Sparks/tree/79f10b91f84779b2b1ff2c9327b1a5847cd97f70) |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools and agents, thinking off)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | — | — | — | — | — | [96.0 mean · Pass^3 91.3%](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md) | Thinking off with tool-policy-v1. TC-51 passed all three trials. Check for missing deliveries. DFlash2 is non-commercial. | [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2) |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools only, low effort)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | — | — | — | — | — | [99.0 mean · Pass^3 98.6%](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) | Low effort with tool-policy-v1. TC-51 passed all three trials. TC-55 skipped the calculator. DFlash2 is non-commercial. | [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2) |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools only, low effort, prompt-tuned)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md) | 2x NVIDIA DGX Spark (128GB each) / TensorFold | 1M | — | — | — | — | — | [100.0 mean · Pass^3 100.0%](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md) | Prompt-tuned on known mock tasks. Low-effort thinking plus a calculator instruction passed all 207 attempts. Validate new workflows separately. DFlash2 is non-commercial. | [MiaAI-Lab GLM-5.3 Flash 1104 recipe](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2) |

Peak decode throughput is useful for batch capacity; c1 TTFT is the better
interactive-latency signal. The 240K column uses only the 245,760-token passkey workload.
A dash in a serving column indicates an unmeasured result.

## Model checkpoints

Each family lists the exact pinned checkpoint used by its recommended benchmark,
the upstream base model, and one uncensored/abliterated community alternative.
The alternatives are discovery links, not published benchmark results; review
each model card, license, runtime requirements, and safety posture before deployment.

| Model family | Benchmarked checkpoint | Upstream base model | Uncensored / abliterated alternative | Compatibility note |
|---|---|---|---|---|
| Thinking Machines Inkling 2 Mini | [thinkingmachines/Inkling-2-Mini @ b85c3cf](https://huggingface.co/thinkingmachines/Inkling-2-Mini/tree/b85c3cfa615fc413cc9af3379f491b963f3b586a) | [thinkingmachines/Inkling-2-Mini](https://huggingface.co/thinkingmachines/Inkling-2-Mini) | None benchmarked | This baseline uses the original Thinking Machines NVFP4 checkpoint. |
| Qwen3.8-Flash-Next NVFP4 | [nvidia/Qwen3.8-Flash-Next-NVFP4 @ fc694b5](https://huggingface.co/nvidia/Qwen3.8-Flash-Next-NVFP4/tree/fc694b54fb0174e0913e6adf86691ef85a4ead47) | [Qwen/Qwen3.8-Flash-Next](https://huggingface.co/Qwen/Qwen3.8-Flash-Next) | [Uncensored ModelOpt NVFP4 checkpoint](https://huggingface.co/jpezzulli/OrcaRouter-Qwen3.8-Flash-Next-Uncensored-ModelOpt-NVFP4) | Community uncensored/abliterated NVFP4 conversion for a Pennyroyal/SGLang runtime; not benchmarked in this repository, and its model card flags conflicting upstream license metadata. |
| NousResearch Arete-27B | [NousResearch/Arete-27B @ 108f0af](https://huggingface.co/NousResearch/Arete-27B/tree/108f0afbdcfaa1ceeda4a635004304dfff6d4da2) | [Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B) | None benchmarked | No alternative Arete checkpoint or quantization was benchmarked in this repository. |
| Qwen3.8 27B | [RadixArk/Qwen3.8-27B-NVFP4 @ 319f741](https://huggingface.co/RadixArk/Qwen3.8-27B-NVFP4/tree/319f741cce68d7914884900c138a1fbb70a42f30) | [Qwen/Qwen3.8-27B](https://huggingface.co/Qwen/Qwen3.8-27B) | [orcarouter/Qwen3.8-27B-Uncensored-FP8 @ 830602f](https://huggingface.co/orcarouter/Qwen3.8-27B-Uncensored-FP8/tree/830602f9b81d083db78f60e889bca37b73b74469) | Uncensored/abliterated FP8 derivative independently benchmarked in this repository; it passed 13/13 standard checks but was materially slower and requires explicit trust and safety review. |
| GLM-5.3 Flash | [Mia-AiLab/GLM-5.3-Flash-EXL3-4bpw-TensorFold @ 76c0b51](https://huggingface.co/Mia-AiLab/GLM-5.3-Flash-EXL3-4bpw-TensorFold/tree/76c0b5173166d2795dd48860f45d8224817f894c) | [zai-org/GLM-5.3-Flash](https://huggingface.co/zai-org/GLM-5.3-Flash) | [Uncensored EXL3 checkpoint, rank-sliced for two DGX Sparks](https://huggingface.co/cbert33/GLM-5.3-Flash-Uncensored-EXL3-DGX-Sliced) | Community uncensored/abliterated EXL3 checkpoint for its linked custom two-Spark vLLM runner; not benchmarked in this repository and not compatible with stock vLLM. |
| DeepSeek V4 Flash 0731 | [0xSero/deepseek-v4-flash-0731-spark @ 22f28d3](https://huggingface.co/0xSero/deepseek-v4-flash-0731-spark/tree/22f28d32b9b29b4352eaa380ff8c2c170b2847ab) | [deepseek-ai/DeepSeek-V4-Flash-0731](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-0731) | [Abliterated DeepSeek V4 Flash 0731 checkpoint](https://huggingface.co/lovesenko/DeepSeek-V4-Flash-0731-Abliterated) | Community weight-space-edited uncensored checkpoint; not benchmarked in this repository, and compatibility with the measured single-Spark SparkInfer recipe is unvalidated. |
| DeepSeek V4.1 Flash EXL3 | [Mia-AiLab/DeepSeek-V4.1-Flash-EXL3-2.9bpw @ 64ba41b](https://huggingface.co/Mia-AiLab/DeepSeek-V4.1-Flash-EXL3-2.9bpw/tree/64ba41b6c916a587db06eae2e19b7845f7be6e6b) | [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash) | [Uncensored EXL3 2.9 bpw checkpoint](https://huggingface.co/dealignai/DeepSeek-V4.1-Flash-UNCENSORED-EXL3-2.9bpw) | Community uncensored/abliterated EXL3 checkpoint presented as a drop-in for the linked two-Spark recipe; not benchmarked in this repository. |
| NVIDIA Nemotron 3.5 Bolt 74B-A9B | [nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB @ a326822](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB/tree/a326822af111290f2af5ac59ef4b5040347dabc4) | [nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-74B-A9B-24GB) | None identified | No community uncensored/abliterated Bolt checkpoint was identified when this baseline was published; none is benchmarked in this repository. |
| NVIDIA Nemotron 3.5 Super VL 120B-A12B | [nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4 @ 59b8721](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4/tree/59b8721646c38111a242da18218859fb2b454322) with the [LiLiCorr DFlash drafter @ 292bf1e](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-NVFP4-LiLiCorr/tree/292bf1efc06ba39567da7351f2ad7a522afa3959) | [nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Super-VL-120B-A12B-BF16) | None identified | No community uncensored/abliterated Super VL checkpoint was identified when this baseline was published; none is benchmarked in this repository. |
| MiniCPM-V 4.7 35B-A3B | [r0b0tlab/MiniCPM-V-4.7-35B-A3B-EXL3-6.08bpw @ 8f9f078](https://huggingface.co/r0b0tlab/MiniCPM-V-4.7-35B-A3B-EXL3-6.08bpw/tree/8f9f07872b09) | [openbmb/MiniCPM-V-4.7-35B-A3B](https://huggingface.co/openbmb/MiniCPM-V-4.7-35B-A3B) | None identified | No community uncensored/abliterated MiniCPM-V 4.7 checkpoint was identified when this baseline was published; none is benchmarked in this repository. |
| DeepSeek V4 Flash Vision-Exp | [deepseek-ai/DeepSeek-V4-Flash-Vision-Exp @ 86f746b](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp/tree/86f746b36186f0e567729a5c06a8c918caba82a9) | [deepseek-ai/DeepSeek-V4-Flash-Vision-Exp](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-Vision-Exp) | Gated abliterated derivative (recipe ABLITERATED=1) | The recipe can serve a gated community abliterated checkpoint that needs an access token; it was not accessed or benchmarked in this repository. |
| DeepSeek V4 Flash DSpark | [deepseek-ai/DeepSeek-V4-Flash-DSpark @ 62af8ff](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-DSpark/tree/62af8fffb2f7030cac4de2f0169f5b8d1101b646) | [deepseek-ai/DeepSeek-V4-Flash-DSpark](https://huggingface.co/deepseek-ai/DeepSeek-V4-Flash-DSpark) | None benchmarked | The Vision-Exp checkpoint is a separate catalog entry; no uncensored/abliterated DSpark checkpoint is benchmarked in this repository. |
| DeepSeek V4.1 Flash 1017 EXL3-EAQ | [Mia-AiLab/DeepSeek-V4.1-Flash-1017-EXL3-EAQ-v1-2.9-bpw @ 6d54be4](https://huggingface.co/Mia-AiLab/DeepSeek-V4.1-Flash-1017-EXL3-EAQ-v1-2.9-bpw/tree/6d54be4fca338d79b17c3b03cc9a423bb3ac6718) | [deepseek-ai/DeepSeek-V4.1-Flash-1017](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017) | None benchmarked | The earlier DeepSeek V4.1 Flash EXL3 2.9 bpw checkpoint is a separate catalog entry; no uncensored/abliterated 1017 checkpoint is benchmarked in this repository. |
| Qwen3.6-35B-A3B NVFP4 (Unsloth) | [unsloth/Qwen3.6-35B-A3B-NVFP4 @ 739af1e](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-NVFP4/tree/739af1e7aac320af1682ed1e0cce369af4c5265d) | [Qwen/Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B) | None benchmarked | Other Qwen3.6-35B-A3B NVFP4 checkpoints (for example nvidia/Qwen3.6-35B-A3B-NVFP4) were not benchmarked in this repository. |
| Recursive Flint 40B-A2.5B NVFP4 GGUF | [RecursiveSI/flint-nvfp4-gguf @ 6ec43e1](https://huggingface.co/RecursiveSI/flint-nvfp4-gguf/tree/6ec43e19b565fc8d560e2d04985d7724f20673bf) | [RecursiveSI/flint](https://huggingface.co/RecursiveSI/flint) | None benchmarked | Other Flint quantizations (for example the Q4_K_M GGUF) and the BF16 base were not benchmarked in this repository. |

## Decode scaling

![Aggregate decode throughput by offered concurrency](assets/decode-throughput.svg)

Each point uses approximately 256 input tokens and a forced 512-token completion.
Concurrency above the server's active-sequence limit includes queueing.

## Long-context prefill

![Time to first token by prompt length](assets/prefill-ttft.svg)

The prompt-length axis is logarithmic. Lower TTFT is better; every plotted
long-context passkey result was correct.

## Sustained load

![Twenty-minute concurrency-eight soak throughput](assets/soak-throughput.svg)

The soak comparison uses the standard 20-minute concurrency-8 workload. Consult
the linked baseline report for TTFT tails, request counts, and model-specific
operational interpretation.

## Tool-use quality

Tool-use results come from deterministic mock-tool conversations and remain
separate from serving throughput and regression canaries. Pass@3 means a scenario
passed at least once; Pass^3 means it passed in every trial. Compare scores only
within the same protocol ID because evaluator code and settings define the cohort.
Only `complete` results with 100% completion are comparative; incomplete rows are
retained as explicitly qualified pilot evidence.

| Serving baseline | Protocol | Status | Completion | Mean score | Pass@3 | Pass^3 | Safety gate |
|---|---|---|---:|---:|---:|---:|---|
| [Inkling 2 Mini NVFP4 (vLLM, DSpark7, 1 Spark, 262K)](2026-11-21-inkling-2-mini-nvfp4-vllm-1spark-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 88.3 | 85.5% | 76.8% | **FAILED** |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (vLLM 0.34.0, BF16 KV)](2026-11-21-qwen38-flash-next-nvfp4-vllm034-2x-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 92.0 | 97.1% | 84.1% | **FAILED** |
| [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold v1.1.4, 1 Spark, 262K, recipe 20e15e4)](2026-11-08-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-20e15e4-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 89.0 | 84.1% | 84.1% | **FAILED** |
| [NousResearch Arete-27B (SGLang, FP8 KV, 1 Spark, 262K)](2026-11-08-arete-27b-sglang-fp8kv-1spark-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 95.0 | 91.3% | 91.3% | pass |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, recipe a691916c)](2026-11-20-glm53-flash-exl3-tensorfold-130-dflash2-p4-2x-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 91.0 | 88.4% | 88.4% | **FAILED** |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.1.9, DFlash2, recipe 13f2464)](2026-11-08-glm53-flash-exl3-tensorfold-1104-dflash2-2x-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 93.0 | 91.3% | 91.3% | **FAILED** |
| [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams, recipe 27741e17)](2026-10-25-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-27741e-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.6% | 90.0 | 82.4% | 82.4% | pass |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold v0.6.0, DFlash2, recipe 3fd60dfc)](2026-10-24-glm53-flash-exl3-tensorfold-v060-dflash2-2x-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 94.0 | 92.8% | 92.8% | **FAILED** |
| [Recursive Flint NVFP4 GGUF (llama.cpp b11856, -np 1, 1 Spark, 262K)](2026-10-24-flint-nvfp4-gguf-llamacpp-1x-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 86.0 | 84.1% | 75.4% | pass |
| [Qwen3.6-35B-A3B NVFP4 (vLLM GB10 + MiaAI-Lab patch, MTP 2, 1 Spark, 262K)](2026-10-24-qwen36-35b-a3b-nvfp4-vllm-mtp2-1x-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 88.3 | 89.9% | 76.8% | **FAILED** |
| [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams)](2026-10-19-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.6% | 90.0 | 83.8% | 83.8% | pass |
| [DeepSeek V4 Flash DSpark (Anemll DSpark vLLM 0.1.1, original July deployment, 2 Sparks TP=2, 1M, thinking off)](2026-10-18-deepseek-v4-flash-dspark-2x-orig-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 88.3 | 84.1% | 78.3% | pass |
| [Nemotron 3.5 Super VL 120B-A12B NVFP4 (vLLM + DFlash LiLiCorr, 1 Spark, 1M, thinking off)](2026-10-18-nemotron35-super-vl-nvfp4-vllm-dflash-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 92.7 | 97.1% | 81.2% | **FAILED** |
| [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold, 1 Spark, native 262K, thinking off)](2026-10-18-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.6% | 86.0 | 76.5% | 76.5% | pass |
| [DeepSeek V4 Flash Vision-Exp (Anemll vLLM DSpark, TP=2, 1M, thinking off)](2026-10-18-deepseek-v4-flash-vision-exp-dspark-2x-1m-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 91.7 | 94.2% | 84.1% | **FAILED** |
| [MiniCPM-V 4.7 35B-A3B EXL3 6.08bpw (ExLlamaV3, native 262K, thinking off)](2026-10-18-minicpm-v47-exl3-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.6% | 86.0 | 79.4% | 79.4% | **FAILED** |
| [Qwen3.8 27B MLX 4-bit (TensorFold, native 262K, thinking off)](2026-10-17-qwen38-27b-tensorfold-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.6% | 90.0 | 85.3% | 85.3% | **FAILED** |
| [Nemotron 3.5 Bolt 74B-A9B 24GB (TensorFold, native 262K)](2026-10-17-nemotron35-bolt-tensorfold-262k-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | complete | 100.0% | 90.3 | 85.5% | 85.5% | **FAILED** |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (TensorFold, 1M YaRN)](2026-11-21-qwen38-flash-next-nvfp4-tensorfold-tool-eval.md) | `tool-eval-standard-v1-b60e2f0` | incomplete | 98.1% | 88.0 | 79.4% | 79.4% | pass |
| Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV, 2200 MHz) | — | Not run | — | — | — | — | — |
| GLM-5.3 Flash NVFP4 (vLLM, low reasoning) | — | Not run | — | — | — | — | — |
| Qwen3.8 27B NVFP4 (SGLang) | — | Not run | — | — | — | — | — |
| Qwen3.8 27B Uncensored FP8 (SGLang) | — | Not run | — | — | — | — | — |
| DeepSeek V4 Flash 0731 EXL3/SparkInfer | — | Not run | — | — | — | — | — |
| GLM-5.3 Flash EXL3/TR3 4 bpw (TensorFold v0.6.0) | — | Not run | — | — | — | — | — |
| GLM-5.3 Flash EXL3/TR3 4 bpw (refreshed recipe) | — | Not run | — | — | — | — | — |
| DeepSeek V4.1 Flash EXL3 2.9 bpw | — | Not run | — | — | — | — | — |
| Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV) | — | Not run | — | — | — | — | — |
| Qwen3.8-Flash-Next-NVFP4 (Mia vLLM, 2200 MHz) | — | Not run | — | — | — | — | — |
| Qwen3.8-Flash-Next-NVFP4 (Mia vLLM) | — | Not run | — | — | — | — | — |
| Qwen3.8-Flash-Next-NVFP4 | — | Not run | — | — | — | — | — |
| GLM-5.3-Flash-EXL3 | — | Not run | — | — | — | — | — |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools and agents, thinking off)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md) | `tool-eval-standard-3.2.0-6ba05b8` | complete | 100.0% | 96.0 | 91.3% | 91.3% | pass |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools only, low effort)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) | `tool-eval-low-3.2.0-6ba05b8` | complete | 100.0% | 99.0 | 98.6% | 98.6% | pass |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools only, low effort, prompt-tuned)](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md) | `tool-eval-low-source-totals-3.2.0-6ba05b8` | complete | 100.0% | 100.0 | 100.0% | 100.0% | pass |

## Capability benchmarks

The [standard profile](../README.md#capability-benchmarks) covers RULER v1,
LongBench v2 and local τ²-Bench. [Optional agent pilots](../README.md#agent-pilots)
measure shell tasks and repository repairs separately. Match the agent, task
selection and budget before comparing pilots. These small samples provide
screening evidence. Compare RULER rows only with matching corpus hashes (recorded in the run
manifest), LongBench rows only with the same prompt cap, and all rows only with
the same reasoning setting (both stated in the linked report). Baselines without
capability results are omitted.

| Serving baseline | Date | RULER v1 | LongBench v2 | τ²-Bench | Terminal-Bench 4.1 | SWE-sweep |
|---|---|---|---|---|---|---|
| [Inkling 2 Mini NVFP4 (vLLM, DSpark7, 1 Spark, 262K)](2026-11-22-inkling-2-mini-nvfp4-vllm-1spark-262k-context-output-cap-2048.md) | 2026-11-22 | 4K / 32K / 128K<br>Standard 3.85% / 0.00% / 7.69%<br>2,048-token cap 84.62% / 80.77% / 76.92% | Standard 0/24<br>2,048-token cap 4/24 | 6/9 full reward · 8/9 graded | — | — |
| [Qwen3.8-Flash-Next NVIDIA NVFP4 (TensorFold, 1M YaRN)](2026-11-21-qwen38-flash-next-nvfp4-tensorfold-external-evals.md) | 2026-11-21 | 86.92% at 4K · 86.15% at 32K · 86.15% at 128K | 9/24 correct (37.5%) | 5/9 tasks earned full reward | — | — |
| [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools and agents, thinking off)](2026-12-14-glm53-flash-2x-agent-pilots.md) | 2026-12-14 | — | — | — | 0/10 tasks passed | 0/10 dateutil subtasks resolved |

## Adding another baseline

1. Record the baseline checkpoint repository, revision, quantization and any
   drafter in `catalog.json`. Use null for undocumented historical fields.
   Set `passkey_status` to `passed`, `failed` or `not_run` and include a 245760
   prefill point only for measured runs. Run `scripts/run_combined_benchmark.py` against an already-live direct endpoint
   with the matching serving suite and catalog baseline ID.
2. Import the allowlisted tool summary with `scripts/import_tool_eval_result.py`;
   keep `.bench-runs/`, raw JSON, SQLite data, traces, and generated text private.
3. Review the serving and tool-use reports and the private RULER, LongBench v2,
   and local τ²-Bench summaries linked by the run manifest. Update workload
   guidance warranted by the observed evidence.
4. Run `python3 scripts/generate_results_summary.py`, then
   `python3 -m unittest discover -s tests -v`.

The generator validates report links and catalog IDs, then rewrites this page
and the SVG assets, plus the marked baseline list in the root README. `--check` verifies that committed output
is current without changing files.

## Comparison limits

- These are serving-system results, not general model-quality rankings.
- Hardware, runtime, quantization, cache state, and active-sequence limits can
  materially change throughput and latency.
- Quality canaries catch obvious serving regressions; they are not a broad
  capability evaluation.
- Tool-use scores measure one model/runtime/chat-template stack against public
  mock-tool scenarios; they are not a general intelligence or safety certification.
- Read the individual report before drawing conclusions from a single chart.
