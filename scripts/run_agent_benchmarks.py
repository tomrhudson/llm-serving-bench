"""Opt-in, offline agent pilots. Run only in a disposable Linux Docker VM."""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import tarfile
import tomllib
from urllib.parse import urlsplit
from urllib.request import urlopen

HARBOR = "0.28.0"
AGENT = "terminus-2"
# Agent seconds, turns, per-request reasoning effort (None uses server defaults).
PROTOCOLS = {"pilot": (600, 32, None), "extended-low": (3600, 128, "low")}
PROFILES = {
    "terminal": (
        "harbor-framework/terminal-bench",
        "4070d6cef56a7d20cb5dc98d5e10ada88a6b9440",
        ("session-window-debug", "wal-recovery-ordering", "batched-eval-parity",
         "embedding-drift-monitor", "data-anonymization", "risk-scorer-replay",
         "mvcc-lsm-compaction", "pretrain-shard-corruption",
         "telecom-entity-resolution", "vf2-speedup-networkx"),
    ),
    "sweep": (
        "facebookresearch/swe-sweep",
        "3cd65a2d8dd9275da8ec24963aa807ebff9243f2",
        ("swe-sweep__dateutil",),
    ),
}


def arm_verifier(dockerfile: str) -> str:
    """Select the same CPython standalone release for a native ARM64 VM."""
    replacements = {
        "-x86_64-unknown-linux-gnu-install_only_stripped":
            "-aarch64-unknown-linux-gnu-install_only_stripped",
        "269b2c99e4db15b242bf01832f4fea1e8f1a664f273cff519393f296e9820b41":
            "c8499b61252c433280f134df954464d19811527b31cb920c35fc6967c1222e35",
    }
    for original, target in replacements.items():
        if dockerfile.count(original) != 1:
            raise ValueError("Unexpected SWE-sweep interpreter pin")
        dockerfile = dockerfile.replace(original, target)
    return dockerfile


def stage(profile: str, source: Path, output: Path) -> list[Path]:
    """Export only the pinned Git objects, ignoring any working tree changes."""
    _, revision, names = PROFILES[profile]
    paths = [f"tasks/{name}" for name in names]
    tasks = [output / path for path in paths]
    for task in tasks:
        archive = output / f"{task.name}.tar"
        subprocess.run(["git", "-C", source, "archive", "-o", archive.resolve(),
                        f"{revision}:tasks/{task.name}"], check=True)
        with tarfile.open(archive) as bundle:
            bundle.extractall(task, filter="data")
        path = task / "task.toml"
        text = path.read_text()
        for phase in ("agent", "verifier"):
            section = f"[{phase}]\n"
            if "network_mode" not in tomllib.loads(text)[phase]:
                text = text.replace(section, section + 'network_mode = "no-network"\n', 1)
        config = tomllib.loads(text)
        if (config["verifier"]["environment_mode"] != "separate"
                or config["environment"].get("gpus", 0)
                or any(config[p].get("network_mode") != "no-network"
                       for p in ("agent", "verifier"))):
            raise ValueError(f"Unexpected isolation settings for {task.name}")
        path.write_text(text)
        if profile == "sweep" and platform.machine() in ("aarch64", "arm64"):
            dockerfile = task / "tests/Dockerfile"
            dockerfile.write_text(arm_verifier(dockerfile.read_text()))
    return tasks


def agent_settings(protocol: str) -> dict:
    seconds, turns, effort = PROTOCOLS[protocol]
    kwargs = {
        "temperature": 0, "max_turns": turns,
        "record_terminal_session": False, "use_responses_api": False,
        "model_info": {"max_input_tokens": 131072, "max_output_tokens": 8192,
                       "input_cost_per_token": 0, "output_cost_per_token": 0},
    }
    if effort:
        kwargs["llm_call_kwargs"] = {"extra_body": {
            "chat_template_kwargs": {"enable_thinking": True},
            "reasoning_effort": effort,
        }}
    return {"override_timeout_sec": seconds, "kwargs": kwargs}


def job(tasks: list[Path], model: str, base: str, output: Path, protocol: str = "pilot") -> dict:
    return {
        "jobs_dir": str(output.resolve()), "job_name": "trials",
        "n_concurrent_trials": min(3, len(tasks)), "n_samples": 1,
        "environment": {"type": "docker", "delete": True, "override_cpus": 2,
                        "override_memory_mb": 6144},
        "tasks": [{"path": str(t.resolve())} for t in tasks],
        "agents": [{
            "name": AGENT, "model_name": f"openai/{model}", "base_url": base,
            **agent_settings(protocol),
        }],
    }


