"""Import only verified aggregate Pi pilot results. No inference or publication."""
from __future__ import annotations

import argparse
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
COMPARISON = "252380cfbd4bae83e00c9ae0f7411b34f1908f804d35cb7089e4f1ef541c3d84"
RUNS = {
    "glm-20270101": ("2027-01-01", "GLM-5.3-Flash"),
    "deepseek-20270102": ("2027-01-02", "DeepSeek-V4.1-Flash-1214"),
    "tencent-20270103": ("2027-01-03", "tencent/Hy4.1-flash"),
}
SUITES = {"ds": "DeepSWE", "tb": "Terminal-Bench 2.1", "auto": "AutomationBench"}
SIZES = {"ds": 10, "tb": 10, "auto": 30}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def collect(root, run):
    """Runs in the guest. Never forward logs, prompts, task names or responses."""
    date, model = RUNS[run]
    lock = json.loads((root / "pilot-v1.lock.json").read_text())
    require(digest(lock) == COMPARISON, "input lock mismatch")
    folder = root / ".bench-runs" / run
    with (folder / "lock").open("rb") as handle:
        fcntl.flock(handle, fcntl.LOCK_SH | fcntl.LOCK_NB)
        manifest = json.loads((folder / "manifest.json").read_text())
        tasks = manifest["tasks"]
        require(digest(tasks) == lock["tasks"], "task identity or order mismatch")
        expected = dict(profile="pilot-v1", pilot_day=date, model=model, comparison_id=COMPARISON,
                        agent_seconds=lock["agent"], grader_seconds=lock["grading"],
                        **{k: lock[k] for k in ("effort", "max_tokens", "pins", "runner")})
        require(all(manifest.get(k) == v for k, v in expected.items()), "unexpected run settings")
        suites = {}
        for suite in SUITES:
            grades = []
            errors = timeouts = 0
            for name in tasks[suite]:
                task = folder / suite / name
                path = task / "grade.json"
                if path.exists():
                    grade = json.loads(path.read_text())
                    require(grade["task"] == name and type(grade["pass"]) is bool, "invalid grade")
                    grades.append(grade["pass"])
                    attempt = grade["attempt"]
                    require(attempt.startswith("attempt-") and Path(attempt).name == attempt,
                            "invalid attempt")
                    timeouts += int((task / attempt / "timeout").is_file())
                elif (task / "error.json").is_file():
                    errors += 1
            suites[suite] = dict(graded=len(grades), passed=sum(grades), errors=errors,
                                 graded_timeouts=timeouts)
        return dict(date=date, model=model, comparison_id=COMPARISON, suites=suites)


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
    return row


def render(rows):
    if not rows:
        return ""
    lines = ["## OpenEvals pilot on two DGX Sparks", "",
             "Pi requested high reasoning effort on the same 50 tasks. Each suite shows passes "
             "over graded tasks. Coverage counts graded tasks out of 50. Errors and missing "
             "grades are excluded. The mean gives each suite equal weight only when all 50 "
             "grades are present. These small samples do not establish a leaderboard rank.", "",
             "| Model | Date | DeepSWE | Terminal-Bench 2.1 | AutomationBench | Coverage | "
             "Errors | Graded timeouts | Mean |", "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for run in sorted(rows, key=lambda k: RUNS[k][0]):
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


def replace(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(content.encode())
    os.chmod(temp.name, path.stat().st_mode & 0o777)
    os.replace(temp.name, path)


def update(run, row, check=False):
    """Keep existing catalog formatting and unrelated, possibly unpublished edits intact."""
    if __package__:
        from . import generate_results_summary as gen
    else:
        import generate_results_summary as gen
    validate(row, run)
    require(any(v["graded"] for v in row["suites"].values()), "no verified grades")
    original = gen.CATALOG.read_text()
    before = gen.SUMMARY.read_text()
    models, baselines = gen._load_catalog()
    data = json.loads(original)
    rows = data["openevals"]
    if run in rows:
        require(rows[run] == row, "existing result differs, review it manually")
    if check:
        require(run in rows and before == gen._summary_markdown(models, baselines, rows),
                "missing result or stale summary")
        return
    require(before == gen._summary_markdown(models, baselines, rows), "unrelated summary changes")
    rows[run] = row
    summary = gen._summary_markdown(models, baselines, rows)
    start = original.index('"openevals": ') + len('"openevals": ')
    _, length = json.JSONDecoder().raw_decode(original[start:])
    block = json.dumps(rows, indent=2, sort_keys=True).replace("\n", "\n  ")
    output = original[:start] + block + original[start + length:]
    require(json.loads(output) == data, "catalog edit mismatch")
    if output == original:
        return
    require(original == gen.CATALOG.read_text() and before == gen.SUMMARY.read_text(),
            "results changed during import")
    replace(gen.CATALOG, output)
    try:
        replace(gen.SUMMARY, summary)
    except Exception:
        replace(gen.CATALOG, original)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=RUNS)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--ssh-config", type=Path, help="Dedicated lima-eval guest config")
    src.add_argument("--root", type=Path, help="Local copy of the isolated run root")
    parser.add_argument("--check", action="store_true", help="Verify the saved result without writing")
    parser.add_argument("--dry-run", action="store_true", help="Validate and display aggregates only")
    args = parser.parse_args()
    if args.ssh_config:
        # Ship this reader via stdin. Do not import code or shell fragments from the guest.
        remote = ["ssh", "-S", "none", "-F", str(args.ssh_config), "-oBatchMode=yes",
                  "-oForwardAgent=no", "lima-eval", "cd run && /usr/bin/python3 -I -B -", args.run]
        result = subprocess.run(remote, input=Path(__file__).read_text(), text=True,
                                check=True, stdout=subprocess.PIPE, timeout=90)
        row = json.loads(result.stdout)
    else:
        row = collect(args.root, args.run)
    validate(row, args.run)
    if not args.dry_run:
        deadline = datetime.fromisoformat(row["date"] + "T22:56:00").replace(tzinfo=ZoneInfo("America/New_York"))
        require(datetime.now(deadline.tzinfo) >= deadline, "pilot window still open")
        update(args.run, row, args.check)
    print(render({args.run: row}))


if __name__ == "__main__":
    if __file__ == "<stdin>":
        print(json.dumps(collect(Path.cwd(), sys.argv[1])))
    else:
        main()
