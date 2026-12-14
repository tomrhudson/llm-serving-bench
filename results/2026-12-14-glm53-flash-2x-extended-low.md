# GLM-5.3 Flash on two DGX Sparks · Extended agent run

December 14, 2026 · TensorFold 1.3.0 · Terminus 2 · Low-effort thinking

**GLM passed 2 of 10 Terminal-Bench tasks**, up from zero on the
[original pilot](2026-12-14-glm53-flash-2x-agent-pilots.md).
It passed all 15 database compaction checks in 8 minutes 35 seconds.
The embedding drift task passed all 11 checks on the files left at the
one-hour deadline. The other eight tasks timed out without earning credit.

**SWE-sweep stayed at 0 of 10 dateutil subtasks.** Both runs reached the
turn limit with an empty patch. The extended run used less than 15 minutes
of its hour.

## What changed

Both runs used the same ten Terminal-Bench 4.1 CPU tasks and the same
SWE-sweep dateutil repository. Each had one attempt per task, up to three
concurrent trials, temperature zero and independent verification. Three
settings changed together. The comparison cannot isolate their effects.

| Setting | Original pilot | Extended run |
| --- | ---: | ---: |
| Time per task | 10 min | 60 min |
| Agent turns allowed | 32 | 128 |
| Thinking | Off | Low effort |

## Where the time went

The terminal job took **5.7 times as long** and completed just one more
agent turn across all ten tasks. The busiest task used 37 of its 128 turns.
For seven timed-out tasks, the last recorded agent turn came more than
30 minutes before the deadline. The logs do not establish what the agent
would have produced with more time.

Harbor advertised 8,192 output tokens in the model metadata. Seven completed
responses exceeded that value. The longest contained 15,803 tokens. The
server recorded all 165 completed terminal requests with thinking enabled
and low effort. Their output token total matched the agent records. A useful
next experiment would set and verify a per-response token cap while holding
the task budget and reasoning settings fixed.

| Terminal-Bench 4.1 | Original pilot | Extended run |
| --- | ---: | ---: |
| Full passes | 0/10 | 2/10 |
| Valid verifier results | 10/10 | 10/10 |
| Reached time limit | 8 | 9 |
| Reached turn limit | 1 | 0 |
| Job duration | 34m 01s | 3h 14m 28s |
| Recorded turns | 164 | 165 |
| Shell calls | 350 | 296 |
| Input tokens | 2,498,519 | 4,073,821 |
| Output tokens | 90,027 | 217,753 |
| Estimated GPU energy | 43.5 Wh | 247.6 Wh |

At the job level this was about 0.62 successful tasks per hour and 124 Wh
of GPU energy per pass, including work on unsuccessful tasks. The original
pilot had no successes, so energy per pass was undefined.

## Task results

The two checks columns show verifier checks passed before and after the change.
The remaining columns describe the extended run. Check counts can include
unchanged behavior and depend on earlier checks. Only the verifier reward
determines a full pass. Timeouts and passes can overlap.

| Task | Original checks | Extended checks | Grade | End | Turns | Shell calls | Output tokens |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: |
| `batched-eval-parity` | 0/5 | 0/5 | Fail | Time limit | 36 | 47 | 27,990 |
| `data-anonymization` | 0/8 | 6/8 | Fail | Time limit | 23 | 44 | 20,303 |
| `embedding-drift-monitor` | 3/11 | 11/11 | **Pass** | Time limit | 19 | 28 | 23,226 |
| `mvcc-lsm-compaction` | 11/15 | 15/15 | **Pass** | Submitted | 9 | 15 | 8,974 |
| `pretrain-shard-corruption` | 4/12 | 4/12 | Fail | Time limit | 4 | 23 | 4,208 |
| `risk-scorer-replay` | 1/5 | 1/5 | Fail | Time limit | 13 | 35 | 23,325 |
| `session-window-debug` | 5/9 | 7/9 | Fail | Time limit | 10 | 17 | 20,537 |
| `telecom-entity-resolution` | 0/10 | 5/10 | Fail | Time limit | 37 | 50 | 53,776 |
| `vf2-speedup-networkx` | 0/60 | 0/60 | Fail | Time limit | 6 | 12 | 17,882 |
| `wal-recovery-ordering` | 93/97 | 95/97 | Fail | Time limit | 8 | 25 | 17,532 |

## SWE-sweep

The verifier received a zero-byte patch in both runs. It recorded no new
regressions, no partial resolutions and no fixes in the extended run.
The agent spent much of its budget inspecting files. Of 154 shell calls,
120 began with `nl`, which displays numbered lines. That pattern also
appeared in the original run. More turns allowed more inspection without
producing a change for the verifier to test.

| dateutil 2.6.0 | Original pilot | Extended run |
| --- | ---: | ---: |
| Subtasks resolved | 0/10 | 0/10 |
| Agent time | 3m 29s | 14m 37s |
| Job duration | 4m 08s | 15m 16s |
| Turns | 32 | 128 |
| Shell calls | 48 | 154 |
| Calls starting with `nl` | 36 | 120 |
| Input tokens | 686,111 | 7,271,683 |
| Output tokens | 4,944 | 24,850 |
| Estimated GPU energy | 4.6 Wh | 18.7 Wh |

Across both benchmarks the extended cycle took **3h 29m 44s** and used
an estimated **266.3 Wh** of GPU energy. All 293 completed model requests
used low-effort thinking. Both jobs returned valid grades for every trial.

## Reproduction and interpretation

- [Extended runner](https://github.com/tomrhudson/llm-serving-bench/blob/6c11d944b6c5e166e1e8e536316de3a690d0f5f6/scripts/run_agent_benchmarks.py) with `--protocol extended-low` for each [profile](../README.md#agent-pilots).
- [Terminal-Bench 4.1](https://github.com/harbor-framework/terminal-bench/tree/4070d6cef56a7d20cb5dc98d5e10ada88a6b9440) and [SWE-sweep](https://github.com/facebookresearch/swe-sweep/tree/3cd65a2d8dd9275da8ec24963aa807ebff9243f2) use fixed local samples. These results cannot be compared directly to full leaderboards or other agents.
- The [original deployment](2026-12-14-glm53-flash-2x-agent-pilots.md#reproduction) supplied the same EXL3 4 bpw model, DFlash2 drafter, TensorFold image and tool-policy-v1 template across two Sparks. Terminus 2 used its own prompt. Only requests to the benchmark endpoint carried the new reasoning settings.
- Harbor 0.28.0 with LiteLLM 1.113.4 on a Linux ARM64 VM with eight CPUs and 20 GiB memory. The same Docker limits, offline agent and verifier phases, and ARM64 verifier interpreter applied.
- Job duration includes setup and grading. Agent time excludes both. Token counts include repeated context and omit unfinished responses. Shell calls exclude completion markers.
- Energy estimates integrate GPU power sampled about every ten seconds on both Sparks over each entire job. They include any concurrent GPU activity and exclude VM and other system power. These are estimates of GPU energy only.
