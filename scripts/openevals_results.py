"""Validate and present aggregate counts for the fixed OpenEvals pilot."""

COMPARISON = "252380cfbd4bae83e00c9ae0f7411b34f1908f804d35cb7089e4f1ef541c3d84"
RUNS = {
    "glm-20270101": ("2027-01-01", "GLM-5.3-Flash"),
    "deepseek-20270102": ("2027-01-02", "DeepSeek-V4.1-Flash-1214"),
    "tencent-20270103": ("2027-01-03", "tencent/Hy4.1-flash"),
}
SUITES = {"ds": "DeepSWE", "tb": "Terminal-Bench 2.1", "auto": "AutomationBench"}
SIZES = {"ds": 10, "tb": 10, "auto": 30}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def validate(row, run):
    date, model = RUNS[run]
    require(set(row) == {"model", "date", "comparison_id", "suites"}
            and (row["date"], row["model"], row["comparison_id"]) == (date, model, COMPARISON)
            and set(row["suites"]) == set(SUITES), "unexpected pilot metadata")
    for key, values in row["suites"].items():
        require(set(values) == {"graded", "passed", "errors", "graded_timeouts"}
                and all(type(n) is int and n >= 0 for n in values.values())
                and max(values["passed"], values["graded_timeouts"]) <= values["graded"]
                and values["graded"] + values["errors"] <= SIZES[key], "invalid pilot totals")
    require(any(v["graded"] for v in row["suites"].values()), "no verified grades")
    return row


def render(rows):
    require(isinstance(rows, dict) and set(rows) <= set(RUNS), "unexpected pilot")
    lines = ["## OpenEvals pilot on two DGX Sparks", "",
             "Each model uses Pi with high reasoning requested on the same 50 tasks. Each suite shows passes "
             "over graded tasks. Coverage counts graded tasks out of 50. Errors and missing "
             "grades are excluded. The mean gives each suite equal weight only when all 50 "
             "grades are present. These small samples do not establish a leaderboard rank.", "",
             "| Model | Date | DeepSWE | Terminal-Bench 2.1 | AutomationBench | Coverage | "
             "Errors | Graded timeouts | Mean |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for run, (_, model) in RUNS.items():
        if run not in rows:
            lines.append(f"| {model} | Awaiting verified results | — | — | — | — | — | — | — |")
            continue
        row = validate(rows[run], run)
        cells = [row["model"], row["date"]]
        sums = [row["suites"][k] for k in SUITES]
        graded = sum(v["graded"] for v in sums)
        cells.extend(f"{v['passed']}/{v['graded']}" if v["graded"] else "—" for v in sums)
        cells += [f"{graded}/50", str(sum(v["errors"] for v in sums)),
                  str(sum(v["graded_timeouts"] for v in sums))]
        mean = sum(round(100 * v["passed"] / v["graded"], 1) for v in sums) / 3 if graded == 50 else None
        cells.append(f"{mean:.2f}%" if mean is not None else "—")
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n\n"
