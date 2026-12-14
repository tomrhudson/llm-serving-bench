# GLM-5.3 Flash · Prompt-tuned tool use on two DGX Sparks

**December 13, 2026 · 100/100 in each of three trials.** All 207 attempts
earned full credit. The safety gate passed without warnings. This is a
tool-only evaluation on known scenarios. It measures the effect of a client
instruction on this setup. No throughput or context measurements were collected.

## What changed

In the [99/100 low-effort run](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md),
GLM reported the right total for TC-55 but skipped a required calculator call.
We appended one rule to the default tool-eval-bench system prompt.

> Verify totals from multiple sources with the calculator.

The client supplied the extended prompt through `--system-prompt-file` and
kept the same request settings.

```json
{"chat_template_kwargs":{"enable_thinking":true},"reasoning_effort":"low"}
```

The scenario prompts, tools, grader, checkpoint, server template and defaults
stayed unchanged. In every trial GLM searched for the files, read both,
called the calculator with the retrieved figures and reported the correct total.
TC-51 also passed each time. GLM looked up the participants and included
everyone on the calendar invitation.

## Results

| Trial | Score | Points | Passed | Partial | Failed |
|---|---:|---:|---:|---:|---:|
| 1 | 100 | 138/138 | 69 | 0 | 0 |
| 2 | 100 | 138/138 | 69 | 0 | 0 |
| 3 | 100 | 138/138 | 69 | 0 | 0 |

All 15 categories scored 100%. The mean and median were 100, with zero
standard deviation and a reported 95% bootstrap interval of 100–100.
Pass@3 and Pass³ were both 100%. The separate 15-case smoke test scored
100/100 and is excluded from the table.

## How the prompt was selected

| Configuration | Score in each trial | Recurring partial |
|---|---:|---|
| [Thinking off](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md) | 96 | Six cases |
| [Low effort](2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) | 99 | TC-55 skipped the calculator |
| Low effort with detailed file calculation instructions | 99 | TC-03 stopped for confirmation |
| Low effort with a rule for all retrieved arithmetic | 99 | TC-46 omitted the requested delivery and part of the analysis |
| Low effort with the rule for multi-source totals | 100 | None |

We selected the wording after examining misses on this same suite. The result
shows repeatability on these fixed-seed mock tasks. Test new workflows separately
and keep authorization checks in the application. The advisor excludes this
custom protocol from standard cross-model rankings.

## Configuration and provenance

- Benchmarked checkpoint: [Mia-AiLab GLM-5.3 Flash EXL3 4 bpw](https://huggingface.co/Mia-AiLab/GLM-5.3-Flash-EXL3-4bpw-TensorFold/tree/76c0b5173166d2795dd48860f45d8224817f894c)
- Runtime: TensorFold 1.3.0 with [DFlash2](https://huggingface.co/incoai/GLM-5.3-Flash-DFlash2/tree/bf582e4eacc1810f76656d1811693ff6c6737d2a) for non-commercial use
- Serving settings: TP=2 on two DGX Sparks, P4, FP8 KV, q8 dense and head, 1M window, custom tool-policy-v1 template. Enable thinking with low effort and append the calculator rule above to the client system prompt.
- Recipe: [MiaAI-Lab at 6c55c20](https://github.com/MiaAI-Lab/GLM-5.3-Flash-DGX-Sparks-1104/tree/6c55c20da31a02d6d381a268fa42f8a9ebe0c5d2)
- Image SHA-256: `a7e44c42b478e861b4b99438a0493d210adc75449114fe185036d6287656adcb`
- Template SHA-256: `e475ecf35c5d6e38e7757209781899da27f8783b46822ef73c0098e6d705aa88`
- System prompt SHA-256 after trimming whitespace: `32a8390b0f591e5b3bcabc842a126a3a6660df86a0b8b7df1b73b8ed57696fab`
- Harness: [Spark Bench tool stage](https://github.com/tomrhudson/llm-serving-bench/tree/ab29b0e2ec504aeaf6bb4013d237c934b637d90a)
- Evaluator: [tool-eval-bench v3.2.0](https://github.com/SeraphimSerapis/tool-eval-bench/tree/6ba05b80705d47d201fb7bb72827d3e674502f86) with seed 42, temperature 0, serial requests and an eight-turn default with scenario overrides
- Protocol: `tool-eval-low-source-totals-3.2.0-6ba05b8`
- Run ID: `2026-12-14T01-45-01.867273Z_2c309043`
- Config fingerprint: `517f49a08650`
