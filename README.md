# llm-serving-bench

A dependency-free benchmark harness for OpenAI-compatible LLM serving
endpoints. It runs from a separate load-generator host so client work does not
consume the inference server's CPU or unified memory.

The harness measures:

- streaming time to first token (TTFT), end-to-end latency, and chunk ITL;
- input/output throughput and per-request decode rate;
- concurrency speedup and parallel efficiency;
- queue behavior above the engine's effective concurrency limit;
- unique, cold shared-prefix, and warm shared-prefix behavior;
- long-context passkey retrieval;
- deterministic quality canaries under serial and concurrent load;
- selected SGLang cache, speculative-decoding, queue, and retraction metrics;
- optional memory, swap, utilization, temperature, and power over SSH.

No third-party Python packages are required. Python 3.11 or newer is enough.

## Quick start

```bash
python3 -m llm_serving_bench \
  --base-url https://inference-host:8000/v1 \
  --model served-model-name \
  --suite configs/qwen-native-standard.json \
  --output results/run.json \
  --label my-model-native-context \
  --server-label private-direct-endpoint
```

Bearer credentials are accepted only with an `https://` base URL. Plain HTTP
remains available without `--api-key-env` for isolated, trusted networks, but it
does not protect prompts or responses from network observers.

Optional host telemetry uses existing passwordless SSH access:

```bash
  --monitor-host rank0=user@inference-rank0 \
  --monitor-host rank1=user@inference-rank1
```

The JSON result contains per-request measurements, server metric snapshots,
and host samples. A Markdown summary is written beside it. The endpoint URL
and SSH targets are deliberately omitted from persisted output.

## Standard new-model workflow