def grade(result: dict, profile: str, model: str, protocol: str = "pilot") -> dict:
    """Extract only measurements. A missing or failed grader is never a zero."""
    agent = result["config"]["agent"]
    if (agent["name"] != AGENT or agent["model_name"] != f"openai/{model}"
            or any(agent.get(k) != v for k, v in agent_settings(protocol).items())):
        raise ValueError("Unexpected agent protocol")
    error = (result.get("exception_info") or {}).get("exception_type")
    if error not in (None, "AgentTimeoutError") or result.get("reward_valid") is not True:
        raise ValueError("Trial has no usable grade")
    rewards = result["verifier_result"]["rewards"]
    reward = rewards["reward"]
    if type(reward) not in (int, float) or not 0 <= reward <= 1:
        raise ValueError("Invalid reward")
    row = {"reward": reward, "timeout": error == "AgentTimeoutError"}
    if profile == "sweep":
        if rewards["grader_failed"] != 0 or rewards["n_subtasks"] != 10:
            raise ValueError("Incomplete SWE-sweep verifier")
        row["subtasks"] = 10
        if reward * 10 != round(reward * 10):
            raise ValueError("Unexpected subtask fraction")
        row["credited"] = round(10 * reward)
    timing = result["agent_execution"]
    elapsed = (datetime.fromisoformat(timing["finished_at"])
               - datetime.fromisoformat(timing["started_at"])).total_seconds()
    if elapsed < 0:
        raise ValueError("Invalid timing")
    row["agent_seconds"] = round(elapsed, 2)
    usage = result.get("agent_result") or {}
    for key in ("n_input_tokens", "n_output_tokens"):
        value = usage.get(key)
        row[key] = value if type(value) is int and value >= 0 else None
    return row


def summarize(directory: Path, profile: str, model: str, protocol: str = "pilot") -> dict:
    repo, revision, expected = PROFILES[profile]
    seconds, turns, effort = PROTOCOLS[protocol]
    rows = {}
    seen = set()
    for path in sorted(directory.glob("*/result.json")):
        result = json.loads(path.read_text())
        name = result["task_name"].removeprefix("terminal-bench/")
        if name not in expected or name in seen:
            raise ValueError("Unexpected or duplicate trial")
        seen.add(name)
        try:
            rows[name] = grade(result, profile, model, protocol)
        except (KeyError, TypeError, ValueError):
            continue
        trajectory = path.parent / "agent/trajectory.json"
        if trajectory.is_file():
            steps = json.loads(trajectory.read_text())["steps"]
            rows[name]["turns"] = sum(s["source"] == "agent" for s in steps)
            rows[name]["shell_calls"] = sum(
                c["function_name"] == "bash_command"
                for s in steps for c in s.get("tool_calls") or []
            )
    successes = [r for r in rows.values() if r["reward"] == 1]
    return {
        "profile": profile, "source": repo, "revision": revision, "harbor": HARBOR,
        "agent": AGENT, "seconds": seconds, "max_turns": turns,
        "protocol": protocol, "requested_reasoning_effort": effort,
        "architecture": platform.machine(),
        "expected": len(expected), "graded": len(rows),
        "incomplete": sorted(set(expected) - rows.keys()), "trials": rows,
        "full_credit": len(successes),
        "mean_reward": statistics.mean(r["reward"] for r in rows.values())
                       if len(rows) == len(expected) else None,
        "median_success_seconds": statistics.median(r["agent_seconds"] for r in successes)
                                  if successes else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    parser.add_argument("--protocol", choices=PROTOCOLS, default="pilot",
                        help="pilot uses server defaults. extended-low requests low-effort thinking")
    parser.add_argument("--source", type=Path, required=True, help="Upstream Git checkout")
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--install-only", action="store_true", help="Test setup without inference")
    args = parser.parse_args()
    base = args.base_url.rstrip("/")
    url = urlsplit(base)
    if (url.scheme not in ("http", "https") or not url.hostname or url.username is not None
            or url.query or url.fragment or url.path != "/v1"
            or not re.fullmatch(r"[\w.-]+", args.model)
            or not re.fullmatch(r"[a-zA-Z0-9][\w-]*", args.run_id)):
        parser.error("Use a credential-free /v1 URL, plain model ID and a unique run slug")
    if subprocess.check_output(["harbor", "--version"], text=True).strip() != HARBOR:
        parser.error(f"Install harbor=={HARBOR} in the evaluation VM")
    if not args.install_only:
        with urlopen(base + "/models", timeout=10) as response:
            if args.model not in [m["id"] for m in json.load(response)["data"]]:
                parser.error("The requested model is not served")
    os.umask(0o077)
    output = Path(".bench-runs") / args.run_id
    output.mkdir(parents=True)
    config = job(stage(args.profile, args.source, output), args.model, base, output, args.protocol)
    config["install_only"] = args.install_only
    path = output / "job.json"
    path.write_text(json.dumps(config, indent=2))
    env = {k: os.environ[k] for k in ("HOME", "PATH", "LANG") if k in os.environ}
    env.update(OPENAI_API_KEY="local-only", LITELLM_LOCAL_MODEL_COST_MAP="True")
    with (output / "harbor.log").open("w") as log:
        run = subprocess.run(["harbor", "run", "--config", path, "--yes"],
                             env=env, stdout=log, stderr=subprocess.STDOUT)
    if args.install_only:
        trials = list((output / "trials").glob("*/result.json"))
        failed = len(trials) != len(config["tasks"]) or any(
            json.loads(t.read_text()).get("exception_info") for t in trials
        )
        return run.returncode or int(failed)
    summary = summarize(output / "trials", args.profile, args.model, args.protocol)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"{summary['graded']}/{summary['expected']} graded. See {output}/summary.json")
    return run.returncode or int(bool(summary["incomplete"]))


if __name__ == "__main__":
    raise SystemExit(main())
