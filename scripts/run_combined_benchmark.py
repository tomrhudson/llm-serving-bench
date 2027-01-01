#!/usr/bin/env python3
"""Run the standard new-model benchmarks against an already-live endpoint."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import mkdtemp
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PROFILE = ROOT / "configs" / "tool-eval-standard-v1.json"
RAW_ROOT = ROOT / ".bench-runs"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import run_capability_benchmarks as capabilities
from scripts import tool_evidence
from llm_serving_bench import provenance
from llm_serving_bench.stats import DuplicateBaselineError, validate_comparison_baselines


class CombinedRunError(RuntimeError):
    pass


def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise CombinedRunError(f"cannot read JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise CombinedRunError(f"expected a JSON object in {path}")
    return value


def load_profile(path: Path) -> dict[str, Any]:
    profile = load_json(path)
    required = {
        "protocol_id", "repository", "commit", "smoke_scenarios",
        "standard_scenarios", "scenario_categories", "trials", "seed",
        "temperature", "parallel",
        "max_turns", "timeout_seconds", "system_prompt", "hard_mode",
    }
    missing = required - profile.keys()
    if missing:
        raise CombinedRunError(f"tool-eval profile missing: {sorted(missing)}")
    if not re.fullmatch(r"[0-9a-f]{40}", str(profile["commit"])):
        raise CombinedRunError("tool-eval commit must be a full lowercase SHA")
    if profile["hard_mode"] is not False:
        raise CombinedRunError("the standard profile must not enable Hard Mode")
    if len(profile["scenario_categories"]) != int(profile["standard_scenarios"]):
        raise CombinedRunError("tool-eval category map does not cover the standard suite")
    return profile


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", value.casefold()).strip("-.")
    return (slug or "run")[:80]


def _run_id(label: str) -> str:
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{stamp}-{_slug(label)}"


def validate_baseline(catalog_path: Path, baseline_id: str) -> None:
    catalog = load_json(catalog_path)
    if catalog.get("schema_version") != 6:
        raise CombinedRunError("results/catalog.json must use schema_version 6")
    ids = {item.get("id") for item in catalog.get("baselines", [])}
    if baseline_id not in ids:
        raise CombinedRunError(f"unknown baseline id: {baseline_id}")


def preflight_endpoint(base_url: str, model: str, api_key: str | None) -> dict[str, Any]:
    from llm_serving_bench.client import OpenAIClient

    client = OpenAIClient(base_url, model, api_key, timeout=30)
    payload = client.models()
    served = [item.get("id") for item in payload.get("data", [])]
    if model not in served:
        raise CombinedRunError(
            f"requested model is not present in /v1/models; available model count={len(served)}"
        )
    return next(item for item in payload["data"] if item.get("id") == model)


def serving_command(args: argparse.Namespace, output: Path) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "llm_serving_bench",
        "--base-url",
        args.base_url,
        "--model",
        args.model,
        "--suite",
        str(args.suite),
        "--output",
        str(output),
        "--label",
        args.label,
        "--server-label",
        args.server_label,
        "--timeout",
        str(args.serving_timeout),
    ]
    if args.api_key_env:
        command.extend(["--api-key-env", args.api_key_env])
    for key in ("checkpoint_revision", "runtime_image_digest"):
        if value := getattr(args, key, None):
            command.extend(["--" + key.replace("_", "-"), value])
    for mapping in args.monitor_host:
        command.extend(["--monitor-host", mapping])
    command.extend(["--monitor-interval", str(args.monitor_interval)])
    return command


def tool_eval_command(
    binary: Path,
    profile: dict[str, Any],
    args: argparse.Namespace,
    output_name: str,
    *,
    smoke: bool,
) -> list[str]:
    command = [
        str(binary),
        "run",
        "--base-url",
        args.base_url,
        "--model",
        args.model,
        "--seed",
        str(profile["seed"]),
        "--temperature",
        str(profile["temperature"]),
        "--parallel",
        str(profile["parallel"]),
        "--max-turns",
        str(profile["max_turns"]),
        "--timeout",
        str(profile["timeout_seconds"]),
        "--label",
        args.label,
        "--no-live",
        "--json-file",
        output_name,
    ]
    if smoke:
        command.append("--short")
    else:
        command.extend(["--trials", str(profile["trials"])])
    return command


def _run_logged(
    command: list[str],
    *,
    cwd: Path,
    env: dict[str, str],
    log_path: Path,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    with log_path.open("w", encoding="utf-8") as log:
        completed = subprocess.run(
            command,
            cwd=cwd,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
        )
    if check and completed.returncode != 0:
        raise CombinedRunError(
            f"command failed with exit {completed.returncode}; private log: {log_path}"
        )
    return completed


def _cache_root() -> Path:
    configured = os.environ.get("LLM_SERVING_BENCH_CACHE_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".cache" / "llm-serving-bench"


def ensure_tool_eval(
    profile: dict[str, Any], raw_dir: Path, supplied_binary: Path | None
) -> Path:
    if supplied_binary:
        binary = supplied_binary.expanduser().resolve()
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise CombinedRunError(f"tool-eval binary is not executable: {binary}")
        return binary

    uv = shutil.which("uv")
    git = shutil.which("git")
    if not uv or not git:
        raise CombinedRunError(
            "automatic tool-eval setup requires git and uv; use --tool-eval-bin for an existing install"
        )

    commit = str(profile["commit"])
    checkout = _cache_root() / "tool-eval-bench" / commit
    checkout.parent.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({"GIT_TERMINAL_PROMPT": "0", "UV_NO_PROGRESS": "1"})
    log_path = raw_dir / "tool-eval-install.log"

    if not (checkout / ".git").is_dir():
        if checkout.exists():
            raise CombinedRunError(f"tool-eval cache path is not a git checkout: {checkout}")
        _run_logged(
            [git, "clone", "--filter=blob:none", "--no-checkout", str(profile["repository"]), str(checkout)],
            cwd=checkout.parent,
            env=env,
            log_path=log_path,
        )
    with log_path.open("a", encoding="utf-8") as log:
        for command in (
            [git, "-C", str(checkout), "fetch", "--depth", "1", "origin", commit],
            [git, "-C", str(checkout), "checkout", "--detach", commit],
            [uv, "sync", "--frozen", "--no-dev"],
        ):
            completed = subprocess.run(
                command,
                cwd=checkout,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                check=False,
            )
            if completed.returncode != 0:
                raise CombinedRunError(
                    f"tool-eval setup failed with exit {completed.returncode}; private log: {log_path}"
                )
    binary = checkout / ".venv" / "bin" / "tool-eval-bench"
    if not binary.is_file():
        raise CombinedRunError("tool-eval setup completed without an executable")
    return binary


def _validate_serving_result(path: Path, args: argparse.Namespace) -> None:
    run = load_json(path)
    suite = load_json(args.suite)
    provenance_fields = run.get("provenance", {})
    if provenance_fields and provenance_fields.get("suite_sha256") != capabilities.sha256(args.suite):
        raise CombinedRunError("serving suite changed during measurement")
    for key, value in getattr(args, "observed_pins", {}).items():
        if value and provenance_fields.get(key) != value:
            raise CombinedRunError("serving provenance changed since preflight")
    scenarios = run.get("scenarios")
    if (run.get("model") != args.model or run.get("suite") != suite
            or not isinstance(scenarios, list) or not scenarios
            or len(scenarios) != len(suite.get("scenarios", []))):
        raise CombinedRunError("serving result does not match model or suite")
    for item, config in zip(scenarios, suite["scenarios"]):
        if not isinstance(item, dict) or item.get("config") != config:
            raise CombinedRunError("serving scenario mismatch")
        summary = item.get("summary")
        rows = item.get("requests")
        if (not isinstance(summary, dict) or not isinstance(rows, list) or not rows
                or summary.get("failed_requests") != 0
                or summary.get("requests") != len(rows)
                or summary.get("successful_requests") != len(rows)
                or any(not isinstance(row, dict) or "error" not in row or row["error"] is not None
                       or not isinstance(row.get("request_id"), str) or not row["request_id"]
                       or type(row.get("completion_tokens")) is not int
                       or row["completion_tokens"] <= 0 for row in rows)
                or len({row["request_id"] for row in rows}) != len(rows)):
            raise CombinedRunError("failed requests or incomplete serving evidence")
        duration = float(config.get("duration_seconds", 0))
        if duration > 0:
            if summary.get("wall_seconds", 0) < duration or len(rows) < config.get("concurrency", 1):
                raise CombinedRunError("incomplete serving soak")
        else:
            name = config["name"]
            if config.get("kind") == "canary":
                expected = {f"{name}-{rep}-{index}"
                            for rep in range(config.get("repetitions", 1))
                            for index in range(len(config["cases"]))}
            else:
                expected = {f"{name}-{index}" for index in range(config.get("requests", 1))}
            if {row["request_id"] for row in rows} != expected:
                raise CombinedRunError("incorrect serving request IDs or count")


def _completion_rate(result: dict[str, Any]) -> float:
    total = result.get("total_scenarios", 0)
    scores = result.get("scores") or {}
    rows = scores.get("scenario_results", [])
    if not total or not isinstance(rows, list) or scores.get("excluded_scenarios"):
        return 0.0
    return min(scores.get("completion_rate", 100.0),
               100.0 * sum(map(tool_evidence.graded, rows)) / total)


def _validate_tool_identity(result, profile, model, *, smoke=False):
    try:
        tool_evidence.validate_result(result, profile, model, smoke=smoke)
    except tool_evidence.EvidenceError as exc:
        raise CombinedRunError(str(exc)) from exc


def _standard_completion_rate(result, profile):
    try:
        return tool_evidence.trial_coverage(result, profile)
    except tool_evidence.EvidenceError as exc:
        raise CombinedRunError(str(exc)) from exc


def capability_settings(args: argparse.Namespace) -> dict[str, Any] | None:
    if args.serving_and_tools_only:
        if args.tokenizer or args.context_window or args.ruler_essays or args.disable_capability_thinking:
            raise CombinedRunError("capability options require the full benchmark workflow")
        return None
    if not args.tokenizer or not args.context_window or args.context_window <= 256:
        raise CombinedRunError("the full workflow requires --tokenizer and --context-window above 256")
    for path in (args.tokenizer, args.ruler_essays):
        if path and not path.is_file():
            raise CombinedRunError(f"capability input is missing: {path}")
    return {
        "protocol_id": capabilities.PROTOCOL,
        "sources": {name: commit for name, (_, commit) in capabilities.SOURCES.items()},
        "datasets": {name: digest for name, (_, digest) in capabilities.DATASETS.items()},
        "seed": capabilities.SEED,
        "context_dependencies": list(capabilities.CONTEXT_DEPENDENCIES),
        "context_window": args.context_window,
        "ruler_lengths": [length for length in capabilities.RULER_LENGTHS
                          if length + 128 <= args.context_window],
        "longbench_prompt_cap": min(130816, args.context_window - 256),
        "tokenizer_sha256": capabilities.sha256(args.tokenizer),
        "ruler_essays_sha256": capabilities.sha256(args.ruler_essays) if args.ruler_essays else None,
        "timeout": args.serving_timeout,
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}
        if args.disable_capability_thinking else {},
    }


def checkout_source(name: str, sources: Path, env: dict[str, str], log: Path) -> Path:
    repository, commit = capabilities.SOURCES[name]
    checkout = sources / name
    checkout.mkdir()
    with log.open("w", encoding="utf-8") as output:
        for command in (
            ["git", "init", "--quiet"],
            ["git", "fetch", "--quiet", "--depth", "1", f"https://github.com/{repository}.git", commit],
            ["git", "checkout", "--quiet", "--detach", commit],
        ):
            result = subprocess.run(command, cwd=checkout, env=env, stdout=output,
                                    stderr=subprocess.STDOUT, check=False)
            if result.returncode:
                raise CombinedRunError(f"{name} source setup failed; private log: {log}")
    return checkout


def run_capabilities(
    args: argparse.Namespace,
    raw_dir: Path,
    settings: dict[str, Any],
    api_key: str | None,
) -> tuple[bool, str]:
    from llm_serving_bench.client import OpenAIClient

    work = Path(mkdtemp(prefix="capabilities-", dir=raw_dir))
    adapter = str(ROOT / "scripts" / "run_capability_benchmarks.py")
    sources = work / "sources"
    sources.mkdir()
    shutil.copyfile(args.tokenizer, work / "tokenizer.json")
    if capabilities.sha256(work / "tokenizer.json") != settings["tokenizer_sha256"]:
        raise CombinedRunError("tokenizer changed during the run")
    if args.ruler_essays:
        essays = work / "ruler-essays.json"
        shutil.copyfile(args.ruler_essays, essays)
        if capabilities.sha256(essays) != settings["ruler_essays_sha256"]:
            raise CombinedRunError("RULER essay corpus changed during the run")
        settings = dict(settings, ruler_essays=str(essays))
    capabilities.write_json(work / "settings.json", settings)

    setup_env = dict(
        os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1", UV_NO_PROGRESS="1"
    )
    for name in (args.api_key_env, "OPENAI_API_KEY", "LLM_SERVING_BENCH_ENDPOINT_KEY",
                 "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT"):
        setup_env.pop(name, None)
    client = OpenAIClient(args.base_url, args.model, api_key)
    endpoint_env = dict(setup_env, LLM_SERVING_BENCH_BASE_URL=client.api_url,
                        LLM_SERVING_BENCH_MODEL=args.model)
    context_env = dict(endpoint_env, LLM_SERVING_BENCH_ENDPOINT_KEY=api_key or "")
    tau_env = dict(endpoint_env, OPENAI_API_KEY=api_key or "local-endpoint",
                   PYTHON_DOTENV_DISABLED="1", LITELLM_LOCAL_MODEL_COST_MAP="True")

    results = {}
    context_venv = work / ".context-venv"
    context_python = context_venv / "bin" / "python"
    try:
        _run_logged(
            ["uv", "venv", "--python", "3.12", str(context_venv)],
            cwd=work, env=setup_env, log_path=work / "context-venv.log",
        )
        _run_logged(
            ["uv", "pip", "install", "--python", str(context_python),
             *capabilities.CONTEXT_DEPENDENCIES],
            cwd=work, env=setup_env, log_path=work / "context-install.log",
        )
    except (CombinedRunError, OSError) as exc:
        for stage in ("ruler", "longbench"):
            results[stage] = {"complete": False, "error": type(exc).__name__}

    for name, stage in (("RULER", "ruler"), ("LongBench", "longbench"), ("tau2-bench", "tau2")):
        if stage in results:
            continue
        try:
            if stage != "ruler" or settings["ruler_lengths"]:
                checkout_source(name, sources, setup_env, work / f"{stage}-source.log")
            if stage == "tau2":
                _run_logged(
                    ["uv", "sync", "--locked", "--no-dev", "--python", "3.12"],
                    cwd=sources / name, env=setup_env, log_path=work / "tau2-install.log",
                )
        except (CombinedRunError, OSError) as exc:
            results[stage] = {"complete": False, "error": type(exc).__name__}
            continue

        if stage == "tau2":
            python = sources / name / ".venv" / "bin" / "python"
            stages = [(domain, f"tau2-{domain}", [str(python), adapter], tau_env)
                      for domain in capabilities.TAU_DOMAINS]
        else:
            stages = [(stage, stage, [str(context_python), adapter], context_env)]
        stage_results = {}
        for target, artifact, command, env in stages:
            print(f"RUN {artifact} capability benchmark", flush=True)
            try:
                _run_logged([*command, target, str(work)], cwd=work,
                            env=env, log_path=work / f"{artifact}.log")
                stage_results[target] = load_json(work / f"{artifact}-summary.json")
            except (CombinedRunError, OSError) as exc:
                stage_results[target] = {"complete": False, "error": type(exc).__name__}
        if stage == "tau2":
            results[stage] = {
                "complete": all(row["complete"] for row in stage_results.values()),
                "domains": stage_results,
            }
        else:
            results[stage] = stage_results[stage]

    complete = all(row["complete"] for row in results.values())
    capabilities.write_json(work / "summary.json", {
        "protocol_id": capabilities.PROTOCOL, "complete": complete, **results,
    })
    return complete, work.name


def _validate_resume(
    raw_dir: Path, args: argparse.Namespace, profile: dict[str, Any],
    capability_profile: dict[str, Any] | None,
) -> None:
    try:
        raw_dir.relative_to(RAW_ROOT.resolve())
    except ValueError as exc:
        raise CombinedRunError("--resume-raw-dir must be inside the ignored .bench-runs directory") from exc
    manifest = load_json(raw_dir / "manifest.json")
    expected = {
        "baseline_id": args.baseline_id,
        "model": args.model,
        "label": args.label,
        "server_label": args.server_label,
        "serving_suite": str(args.suite),
        "tool_eval_profile": profile,
        "capability_profile": capability_profile,
    }
    if manifest.get("status") in {"complete", "serving-and-tools-complete"}:
        raise CombinedRunError("resume requires an unfinished run")
    if "serving_identity" in manifest or capability_profile:
        expected["serving_identity"] = _serving_identity(args)
    if any(manifest.get(key) != value for key, value in expected.items()):
        raise CombinedRunError("resume manifest does not match the requested run identity")
    _validate_serving_result(raw_dir / "serving.json", args)
    smoke = load_json(raw_dir / "tool-eval-smoke.json")
    _validate_tool_identity(smoke, profile, args.model, smoke=True)
    if _completion_rate(smoke) != 100:
        raise CombinedRunError("resume requires a fully graded smoke test")


def _serving_identity(args: argparse.Namespace) -> dict[str, str]:
    from llm_serving_bench.client import OpenAIClient

    endpoint = OpenAIClient(args.base_url, args.model).api_url
    pins = {key: value for key, value in getattr(args, "observed_pins", {}).items() if value}
    return {
        **pins,
        "endpoint_sha256": hashlib.sha256(endpoint.encode()).hexdigest(),
        "suite_sha256": capabilities.sha256(args.suite),
    }


def _write_manifest(
    raw_dir: Path, args: argparse.Namespace, profile: dict[str, Any], status: str,
    capability_profile: dict[str, Any] | None, capability_artifacts: str | None = None,
    tool_eval_completion: float | None = None,
) -> None:
    manifest = {
        "schema_version": 1,
        "status": status,
        "baseline_id": args.baseline_id,
        "model": args.model,
        "label": args.label,
        "server_label": args.server_label,
        "serving_suite": str(args.suite),
        "serving_identity": _serving_identity(args),
        "tool_eval_profile": profile,
        "tool_eval_completion": tool_eval_completion,
        "capability_profile": capability_profile,
        "capability_artifacts": capability_artifacts,
    }
    capabilities.write_json(raw_dir / "manifest.json", manifest)


def execute(args: argparse.Namespace) -> Path:
    args.suite = args.suite.resolve()
    args.tool_eval_profile = args.tool_eval_profile.resolve()
    profile = load_profile(args.tool_eval_profile)
    capability_profile = capability_settings(args)
    if capability_profile and (not shutil.which("uv") or not shutil.which("git")):
        raise CombinedRunError("the capability benchmarks require git and uv on PATH")
    validate_baseline(ROOT / "results" / "catalog.json", args.baseline_id)
    if not args.suite.is_file():
        raise CombinedRunError(f"serving suite does not exist: {args.suite}")
    try:
        validate_comparison_baselines(load_json(args.suite)["scenarios"])
    except DuplicateBaselineError as exc:
        raise CombinedRunError(str(exc)) from exc
    api_key = None
    if args.api_key_env:
        api_key = os.environ.get(args.api_key_env)
        if not api_key:
            raise CombinedRunError(f"API-key environment variable is unset: {args.api_key_env}")
    try:
        selected = preflight_endpoint(args.base_url, args.model, api_key)
        args.observed_pins = provenance.model_pins(args, selected)
    except CombinedRunError:
        raise
    except Exception as exc:
        raise CombinedRunError(
            f"endpoint preflight failed ({type(exc).__name__}); benchmark was not started"
        ) from exc

    if args.resume_raw_dir:
        raw_dir = args.resume_raw_dir.resolve()
        _validate_resume(raw_dir, args, profile, capability_profile)
        print(f"RESUME validated serving evidence in {raw_dir}", flush=True)
    else:
        raw_dir = RAW_ROOT / _run_id(args.label)
        raw_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
    _write_manifest(raw_dir, args, profile, "running", capability_profile)
    env = dict(os.environ)

    failure_status = "failed"
    completion = None
    try:
        if not args.resume_raw_dir:
            serving_output = raw_dir / "serving.json"
            print("RUN serving benchmark", flush=True)
            _run_logged(
                serving_command(args, serving_output),
                cwd=ROOT,
                env=env,
                log_path=raw_dir / "serving.log",
            )
            _validate_serving_result(serving_output, args)

        binary = ensure_tool_eval(profile, raw_dir, args.tool_eval_bin)
        tool_env = {
            key: value for key, value in env.items() if not key.startswith("TOOL_EVAL_")
        }
        tool_env["TOOL_EVAL_PROVIDER"] = ""
        tool_env["TOOL_EVAL_API_KEY"] = api_key or ""
        tool_env.pop("PYTHONPATH", None)
        tool_env.pop("PYTHONHOME", None)

        smoke_name = "tool-eval-smoke.json"
        if not args.resume_raw_dir:
            print("RUN tool-eval smoke", flush=True)
            _run_logged(
                tool_eval_command(binary, profile, args, smoke_name, smoke=True),
                cwd=raw_dir,
                env=tool_env,
                log_path=raw_dir / "tool-eval-smoke.log",
            )
        else:
            print("RESUME validating completed tool-eval smoke", flush=True)
        smoke = load_json(raw_dir / smoke_name)
        _validate_tool_identity(smoke, profile, args.model, smoke=True)
        if _completion_rate(smoke) < 100.0:
            failure_status = "tool-eval-unsupported-or-incomplete"
            raise CombinedRunError(
                f"tool-eval smoke completion was {_completion_rate(smoke):.1f}%; "
                "full run was not started"
            )

        print("RUN tool-eval standard x3", flush=True)
        standard_name = "tool-eval-standard.json"
        _run_logged(
            tool_eval_command(binary, profile, args, standard_name, smoke=False),
            cwd=raw_dir,
            env=tool_env,
            log_path=raw_dir / "tool-eval-standard.log",
        )
        standard = load_json(raw_dir / standard_name)
        _validate_tool_identity(standard, profile, args.model)
        completion = _standard_completion_rate(standard, profile)
        if completion < 100.0:
            print(f"INCOMPLETE tool-eval completion={completion:.1f}%", flush=True)
        status = "complete"
        capability_artifacts = None
        if capability_profile:
            failure_status = "capability-failed"
            try:
                complete, capability_artifacts = run_capabilities(args, raw_dir, capability_profile, api_key)
            except OSError as exc:
                raise CombinedRunError(f"capability artifact setup failed ({type(exc).__name__})") from exc
            if not complete:
                status = "capability-incomplete"
                print("INCOMPLETE capability benchmark coverage", flush=True)
        else:
            status = "serving-and-tools-complete"
        if completion < 100.0:
            status = "tool-eval-incomplete"
    except CombinedRunError:
        _write_manifest(
            raw_dir, args, profile, failure_status, capability_profile, tool_eval_completion=completion
        )
        raise
    _write_manifest(raw_dir, args, profile, status, capability_profile, capability_artifacts, completion)
    print(f"RAW_RESULT_DIR {raw_dir}", flush=True)
    return raw_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run serving, tool use, RULER, LongBench v2, and local τ²-Bench."
    )
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--baseline-id", required=True)
    parser.add_argument("--suite", required=True, type=Path)
    parser.add_argument("--label", required=True)
    parser.add_argument("--server-label", default="redacted-direct-endpoint")
    parser.add_argument("--api-key-env")
    parser.add_argument("--monitor-host", action="append", default=[])
    parser.add_argument("--monitor-interval", type=float, default=5.0)
    parser.add_argument("--serving-timeout", type=float, default=900.0)
    parser.add_argument("--tool-eval-profile", type=Path, default=DEFAULT_PROFILE)
    parser.add_argument("--tool-eval-bin", type=Path)
    parser.add_argument("--tokenizer", type=Path, help="Local tokenizer.json for the served checkpoint.")
    parser.add_argument("--context-window", type=int, help="Configured context length of the endpoint.")
    parser.add_argument("--ruler-essays", type=Path, help="Reuse an existing RULER PaulGrahamEssays.json.")
    parser.add_argument("--disable-capability-thinking", action="store_true",
                        help="Send enable_thinking=false to compatible chat templates in capability runs.")
    parser.add_argument("--serving-and-tools-only", action="store_true",
                        help="Run the serving and tool-use workflow without the capability stages.")
    parser.add_argument(
        "--resume-raw-dir",
        type=Path,
        help="Continue a failed private run after revalidating its serving and smoke evidence.",
    )
    provenance.add_arguments(parser)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        execute(args)
    except CombinedRunError as exc:
        print(f"combined benchmark failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
