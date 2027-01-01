from __future__ import annotations

import math
import re


SELECTED = {
    "sglang:max_total_num_tokens", "sglang:kv_cache_memory_usage_gb",
    "sglang:num_running_reqs", "sglang:num_queue_reqs", "sglang:token_usage",
    "sglang:full_token_usage", "sglang:mamba_usage",
    "sglang:kv_available_tokens", "sglang:kv_evictable_tokens",
    "sglang:kv_used_tokens", "sglang:mamba_available_tokens",
    "sglang:mamba_evictable_tokens", "sglang:mamba_used_tokens",
    "sglang:spec_accept_length", "sglang:spec_accept_rate",
    "sglang:gen_throughput", "sglang:cache_hit_rate",
    "sglang:prompt_tokens_total", "sglang:generation_tokens_total",
    "sglang:num_requests_total", "sglang:num_retracted_reqs",
}

SAMPLE = re.compile(
    r"^(?P<name>[^\s{]+)(?:\{(?P<labels>[^}]*)\})?\s+(?P<value>\S+)$"
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?")


def parse_selected_metrics(text: str | None) -> dict[str, float]:
    if not text:
        return {}
    totals: dict[str, float] = {}
    incomplete: set[str] = set()
    for line in text.splitlines():
        match = SAMPLE.match(line)
        if not match or match.group("name") not in SELECTED:
            continue
        name = match.group("name")
        raw = match.group("value")
        value = float(raw) if NUMBER.fullmatch(raw) else math.nan
        if name.endswith("_total"):
            # A partial sum across labels could manufacture a delta or a reset.
            if name in incomplete:
                continue
            total = totals.get(name, 0.0) + value
            if value < 0 or not math.isfinite(total):
                incomplete.add(name)
                totals.pop(name, None)
            else:
                totals[name] = total
        elif math.isfinite(value):
            totals[name] = value
    return totals


def metric_delta(
    before: dict[str, float], after: dict[str, float], *, resets: list[str] | None = None,
) -> dict[str, float]:
    """Omit decreases and optionally collect the names of counters that may have reset."""
    deltas = {}
    for key in sorted(before.keys() & after.keys()):
        if not key.endswith("_total"):
            continue
        start, end = before[key], after[key]
        if not (0 <= start < math.inf and 0 <= end < math.inf):
            continue
        if end < start:
            if resets is not None:
                resets.append(key)
            continue
        deltas[key] = round(end - start, 6)
    return deltas
