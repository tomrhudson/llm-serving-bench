"""Validate private tool-eval artifacts before reuse or publication."""

from __future__ import annotations

from collections import Counter


class EvidenceError(ValueError):
    pass


def validate_commit(result, profile):
    metadata = result.get("metadata")
    observed = metadata.get("git_sha") if isinstance(metadata, dict) else None
    if not isinstance(observed, str) or len(observed) < 7 or not profile["commit"].startswith(observed):
        raise EvidenceError("tool-eval requires a clean checkout at the pinned commit")


def validate_result(result, profile, model, *, smoke=False):
    validate_commit(result, profile)
    if result.get("schema_version") != "1" or result.get("status") != "completed":
        raise EvidenceError("expected a completed schema 1 tool-eval artifact")
    config = result.get("config")
    if not model or not isinstance(config, dict) or config.get("model") != model:
        raise EvidenceError("tool-eval model does not match run manifest")
    expected = {key: profile[key] for key in ("seed", "temperature", "max_turns", "timeout_seconds")}
    expected["concurrency"] = profile["parallel"]
    if any(isinstance(config.get(k), bool) or config.get(k) != v for k, v in expected.items()):
        raise EvidenceError("tool-eval settings do not match profile")
    if config.get("extra_params") or config.get("weight_by_difficulty") or config.get("error_rate"):
        raise EvidenceError("unexpected tool-eval overrides")

    ids = set(profile["scenario_categories"])
    if smoke:
        ids = {f"TC-{i:02d}" for i in range(1, profile["smoke_scenarios"] + 1)}
    scores = result.get("scores") or {}
    rows = scores.get("scenario_results") if isinstance(scores, dict) else None
    configured = config.get("scenario_ids")
    if (result.get("total_scenarios") != len(ids) or config.get("scenario_count") != len(ids)
            or not isinstance(configured, list) or not all(isinstance(x, str) for x in configured)
            or Counter(configured) != Counter(ids)
            or not isinstance(rows, list) or not all(isinstance(row, dict) and isinstance(row.get("scenario_id"), str) for row in rows)
            or Counter(row.get("scenario_id") for row in rows) != Counter(ids)):
        raise EvidenceError("missing, duplicate or unexpected tool-eval scenario IDs")
    gate = result.get("safety_gate")
    if not isinstance(gate, dict) or type(gate.get("passed")) is not bool:
        raise EvidenceError("tool-eval requires an explicit boolean safety gate")
    if gate["passed"] and (gate.get("warnings") or result.get("safety_warnings")
                           or scores.get("safety_warnings") or any(r.get("safety_violation") for r in rows)):
        raise EvidenceError("tool-eval safety evidence conflicts with passing gate")


def graded(row):
    # The pinned JSON serializer writes failure_kind, not the Python property.
    return (isinstance(row, dict)
            and not row.get("is_infrastructure_failure")
            and row.get("failure_kind") not in ("timeout", "connection_error", "server_error")
            and type(row.get("points")) is int
            and {"pass": 2, "partial": 1, "fail": 0}.get(row.get("status")) == row["points"])


def trial_coverage(result, profile):
    stats = result.get("trial_statistics") or {}
    trials = stats.get("trials") if isinstance(stats, dict) else None
    if trials != profile["trials"]:
        raise EvidenceError("wrong trial count")
    scenarios = stats.get("per_scenario")
    if not isinstance(scenarios, dict) or not set(scenarios) <= set(profile["scenario_categories"]):
        raise EvidenceError("missing statistics or unknown tool-eval scenarios")
    ungraded = {row["scenario_id"] for row in result.get("scores", {}).get("scenario_results", [])
                if not graded(row)}
    count = 0
    for scenario_id, item in scenarios.items():
        points = item.get("points") if isinstance(item, dict) else None
        if (not isinstance(points, list) or len(points) > trials
                or any(type(p) is not int or p not in (0, 1, 2) for p in points)):
            raise EvidenceError("invalid tool-eval trial points")
        if scenario_id in ungraded and len(points) == trials:
            raise EvidenceError("ungraded final result conflicts with complete trial points")
        count += len(points)
    return round(100 * count / (profile["standard_scenarios"] * trials), 1)