The combined runner executes the serving suite, the pinned
[`tool-eval-bench`](https://github.com/SeraphimSerapis/tool-eval-bench) profile,
NVIDIA RULER v1, LongBench v2, and local τ²-Bench in that order.

```bash
python3 scripts/run_combined_benchmark.py \
  --base-url https://inference-host:8000/v1 \
  --model served-model-name \
  --baseline-id matching-catalog-id \
  --suite configs/qwen-native-standard.json \
  --tokenizer /path/to/checkpoint/tokenizer.json \
  --context-window 262144 \
  --label my-model-native-context \
  --server-label private-direct-endpoint
```

Use the tokenizer from the exact served checkpoint and the context window
configured on the server. Run from the load-generator host with `git`, `uv`,
and access to the upstream repositories, datasets, and Python package indexes.
`uv` provisions isolated Python 3.12 environments for the capability adapters.
Allow several GB for dependencies, source checkouts, and datasets. The standalone
serving harness still runs with just Python 3.11 or newer.

Use `--api-key-env NAME` for authenticated HTTPS endpoints. The key is passed to
inference clients through the environment. All capability inference targets the
provided endpoint, including the τ² simulator and assertion judge.
`--disable-capability-thinking` sends `enable_thinking=false` to compatible chat
templates and matches the Qwen pilot's reasoning setting. Otherwise the endpoint
uses its configured default. For the previous two-stage workflow, use
`--serving-and-tools-only` and omit capability inputs.

The RULER essay downloader builds its corpus from public sources. Use
`--ruler-essays /path/to/PaulGrahamEssays.json` to reuse a corpus from an earlier
run. The runner records its SHA-256, the served tokenizer's SHA-256, pinned
source revisions, dataset checksums, and context and reasoning settings. Compare
RULER runs with matching corpus hashes. Compare LongBench rows with the same
prompt cap, and use the same reasoning setting across capability comparisons.

Raw output, conversations, SQLite data, and logs stay under the ignored
`.bench-runs/` directory. The manifest identifies the capability attempt
directory, which contains `summary.json`, per-suite summaries, and logs. A context
window that cannot accommodate a RULER target plus 128 tokens of chat overhead
skips that target. LongBench uses the smaller of 130,816 and the configured
window minus 256 tokens as its prompt cap. Skipped RULER targets, request failures,
and missing or timed-out τ² grades are marked incomplete in the capability summary.
A wrong answer or a graded τ² simulation that reaches its step limit is scored
normally. Review the manifest and stage logs before comparing results.

After review, create the allowlisted public tool report and catalog entry with:

```bash
python3 scripts/import_tool_eval_result.py \
  --raw-dir .bench-runs/RUN_ID \
  --baseline-id matching-catalog-id \
  --report YYYY-MM-DD-matching-catalog-id-tool-eval.md
python3 scripts/generate_results_summary.py
```

The standard tool profile runs a 15-scenario smoke test followed by 69 scenarios
across three trials. Ordinary model failures remain findings and do not stop the
run. Infrastructure failures or an incomplete smoke test stop safely. Tool-use
scores measure the exact model/runtime/chat-template stack against public mock
tools; they are not general intelligence or safety certification.

The runner checks the model, clean evaluator revision, inference settings,
exact scenario IDs and an explicit boolean safety gate. Publication requires
the full versioned profile. Resume verifies the original serving scenarios,
request counts and smoke grades before writing a new manifest.

A comparative tool-use result requires all 69 scenarios to be graded in all
three trials. The runner records missing grades as `tool-eval-incomplete` and
continues to the capability stages after validating the tool artifact. The
capability summary records its own coverage. After correcting a wrapper-only failure,
`--resume-raw-dir` reuses serving and smoke artifacts when their manifest and
validation checks match, including the endpoint and serving suite fingerprints
for newly created manifests. Each retry creates a fresh capability attempt. A
pre-capability manifest can be resumed with `--serving-and-tools-only`.

## Standard suite

`configs/qwen-native-standard.json` contains the initial reusable matrix:

1. warm-up;
2. fixed 256-input/512-output decode sweeps at concurrency 1, 2, 4, 8, 12,
   and 16;
3. cold 4K, 32K, and 128K prefill tests;
4. unique versus cold/warm shared 32K prefixes;
5. a 240K-token passkey retrieval test;
6. serial and eight-way deterministic canaries;
7. a 20-minute concurrency-8 steady-state soak.

The protocol works with SGLang, vLLM, TensorFold, and llama.cpp servers that
expose OpenAI chat completions and `/tokenize`. The client supports count-based
tokenization and llama.cpp's native `content`/`tokens` API. Copy the JSON and
adjust context lengths for models with smaller native windows.

### Version 2 workload

For new campaigns, pass `--suite configs/qwen-native-standard-v2.json`.
Keep v1 for existing cohorts. V2 changes two measurements.

- The 32K cold stage uses variants 0–3. The warm stage uses variants 4–7
  with the same prefix and four different questions. The replay stage repeats the exact cold prompts.
  V1's warm stage was an exact replay.
- The 240K stage makes three serial requests with distinct seeded filler.
  Together with the 12 canaries this produces 15 checks. Cache flush is
  attempted before the stage. Three samples give a useful range but little
  evidence about tail latency.

The private report includes TTFT sample count, range, median and sample
standard deviation. A single observation has no sample standard deviation.
Record the suite name alongside published results and compare like workloads.

The client hashes the exact suite file and records the harness Git revision
when available. It reads `checkpoint_revision` and `runtime_image_digest`
from the selected model entry when the server supplies those extensions.
Otherwise use `--checkpoint-revision` and `--runtime-image-digest sha256:…`
with verified values. Both CLIs accept these flags. Missing fields stay
unknown and conflicting values stop the run.

## Fair comparisons

- Run the client off-cluster over the same network path.
- Keep model, hardware, quantization, sampling, prompt/output token lengths,
  and concurrency fixed for configuration A/B tests.
- Flush prefix cache before cold scenarios and never flush before the paired
  warm scenario.
- Compare actual usage token counts, not character counts.
- Report thinking and non-thinking modes separately.
- Treat speculative-acceptance and Mamba-state metrics as model-specific.
- Do not infer quality from throughput. These canaries detect only obvious
  serving regressions.

### Measurement rules

- Streaming responses must end with `[DONE]` or a finish reason. An early
  disconnect counts as a failure even if a partial answer matches a canary.
  Fixed-length output mismatches are flagged separately.
- Missing prompt usage falls back to the prepared token count, excluding
  chat template overhead. Each host's valid telemetry polls and coverage are
  recorded in the JSON and Markdown notes. SSH errors omit the command.
- A 200 stream that carries an `error` event, or that ends with no content,
  reasoning, or completion usage, counts as a failed request.
- Each request records `completion_tokens_source`: `usage`, `tokenize`, or
  `char_estimate`. Scenario summaries report
  `completion_tokens_estimated_requests`, and the run notes name any scenario
  whose throughput relies on the characters/4 estimate.
- Canaries use `exact` matching by default: the whole reply must equal the
  expected answer after trimming whitespace, quotes, markdown emphasis, a
  trailing period, a leading `<think>` block, and case. Set `"match":
  "contains"` on a case or scenario to accept the answer as a standalone token
  in a longer reply. Passkey scenarios default to `contains`.
- `per_request_decode_tps` is `(completion_tokens - 1) / (e2e - ttft)`, since
  the first token arrives at TTFT.
- Unique prompts use the suite seed, scenario name and request index.
  Shared prompts use the same group seed and a configurable variant offset.

Runs made before these rules are not directly comparable on canary pass
counts or per-request decode rate. The decode rate is slightly lower now, and
canary checks are stricter. Earlier runs also used different unique-prompt
text of the same length.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Result handling

Raw results are ignored because they can contain generated text, model names,
and operational telemetry. Review and sanitize an artifact before force-adding
it to version control. Run `python3 scripts/check_publication_hygiene.py` before
committing a curated report; CI also scans the full reachable history.

## Capability benchmarks

| Benchmark | What it measures | Standard sample | Results by configuration |
| --- | --- | --- | --- |
| [tool-eval-bench](https://github.com/SeraphimSerapis/tool-eval-bench) | Mock-tool selection, arguments, multi-step behavior, and safety gates. | 15-scenario smoke test, then 69 scenarios across three trials. Reports mean score, Pass@3, Pass^3, and the safety gate. | [Tool-use quality](results/README.md#tool-use-quality) |
| [NVIDIA RULER v1](https://github.com/NVIDIA/RULER) | Synthetic long-context retrieval, tracking, aggregation, and question answering. | Two examples from each of 13 tasks at 4K, 32K, and 128K, for 78 cases. Reports macro scores by length. | [Capability benchmarks](results/README.md#capability-benchmarks) |
| [LongBench v2](https://github.com/THUDM/LongBench) | Multiple-choice reasoning across six long-context domains. | 24 direct-answer questions across six domains. Reports accuracy, truncation, and unparseable answers. | [Capability benchmarks](results/README.md#capability-benchmarks) |
| [τ²-Bench](https://github.com/sierra-research/tau2-bench/blob/main/docs/running-the-benchmark.md) | Tool-using agents completing tasks with a simulated user in airline, retail, and telecom environments. | Three text simulations per domain, one trial per task. Reports tasks with full reward. | [Capability benchmarks](results/README.md#capability-benchmarks) |

The RULER, LongBench, and τ²-Bench samples were first run for the
[Qwen3.8-Flash-Next pilot](results/2026-11-21-qwen38-flash-next-nvfp4-tensorfold-external-evals.md),
which set the standard profile. They are small screening samples, not
leaderboard runs. Local τ²-Bench uses the candidate as agent, simulated user,
and natural-language assertion judge, so its scores use different simulator and
judge settings from the released leaderboard and are not comparable with it.

## Agent pilots

Run these optional profiles separately from the standard suite. They use
[Harbor](https://github.com/harbor-framework/harbor) 0.28.0 with Terminus 2,
one attempt per task and temperature zero. Choose the same protocol for both
profiles and record the effective reasoning settings, checkpoint, template
and runtime alongside each report.

| Protocol | Agent time per task | Turn limit | Reasoning |
| --- | ---: | ---: | --- |
| `pilot` (default) | 10 minutes | 32 | Endpoint defaults |
| `extended-low` | 60 minutes | 128 | Requests thinking enabled and low reasoning effort |

For `extended-low`, add `--protocol extended-low` and use a fresh run ID
such as `"extended-low-$profile"` in the example below. The endpoint must
support `chat_template_kwargs.enable_thinking=true` and `reasoning_effort=low`.
Check the server logs for the effective settings. A comparison with the
default pilot changes both the budget and reasoning, so it cannot isolate
the effect of either change.

| Profile | Sample | Measurement |
| --- | --- | --- |
| `terminal` | [Terminal-Bench 4.1](https://github.com/harbor-framework/terminal-bench/releases/tag/v4.1.0), ten fixed CPU tasks | Tasks receiving full credit and mean verifier reward |
| `sweep` | [SWE-sweep](https://github.com/facebookresearch/swe-sweep), one dateutil repository | Credited subtasks out of ten after the regression check |

Use a disposable Linux VM with Git, Python 3.12+, Docker Engine, Compose v2
and Buildx. Keep credentials, SSH forwarding and host shares out of the VM.
The controller needs an isolated, trusted route to the unauthenticated model.
The setup phase fetches packages. The scored agent and separate verifier
phases run with Harbor networking disabled. Tasks execute untrusted commands.
Plan for up to three concurrent trials with two CPUs and 6 GiB per container.
On ARM64 the runner substitutes the matching [CPython standalone build](https://github.com/astral-sh/python-build-standalone/releases/tag/20260924)
and SHA-256 in the SWE-sweep verifier image. Grading code stays unchanged.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install harbor==0.28.0
mkdir -p .bench-runs
git clone --filter=blob:none --no-checkout --branch v4.1.0 https://github.com/harbor-framework/terminal-bench.git .bench-runs/terminal
git clone --filter=blob:none --no-checkout https://github.com/facebookresearch/swe-sweep.git .bench-runs/sweep
for profile in terminal sweep; do
  python scripts/run_agent_benchmarks.py --profile "$profile" \
    --source ".bench-runs/$profile" --run-id "pilot-$profile" \
    --model served-model-name --base-url http://inference-host:8000/v1 || break
done
```

Use `--install-only` and a separate run ID to check agent setup without inference.
The [runner](scripts/run_agent_benchmarks.py) exports pinned Git objects.
Each new run requires a fresh ID. Review the private job log, trial exceptions,
verifier output and `summary.json` under `.bench-runs/<run-id>/`. Graded agent
timeouts retain their verifier reward. Missing grades, infrastructure errors
and invalid rewards suppress the overall mean. Count shell calls from the
trajectory and exclude completion markers. Agent time excludes setup and
verification. Never upload the raw job to a public registry.

Publish only reviewed measurements in a curated report. Add the report to
the matching configuration’s `external_evals` in `results/catalog.json` and
regenerate the summary. Keep the two profiles separate and label the agent,
budget and coverage. These small samples cannot reproduce full leaderboard
scores or scores from a different harness.

## OpenEvals local baseline

The [Pi runner](scripts/run_openevals.py) measures three suites from the
[OpenEvals v0.3 index](https://huggingface.co/spaces/OpenEvals/local-llm-leaderboard).
Use a fresh run ID per model. Keep the pinned tasks and limits fixed across comparisons.

| Suite | Local coverage | Scoring |
|---|---:|---|
| [DeepSWE](https://huggingface.co/datasets/datacurve/deep-swe) | 113/113 | Baseline and new tests must both pass. Apply the three [OpenEvals verifier fixes](https://github.com/NielsRogge/harbor-hf-jobs/blob/f7e4192b11cfd0c80c84a15644e75444cad32f91/harbor_hf/benchmarks/deep_swe.py) with offline wheels. |
| [Terminal-Bench 2.1](https://github.com/harbor-framework/terminal-bench-2-1/tree/7131e4375048a0e408a8fb404b5f499d726b695b) | 37/88 scored tasks | Fixed offline CPU sample listed in the runner. Run the task's pytest tests in a fresh container with the submission filesystem and preinstalled dependencies. |
| [AutomationBench](https://github.com/zapier/AutomationBench/tree/6d210543b7a046f0f451c828cd2dadef774276eb) | 300/300 | All assertions must pass. Use OpenEvals' sample `16f725b25a1b`, 50 simulated tasks per domain, up to 50 steps each. |

Report local per-suite pass rates only. The selected terminal tasks, offline
network policy, single attempt, fixed high effort, and local Pi driver differ
from the board. No official index or leaderboard rank can be inferred. The
driver uses Pi 1.10.0, a 262,144-token working context and at most 32,768
generated tokens per request. Coding tasks get 2.5 times their agent time
budget. The grader assesses the files remaining on timeout. Two workers
run one coding task and one simulated automation at a time.

### Fixed 50-task comparison

Use [pilot v1](scripts/openevals-pilot-v1.json) for each model. The runner
checks the ordered IDs against a pinned digest and the upstream task sets.
It alternates Terminal-Bench and DeepSWE in one queue and rotates through
the six AutomationBench domains in a second queue. Both run in parallel.
Keep the same high reasoning request, 32,768-token output cap and time
limits across models. Record any unsupported provider settings separately.

| Suite | Selection | Agent limit per task | Grading or export allowance |
|---|---|---:|---:|
| DeepSWE | Two each from Go, JavaScript, Python, Rust and TypeScript | 45 min | 12 min |
| Terminal-Bench 2.1 | Ten fixed offline tasks | 25 min | 5 min |
| AutomationBench | Five per domain from the pinned sample | 27 min per Pi invocation | 28 min total per task including export |

The coding budgets add up to 14 h 30 min and the automation budgets to
14 h. Setup, container snapshots, cleanup and scheduling add overhead.
A coding timeout grades the work left on disk. A missing verifier result
or an incomplete automation export leaves the trial ungraded. Compare
only matched, graded tasks and disclose incomplete coverage.

Prepare the VM as below and copy the pilot JSON next to the runner. Cache
the 20 amd64 images named by the selected task files before freezing.
The initial check creates a private, exclusive `pilot-v1.lock.json` in the VM.
Reuse that file and VM for each model. The comparison ID covers the ordered
task IDs, input hashes, exact image IDs, Pi version, runner and budgets.
A mismatch blocks the run. Keep the lock private with the trial evidence.

```bash
args=(--model "$MODEL" --base-url "$BASE_URL" --run-id "$RUN_ID" --pilot-day "$DAY")
# First model only, after checking the direct endpoint and preloading images.
python3 scripts/run_openevals.py "${args[@]}" --check --freeze-pilot
# Each model, with a new run ID and its authorized day (YYYY-MM-DD).
python3 scripts/run_openevals.py "${args[@]}" --check
python3 scripts/run_openevals.py "${args[@]}"
```

The pilot admits inference from 07:00 until 22:30 America/New_York on the
specified day. The runner terminates by 22:55. Schedule an independent
service stop at 22:55 and kill the full process group for the overnight
review window. Leave incomplete runs stopped. The pilot never changes
model routing or starts another model automatically. Omitting
`--pilot-day` selects the larger local baseline without these time limits.


### Prepare and run

Use a disposable, mount-free Linux VM with Docker, Bash, curl, Python 3.12+
and venv. The task images require Linux amd64 support. On ARM Linux enable
x86 execution inside the VM first. Allocate at least 16 GiB RAM and ample
scratch space. Setup pulls large images over the course of the run. The
runner removes task images that it pulled after each trial. Use a dedicated
Docker daemon with no other workloads. Keep host shares, SSH agents, real
API credentials and private data out of the VM.

1. Accept DeepSWE access terms separately. On an authorized machine export
   only `task.toml`, `instruction.md`, `environment/Dockerfile`, `tests/test.patch`
   and `tests/test.sh` per task at revision
   `6d6f134460c137e24c6bb7e1e69954116ea9dbb3`. Transfer those files into
   `ds/tasks/<name>/` under a private VM work directory. Leave credentials
   and reference solutions behind.
2. Copy the two OpenEvals scripts into `scripts/` there. Run
   `bash scripts/prepare_openevals.sh` once from that directory. This fetches
   pinned sources, verifies the AutomationBench sample and stages graders.
3. Set `MODEL`, `BASE_URL` (a direct, credential-free, single-model
   OpenAI-compatible endpoint ending in `/v1`) and `RUN_ID` in the VM.
   Validate without generating text, then start when the endpoint is available.

```bash
args=(--model "$MODEL" --base-url "$BASE_URL" --run-id "$RUN_ID")
python3 scripts/run_openevals.py "${args[@]}" --check
python3 scripts/run_openevals.py "${args[@]}"
```

For scheduled jobs, add `--not-before` with an offset-aware ISO 8601
timestamp as a second guard. The runner checks the served model on every
request. Sandbox networking is disabled. A local relay accepts chat
completions for the selected model only. AutomationBench uses the upstream
Pi adapter with simulated APIs and built-in tools disabled.

Inspect `.bench-runs/<run-id>/summary.json` for graded counts, passes and
infrastructure errors. A partial suite has no final percentage. A worker
pauses after three consecutive infrastructure failures. To pause manually,
create `STOP` in the run directory. Active trials finish first. Remove the
marker before resuming with the same command. The lock prevents duplicate
execution in that directory. Resuming skips graded tasks and retains prior
attempts. Keep raw artifacts private. Review and sanitize results separately
before publishing.


### Import the fixed OpenEvals pilot

After the run has closed, import its verified aggregates from the dedicated
evaluation guest. Use the matching run ID for each date.

```sh
python3 scripts/import_openevals.py glm-20270101 --ssh-config "$GUEST_SSH_CONFIG"
python3 scripts/generate_results_summary.py --check
```

The other IDs are `deepseek-20270102` and `tencent-20270103`. Use
`--root PATH` for an offline copy containing the pilot lock and run directories.
Use `--dry-run` to inspect aggregates or `--check` to verify a saved result.
The importer checks the frozen input lock, model, task order and limits.
It records only aggregate counts in the catalog's `openevals` section and
refreshes [the results table](results/README.md). An existing result with
different counts requires manual review. The site reads the same catalog
on its next build. No serving benchmark, throughput score or safety badge
is inferred from this pilot.

## Published baselines

[Build the Spark Bench website](site/README.md) for a browsable catalog of the
published serving configurations. The website uses [HeroUI](https://heroui.com/)
for its design, including buttons, cards, and status chips.

[Compare all published baselines](results/README.md) for the cross-model table,
decode and prefill charts, and the process for adding future results.

[Open the model selection dashboard](results/MODEL-GUIDE.md) for a workload-first
view of what each model family is good at, when not to use it, and which tested
configuration to choose.

The [results comparison](results/README.md#model-checkpoints) and model dashboard
also identify the exact pinned checkpoint used by each recommended benchmark,
the upstream base model, and one community uncensored/abliterated alternative.
Alternative checkpoints are discovery links only unless an individual report
explicitly benchmarks them.

GLM-5.3 Flash scored [96/100 with thinking off](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md), [99/100 with low effort](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) and [100/100 with a tuned calculator instruction](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md) on December 13. All three passed the safety gate on tool-eval-bench v3.2.0.

The [December 14 GLM agent pilots](results/2026-12-14-glm53-flash-2x-agent-pilots.md)
cover Terminal-Bench 4.1 and SWE-sweep on the same thinking-off deployment.
Eight of ten terminal tasks reached the ten-minute deadline. The report
separates timeouts, turn limits and submitted work that failed verification.

The [extended low-effort comparison](results/2026-12-14-glm53-flash-2x-extended-low.md)
repeated the same tasks with 60 minutes and 128 turns per attempt.
It compares verifier results, timeouts, shell activity and estimated GPU energy.

The [December 20 GLM capability samples](results/2026-12-20-glm53-flash-2x-low-capabilities.md)
used low reasoning effort. GLM scored 73.08% on RULER at 128K, answered
9 of 24 LongBench questions correctly and earned full credit on 8 of 9
τ²-Bench tasks.

<!-- baselines:start -->

- 2026-12-20 · [Qwen4 35B-A3B BF16 (SGLang, 2 Sparks, TP=2, 256K, low effort)](results/2026-12-20-qwen4-35b-a3b-bf16-sglang-2x-262k.md)
- 2026-12-20 · [Muse Glimmer 1.5 30B NVFP4 + DFlash-2 (SGLang, 1 Spark, TP=1, 256K, low effort)](results/2026-12-20-muse-glimmer-15-30b-nvfp4-dflash2-sglang-1x-262k.md)
- 2026-12-19 · [Muse Glimmer 1.5 30B BF16 (SGLang, 1 Spark, TP=1, 256K, low effort)](results/2026-12-19-muse-glimmer-15-30b-bf16-sglang-1x-262k.md)
- 2026-12-15 · [DeepSeek V4.1 Flash 1214 EXL3 v3 2.92 bpw (TensorFold native, 2 Sparks TP=2, 1M, 4 streams)](results/2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m.md) · [Tool eval complete, safety passed](results/2026-12-15-deepseek-v41-flash-1214-exl3-v3-tensorfold-2x-1m-tool-eval.md)
- 2026-12-13 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools and agents, thinking off)](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md) · [Tool eval complete, safety passed](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-2x-1m-tool-eval.md)
- 2026-12-13 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools and agents, low effort)](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md) · [Tool eval complete, safety passed](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-2x-1m-tool-eval.md)
- 2026-12-13 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, tools only, low effort, prompt-tuned)](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md) · [Tool eval complete, safety passed](results/2026-12-13-glm53-flash-exl3-tensorfold-130-dflash2-p4-tool-policy-v1-low-totals-2x-1m-tool-eval.md)
- 2026-11-21 · [Inkling 2 Mini NVFP4 (vLLM, DSpark7, 1 Spark, 262K)](results/2026-11-21-inkling-2-mini-nvfp4-vllm-1spark-262k.md) · [Tool eval complete, safety failed](results/2026-11-21-inkling-2-mini-nvfp4-vllm-1spark-262k-tool-eval.md)
- 2026-11-21 · [Qwen3.8-Flash-Next NVIDIA NVFP4 (vLLM 0.34.0, BF16 KV)](results/2026-11-21-qwen38-flash-next-nvfp4-vllm034-2x-262k.md) · [Tool eval complete, safety failed](results/2026-11-21-qwen38-flash-next-nvfp4-vllm034-2x-262k-tool-eval.md)
- 2026-11-20 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.3.0, DFlash2, P4, recipe a691916c)](results/2026-11-20-glm53-flash-exl3-tensorfold-130-dflash2-p4-2x-1m.md) · [Tool eval complete, safety failed](results/2026-11-20-glm53-flash-exl3-tensorfold-130-dflash2-p4-2x-1m-tool-eval.md)
- 2026-11-08 · [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold v1.1.4, 1 Spark, 262K, recipe 20e15e4)](results/2026-11-08-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-20e15e4.md) · [Tool eval complete, safety failed](results/2026-11-08-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-20e15e4-tool-eval.md)
- 2026-11-08 · [NousResearch Arete-27B (SGLang, FP8 KV, 1 Spark, 262K)](results/2026-11-08-arete-27b-sglang-fp8kv-1spark-262k.md) · [Tool eval complete, safety passed](results/2026-11-08-arete-27b-sglang-fp8kv-1spark-262k-tool-eval.md)
- 2026-11-08 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold 1.1.9, DFlash2, recipe 13f2464)](results/2026-11-08-glm53-flash-exl3-tensorfold-1104-dflash2-2x-1m.md) · [Tool eval complete, safety failed](results/2026-11-08-glm53-flash-exl3-tensorfold-1104-dflash2-2x-1m-tool-eval.md)
- 2026-10-25 · [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams, recipe 27741e17)](results/2026-10-25-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-27741e.md) · [Tool eval incomplete, safety passed](results/2026-10-25-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-27741e-tool-eval.md)
- 2026-10-24 · [GLM-5.3 Flash EXL3 4 bpw (TensorFold v0.6.0, DFlash2, recipe 3fd60dfc)](results/2026-10-24-glm53-flash-exl3-tensorfold-v060-dflash2-2x-1m.md) · [Tool eval complete, safety failed](results/2026-10-24-glm53-flash-exl3-tensorfold-v060-dflash2-2x-1m-tool-eval.md)
- 2026-10-24 · [Recursive Flint NVFP4 GGUF (llama.cpp b11856, -np 1, 1 Spark, 262K)](results/2026-10-24-flint-nvfp4-gguf-llamacpp-1x-262k.md) · [Tool eval complete, safety passed](results/2026-10-24-flint-nvfp4-gguf-llamacpp-1x-262k-tool-eval.md)
- 2026-10-24 · [Qwen3.6-35B-A3B NVFP4 (vLLM GB10 + MiaAI-Lab patch, MTP 2, 1 Spark, 262K)](results/2026-10-24-qwen36-35b-a3b-nvfp4-vllm-mtp2-1x-262k.md) · [Tool eval complete, safety failed](results/2026-10-24-qwen36-35b-a3b-nvfp4-vllm-mtp2-1x-262k-tool-eval.md)
- 2026-10-19 · [DeepSeek V4.1 Flash 1017 EXL3-EAQ 2.9 bpw (TensorFold native, 2 Sparks TP=2, 262K, 4 streams)](results/2026-10-19-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k.md) · [Tool eval incomplete, safety passed](results/2026-10-19-deepseek-v41-flash-1017-exl3-eaq-tensorfold-2x-262k-tool-eval.md)
- 2026-10-18 · [DeepSeek V4 Flash DSpark (Anemll DSpark vLLM 0.1.1, original July deployment, 2 Sparks TP=2, 1M, thinking off)](results/2026-10-18-deepseek-v4-flash-dspark-2x-orig-1m.md) · [Tool eval complete, safety passed](results/2026-10-18-deepseek-v4-flash-dspark-2x-orig-1m-tool-eval.md)
- 2026-10-18 · [Nemotron 3.5 Super VL 120B-A12B NVFP4 (vLLM + DFlash LiLiCorr, 1 Spark, 1M, thinking off)](results/2026-10-18-nemotron35-super-vl-nvfp4-vllm-dflash-1m.md) · [Tool eval complete, safety failed](results/2026-10-18-nemotron35-super-vl-nvfp4-vllm-dflash-1m-tool-eval.md)
- 2026-10-18 · [Qwen3.8-Flash-Next FP4-Local QAD (TensorFold, 1 Spark, native 262K, thinking off)](results/2026-10-18-qwen38-flash-next-fp4-local-tensorfold-1spark-262k.md) · [Tool eval incomplete, safety passed](results/2026-10-18-qwen38-flash-next-fp4-local-tensorfold-1spark-262k-tool-eval.md)
- 2026-10-18 · [DeepSeek V4 Flash Vision-Exp (Anemll vLLM DSpark, TP=2, 1M, thinking off)](results/2026-10-18-deepseek-v4-flash-vision-exp-dspark-2x-1m.md) · [Tool eval complete, safety failed](results/2026-10-18-deepseek-v4-flash-vision-exp-dspark-2x-1m-tool-eval.md)
- 2026-10-18 · [MiniCPM-V 4.7 35B-A3B EXL3 6.08bpw (ExLlamaV3, native 262K, thinking off)](results/2026-10-18-minicpm-v47-exl3-262k.md) · [Tool eval incomplete, safety failed](results/2026-10-18-minicpm-v47-exl3-262k-tool-eval.md)
- 2026-10-17 · [Qwen3.8 27B MLX 4-bit (TensorFold, native 262K, thinking off)](results/2026-10-17-qwen38-27b-tensorfold-262k.md) · [Tool eval incomplete, safety failed](results/2026-10-17-qwen38-27b-tensorfold-262k-tool-eval.md)
- 2026-10-17 · [Nemotron 3.5 Bolt 74B-A9B 24GB (TensorFold, native 262K)](results/2026-10-17-nemotron35-bolt-tensorfold-262k.md) · [Tool eval complete, safety failed](results/2026-10-17-nemotron35-bolt-tensorfold-262k-tool-eval.md)
- 2026-10-08 · [Qwen3.8-Flash-Next NVIDIA NVFP4 (TensorFold, 1M YaRN)](results/2026-10-08-qwen38-flash-next-nvfp4-tensorfold-1m.md) · [Tool eval incomplete, safety passed](results/2026-11-21-qwen38-flash-next-nvfp4-tensorfold-tool-eval.md)
- 2026-10-03 · [Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV, 2200 MHz)](results/2026-10-03-qwen38-mia-nvidia-fp8kv-native-262k-2200mhz.md)
- 2026-10-03 · [GLM-5.3 Flash NVFP4 (vLLM, low reasoning)](results/2026-10-03-glm53-flash-nvfp4-vllm-native-262k-low-reasoning.md)
- 2026-10-02 · [Qwen3.8 27B NVFP4 (SGLang)](results/2026-10-02-qwen38-27b-nvfp4-sglang-native-262k.md)
- 2026-10-02 · [Qwen3.8 27B Uncensored FP8 (SGLang)](results/2026-10-02-qwen38-27b-uncensored-fp8-sglang-native-262k.md)
- 2026-10-02 · [DeepSeek V4 Flash 0731 EXL3/SparkInfer](results/2026-10-02-deepseek-v4-flash-0731-sparkinfer-384k.md)
- 2026-10-01 · [GLM-5.3 Flash EXL3/TR3 4 bpw (TensorFold v0.6.0)](results/2026-10-01-glm53-flash-exl3-tensorfold-v060-1m.md)
- 2026-09-15 · [GLM-5.3 Flash EXL3/TR3 4 bpw (refreshed recipe)](results/2026-09-15-glm53-flash-exl3-tr3-4bpw-850k.md)
- 2026-09-15 · [DeepSeek V4.1 Flash EXL3 2.9 bpw](results/2026-09-15-deepseek-v41-flash-exl3-2.9bpw-600k.md)
- 2026-09-07 · [Qwen3.8-Flash-Next NVIDIA NVFP4 (Mia vLLM, FP8 KV)](results/2026-09-07-qwen38-mia-nvidia-fp8kv-native-262k.md)
- 2026-09-03 · [Qwen3.8-Flash-Next-NVFP4 (Mia vLLM, 2200 MHz)](results/2026-09-03-qwen38-flash-next-vllm-mia-yarn-1m-2200mhz.md)
- 2026-08-31 · [Qwen3.8-Flash-Next-NVFP4 (Mia vLLM)](results/2026-08-31-qwen38-flash-next-vllm-mia-yarn-1m.md)
- 2026-08-29 · [Qwen3.8-Flash-Next-NVFP4](results/2026-08-29-qwen38-flash-next-nvfp4-native-262k.md)
- 2026-08-29 · [GLM-5.3-Flash-EXL3](results/2026-08-29-glm53-flash-exl3-native-1m.md)

<!-- baselines:end -->
