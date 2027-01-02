"""Local Pi baseline. Use only in a dedicated disposable Linux VM."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
import fcntl
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import signal
import socketserver
import subprocess as sp
import sys
import tempfile
import threading
import time
import tomllib
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.parse import urlsplit
import uuid

PINS = dict(openevals="f7e4192b11cfd0c80c84a15644e75444cad32f91",
            deep_swe="6d6f134460c137e24c6bb7e1e69954116ea9dbb3",
            terminal="7131e4375048a0e408a8fb404b5f499d726b695b",
            automation="6d210543b7a046f0f451c828cd2dadef774276eb",
            subset="16f725b25a1b", pi="1.10.0")
DOMAINS = "finance hr marketing operations sales support".split()
# Reviewed for offline CPU execution with the standard pytest verifier.
TERMINAL = """regex-log cancel-async-tasks log-summary-date-ranges regex-chess
fix-git db-wal-recovery sqlite-db-truncate chess-best-move circuit-fibsqrt
cobol-modernization constraints-scheduling query-optimize write-compressor
llm-inference-batching-scheduler gcode-to-text schemelike-metacircular-eval
large-scale-text-editing sparql-university nginx-request-logging
polyglot-c-py polyglot-rust-c prove-plus-comm overfull-hbox
sqlite-with-gcov winning-avg-corewars raman-fitting rstan-to-pystan""".split()
EXTRAS = """adaptive-rejection-sampler bn-fit-modify distribution-search
financial-document-processor multi-source-data-merger path-tracing path-tracing-reverse
portfolio-optimization modernize-scientific-stack sanitize-git-repo""".split()
TERMINAL += EXTRAS
DENOMINATORS = {"ds": 113, "tb": 88, "auto": 300}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def plan(root):
    source = root / "upstream/harbor_hf/benchmarks"
    deep = sorted(n for f in (source / "subsets").glob("deep-swe-*.txt")
                  for n in f.read_text().splitlines() if n)
    if len(set(deep)) != 113 or len(deep) != 113 or set(deep) != {
            f.parent.name for f in (root / "ds/tasks").glob("*/task.toml")}:
        raise ValueError("DeepSWE task list mismatch")
    if len(set(TERMINAL)) != len(TERMINAL) or not set(TERMINAL) <= set((source / "tb21_scored_tasks.txt").read_text().splitlines()):
        raise ValueError("Terminal-Bench task list mismatch")
    sample = json.loads((root / "subset.json").read_text())
    if digest(sample)[:12] != PINS["subset"]:
        raise ValueError("AutomationBench sample mismatch")
    return {"ds": deep, "tb": TERMINAL,
            "auto": [sample[d][i] for i in range(50) for d in DOMAINS]}


PILOT_FILE = Path(__file__).with_name("openevals-pilot-v1.json")
PILOT_DIGEST = "c882f05c107a8d8b2b8c1479374442b06b45ad886908483296845a8fc281306a"
# Seconds per trial. Separate queues run concurrently.
PILOT_AGENT = {"ds": 45 * 60, "tb": 25 * 60, "auto": 27 * 60}
PILOT_GRADER = {"ds": 12 * 60, "tb": 5 * 60, "auto": 60}


def pilot_tasks(available, path=PILOT_FILE):
    tasks = json.loads(path.read_text())
    if digest(tasks) != PILOT_DIGEST:
        raise ValueError("Pilot identity or order changed")
    for suite, count in (("ds", 10), ("tb", 10), ("auto", 30)):
        names = tasks[suite]
        if len(names) != count or len(set(names)) != count or not set(names) <= set(available[suite]):
            raise ValueError(f"Invalid {suite} pilot selection")
    return tasks


class PilotWindow:
    def __init__(self, day):
        tz = ZoneInfo("America/New_York")
        midnight = datetime.combine(date.fromisoformat(day), datetime.min.time(), tzinfo=tz)
        self.start = midnight.replace(hour=7)
        self.last_call = midnight.replace(hour=22, minute=30)
        self.end = midnight.replace(hour=22, minute=55)

    def permits(self, now=None):
        return self.start <= (now or datetime.now(timezone.utc)) < self.last_call

    def arm(self):
        if not self.permits():
            raise RuntimeError("Outside the pilot window")
        # Independent of the VM timer. SIGALRM terminates the runner and both relays.
        signal.setitimer(signal.ITIMER_REAL, self.end.timestamp() - time.time())


def pilot_inputs(root, tasks):
    """Lock the guest's exact task data and cached image IDs across model runs."""
    images = {}
    hashes = {}
    for suite in ("ds", "tb"):
        for name in tasks[suite]:
            task = root / suite / "tasks" / name
            image = tomllib.loads((task / "task.toml").read_text())["environment"]["docker_image"]
            images[image] = docker("image", "inspect", image, "--format", "{{.Id}}")
            for f in [task / "task.toml", task / "instruction.md", *sorted((task / "tests").rglob("*"))]:
                if f.is_file() and "__pycache__" not in f.parts:
                    hashes[str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
    for f in [root / "auto/automationbench/domains" / d / "tasks.py" for d in DOMAINS] + [
            root / "upstream/evals/api/ab_pi.py", root / "upstream/evals/api/ab_pi_tools.ts",
            root / "upstream/harbor_hf/pi_config.py", root / "auto/uv.lock",
            root / "runtimes/pi/package-lock.json"]:
        hashes[str(f.relative_to(root))] = hashlib.sha256(f.read_bytes()).hexdigest()
    return dict(tasks=digest(tasks), agent=PILOT_AGENT, grading=PILOT_GRADER,
                runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                images=images, data=digest(hashes), pins=PINS, effort="high", max_tokens=32768)


def lock_inputs(path, inputs, freeze):
    if freeze:
        with path.open("x") as out:
            json.dump(inputs, out, indent=2)
    if json.loads(path.read_text()) != inputs:
        raise ValueError("Pilot inputs changed. Restore the frozen inputs before comparing models.")


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(path)


def summary(folder, tasks):
    out = {}
    for suite, names in tasks.items():
        completed = []
        errors = []
        for name in names:
            result = folder / suite / name / "grade.json"
            if result.exists():
                row = json.loads(result.read_text())
                if row["task"] != name or type(row["pass"]) is not bool:
                    raise ValueError("Invalid grade")
                completed.append(row["pass"])
            elif (result.parent / "error.json").exists():
                errors.append(name)
        out[suite] = dict(upstream=DENOMINATORS[suite], planned=len(names),
                          graded=len(completed), passed=sum(completed), infrastructure_errors=errors,
                          local_pass_pct=round(100 * sum(completed) / len(names), 2)
                          if completed and len(completed) == len(names) else None)
    return out


def auto_grade(data, name, model):
    meta = data["meta"]
    if meta["model"] != model or meta["harness"] != "pi" or meta["reasoning_effort"] != "high":
        raise ValueError("Unexpected AutomationBench configuration")
    row, = data["tasks"]
    if (row["name"] != name or row.get("errors") or not row["steps"]
            or not row["assertions_total"] or not 0 <= row["score"] <= 1
            or row["passed"] is not (row["score"] == 1)):
        raise ValueError("Unverified AutomationBench result")
    return row["passed"]


def time_guard(value):
    start = datetime.fromisoformat(value)
    return start.tzinfo is not None and datetime.now(timezone.utc) >= start


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class Endpoint:
    """One fixed backend, without proxy credentials, redirects, or provider fallback."""
    def __init__(self, base, model, window=None):
        self.window = window
        self.images = {}
        self.labels = []
        u = urlsplit(base)
        if (u.scheme not in ("http", "https") or u.path != "/v1" or not u.hostname
                or u.username is not None or u.query or u.fragment
                or not re.fullmatch(r"[\w./-]+", model)):
            raise ValueError("Expected a credential-free /v1 endpoint and model ID")
        self.base, self.model = base, model
        self.client = build_opener(ProxyHandler({}), NoRedirect())
        self.failed = threading.Event()

    def check(self):
        with self.client.open(self.base + "/models", timeout=10) as response:
            if [m["id"] for m in json.load(response)["data"]] != [self.model]:
                self.failed.set()
                raise RuntimeError("Model changed, stopping")

    def available(self):
        return not self.failed.is_set() and (self.window is None or self.window.permits())

    def request(self, body):
        if not self.available() or body.get("model") != self.model:
            raise ValueError("Wrong model")
        self.check()
        body["reasoning_effort"] = "high"
        body["chat_template_kwargs"] = {"enable_thinking": True}
        body["max_tokens"] = 32768
        body.pop("max_completion_tokens", None)
        req = Request(self.base + "/chat/completions", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
        if not self.available():
            raise RuntimeError("Inference window closed")
        return self.client.open(req, timeout=1800)


class Relay(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        if self.path != "/v1/chat/completions" or not 0 < length <= 16_777_216:
            self.send_error(400)
            return
        try:
            with self.server.backend.request(json.loads(self.rfile.read(length))) as reply:
                self.server.calls += 1
                self.send_response(200)
                self.send_header("Content-Type", reply.headers["Content-Type"])
                self.end_headers()
                while not self.server.finished.is_set() and (block := reply.read1(32768)):
                    self.wfile.write(block)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as exc:
            self.server.error = type(exc).__name__
            self.send_error(502)


class LocalSocketServer(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True


@contextmanager
def relay(endpoint, path=None):
    if path:
        server = LocalSocketServer(str(path), Relay)
        path.chmod(0o666)  # inside a private 0700 temp directory, mounted in this task only
    else:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Relay)
    server.finished = threading.Event()
    server.backend, server.calls, server.error = endpoint, 0, None
    with server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server
        finally:
            server.finished.set()
            server.shutdown()
        if server.error or not server.calls:
            raise RuntimeError("No verified inference: " + str(server.error))


def automation(root, name, work, endpoint):
    tools = root / "runtimes"
    env = dict(PATH=f"{tools}/arm64/bin:/usr/bin:/bin", HOME=str(work),
               HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1", OPENAI_API_KEY="local",
               PI_BIN=str(tools / "pi/node_modules/.bin/pi"), PI_MAX_TOKENS="32768",
               PI_OFFLINE="1", PI_TELEMETRY="0")
    export = work / "automation.json"
    limit = 11500
    if endpoint.window:
        env["AB_PI_TASK_TIMEOUT"] = str(PILOT_AGENT["auto"])
        limit = PILOT_AGENT["auto"] + PILOT_GRADER["auto"]
    with relay(endpoint) as server, (work / "run.log").open("w") as log:
        process = sp.Popen([root / "auto/.venv/bin/python", root / "upstream/evals/api/ab_pi.py",
                "--model", endpoint.model, "--base-url", f"http://127.0.0.1:{server.server_port}/v1",
                "--reasoning-effort", "high", "--domains", name.split(".")[0],
                "--tasks", name, "--export-json", export, "--max-steps", "50"],
               cwd=root / "auto", env=env, stdout=log, stderr=sp.STDOUT, start_new_session=True)
        try:
            if process.wait(timeout=limit):
                raise RuntimeError("AutomationBench adapter failed")
        except sp.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
    return auto_grade(json.loads(export.read_text()), name, endpoint.model)


# The sandbox has loopback only. The socket bridges exactly one local model route.
BRIDGE = """
const net = require('net');
net.createServer(client => {
  const target = net.connect('/channel/model.sock');
  client.on('error', () => target.destroy());
  target.on('error', () => client.destroy());
  client.pipe(target).pipe(client);
}).listen(18181,'127.0.0.1');
"""
LIMITS = ["--platform", "linux/amd64", "--network", "none", "--cpus", "2", "--memory", "8g",
          "--pids-limit", "768", "--security-opt", "no-new-privileges", "--cap-drop", "NET_RAW"]


def docker(*args, seconds=600, check=True):
    result = sp.run(["docker", *args], check=check, timeout=seconds, stdout=sp.PIPE,
                    stderr=sp.STDOUT, text=True, errors="replace")
    return result.stdout.strip()


def score_test(suite, code, output):
    if suite == "tb":
        if code not in (0, 1) or not re.search(r"\d+ (passed|failed)", output):
            raise ValueError("Pytest did not complete")
        if re.search(r"\d+ errors?\b", output):
            raise ValueError("Pytest setup error")
        return code == 0
    if code or not re.search(r"Baseline exit code: \d+", output) or not re.search(
            r"New tests exit code: \d+", output):
        raise ValueError("Incomplete DeepSWE verifier")
    if not output.rstrip().endswith(("reward=0", "reward=1")):
        raise ValueError("Missing binary reward")
    return output.rstrip().endswith("reward=1")


def grade(root, suite, task, image, work, timeout, labels=()):
    tests = task / "tests"
    mounts = []
    setup = "set -e\nmkdir -p /logs/verifier /logs/artifacts\n"
    if suite == "ds":
        if task.name in {"langchain-request-coalescing", "narwhals-rolling-window-suite",
                          "skrub-duration-encoding"}:
            from harbor_hf.benchmarks.deep_swe import prepare
            tests = work / task.name / "tests"
            shutil.copytree(task / "tests", tests)
            prepare(work, [task.name], {})
            mounts = ["-v", f"{root}/wheels:/wheels:ro", "-e", "PIP_NO_INDEX=1",
                      "-e", "PIP_FIND_LINKS=/wheels"]
        script = setup + 'bash /tests/test.sh\necho "reward=$(cat /logs/verifier/reward.txt)"'
    else:
        mounts = ["-v", f"{root}/grader:/grade:ro"]
        if task.name == "cancel-async-tasks":
            setup += "cp /tests/test.py /app/test.py\n"
        if task.name == "large-scale-text-editing":
            setup += "rm -f -- *.csv\npython3 /tests/gen_large_csv.py input\ncd /app\n"
        if task.name == "rstan-to-pystan":
            setup += "cd /tests\n"
        script = setup + (f"PYTHONPATH=/grade/{task.name}:/grade/lib /grade/python313/bin/python3 -m pytest "
                          "--ctrf /logs/verifier/ctrf.json /tests/test_outputs.py -rA")
    ident = "grader-" + uuid.uuid4().hex
    log = work / "grader.log"
    try:
        with log.open("w") as stream:
            run = sp.run(["docker", "run", *LIMITS, *labels, "--name", ident, *mounts,
                          "-v", f"{tests}:/tests:ro", "--entrypoint", "/bin/bash", image,
                          "-c", script], timeout=timeout, stdout=stream, stderr=sp.STDOUT)
        return score_test(suite, run.returncode, log.read_text(errors="replace"))
    finally:
        docker("rm", "-f", ident, check=False)


def coding(root, suite, name, work, endpoint):
    if str(root / "upstream") not in sys.path:
        sys.path.insert(0, str(root / "upstream"))
    from harbor_hf.pi_config import config
    task = root / suite / "tasks" / name
    meta = tomllib.loads((task / "task.toml").read_text())
    image = meta["environment"]["docker_image"]
    if not re.fullmatch(r"[a-zA-Z0-9./_-]+:[\w.-]+", image):
        raise ValueError("Unexpected image")
    if shutil.disk_usage(root).free < 16 * 1024**3:
        raise OSError("Low VM disk space")
    existing = sp.run(["docker", "image", "inspect", image], capture_output=True).returncode == 0
    if endpoint.window and not existing:
        raise RuntimeError("Pinned task image missing")
    ident = "task-" + uuid.uuid4().hex
    snapshot = None
    try:
        if not existing:
            docker("pull", "--platform", "linux/amd64", image, seconds=1800)
        ref = docker("image", "inspect", image, "--format", "{{.Id}}")
        if endpoint.window and endpoint.images.get(image) != ref:
            raise ValueError("Task image changed")
        (work / "image.txt").write_text(image + " " + ref + "\n")
        with tempfile.TemporaryDirectory() as temp:
            channel = Path(temp)
            models, settings, _ = config(endpoint.model, "http://127.0.0.1:18181/v1", "high")
            save(channel / "models.json", models)
            save(channel / "settings.json", settings)
            with relay(endpoint, channel / "model.sock"):
                docker("run", "-d", *LIMITS, *endpoint.labels, "--name", ident,
                       "-v", f"{root}/runtimes/x64:/node:ro",
                       "-v", f"{root}/runtimes/pi:/pi:ro",
                       "-v", f"{channel}:/channel:ro",
                       "--entrypoint", "/node/bin/node", ref, "-e", BRIDGE)
                instruction = (task / "instruction.md").read_text()
                command = ["docker", "exec", ident, "/bin/bash", "-ec",
                           'export PI_OFFLINE=1 PI_TELEMETRY=0 PI_SKIP_VERSION_CHECK=1 '
                           'PI_CODING_AGENT_DIR=/tmp/agent OPENAI_API_KEY=local; '
                           'mkdir -p /tmp/agent; cp /channel/*.json /tmp/agent/; '
                           'exec /node/bin/node /pi/node_modules/.bin/pi --print --mode json '
                           '--no-extensions --no-mcp --no-skills --no-context-files '
                           '--provider hfrelay --model "$1" --thinking high -- "$2"',
                           "pi", endpoint.model, instruction]
                timeout = (PILOT_AGENT[suite] if endpoint.window else int(meta["agent"]["timeout_sec"] * 2.5))
                with (work / "agent.log").open("w") as stream:
                    try:
                        sp.run(command, stdout=stream, stderr=sp.STDOUT, timeout=timeout, check=True)
                    except sp.TimeoutExpired:
                        (work / "timeout").touch()
                docker("kill", ident)
                if not (work / "timeout").exists():
                    with (work / "agent.log").open(errors="replace") as log:
                        messages = [json.loads(line) for line in log if line.startswith('{"type":"message_end"')]
                    replies = [event["message"] for event in messages
                               if event["message"].get("role") == "assistant"]
                    if not replies or replies[-1].get("stopReason") in ("aborted", "error"):
                        raise RuntimeError("Pi did not finish a verified assistant turn")
        snapshot = docker("commit", ident, seconds=600)
        timeout = PILOT_GRADER[suite] if endpoint.window else int(meta["verifier"]["timeout_sec"])
        return grade(root, suite, task, snapshot, work, timeout, endpoint.labels)
    finally:
        docker("rm", "-f", ident, check=False)
        if snapshot:
            docker("image", "rm", snapshot, check=False)
        if not existing:
            docker("image", "rm", image, check=False)


def run(root, folder, tasks, endpoint):
    lock = threading.Lock()

    def worker(queue):
        failures = 0
        for suite, name in queue:
            if not endpoint.available() or (folder / "STOP").exists():
                return
            dest = folder / suite / name
            if (dest / "grade.json").exists():
                continue
            dest.mkdir(parents=True, exist_ok=True)
            attempt = Path(tempfile.mkdtemp(dir=dest, prefix="attempt-"))
            start = time.monotonic()
            print("Starting", suite, name, flush=True)
            try:
                endpoint.check()
                passed = (automation(root, name, attempt, endpoint) if suite == "auto"
                          else coding(root, suite, name, attempt, endpoint))
                save(dest / "grade.json", {"task": name, "pass": passed, "attempt": attempt.name,
                                          "seconds": round(time.monotonic() - start, 2)})
                failures = 0
            except Exception as exc:
                failures += 1
                save(dest / "error.json", {"type": type(exc).__name__, "attempt": attempt.name})
                (attempt / "failure.txt").write_text(str(exc)[:2000])
                print("Incomplete", suite, name, type(exc).__name__, flush=True)
            with lock:
                save(folder / "summary.json", summary(folder, tasks))
            if failures >= 3:
                print("Pausing worker after three infrastructure errors", flush=True)
                return

    coding_queue = [(s, tasks[s][i]) for i in range(max(len(tasks["ds"]), len(tasks["tb"])))
                    for s in ("tb", "ds") if i < len(tasks[s])]
    with ThreadPoolExecutor(2) as pool:
        jobs = [pool.submit(worker, coding_queue),
                pool.submit(worker, [("auto", name) for name in tasks["auto"]])]
        for job in jobs:
            job.result()
    report = summary(folder, tasks)
    save(folder / "summary.json", report)
    return int(any(v["graded"] != v["planned"] for v in report.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--pilot-day", help="Fixed 50-task pilot on YYYY-MM-DD, Eastern time")
    parser.add_argument("--freeze-pilot", action="store_true", help="Create the shared input lock in check mode")
    parser.add_argument("--not-before", help="ISO 8601 with offset, enforced before inference")
    parser.add_argument("--check", action="store_true", help="Inspect inputs and model ID only")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][\w-]+", args.run_id):
        parser.error("Expected a run slug")
    os.umask(0o077)
    root = args.root.resolve()
    if args.freeze_pilot and not (args.check and args.pilot_day):
        parser.error("Use --freeze-pilot with --pilot-day and --check only")
    window = PilotWindow(args.pilot_day) if args.pilot_day else None
    endpoint = Endpoint(args.base_url.rstrip("/"), args.model, window)
    tasks = plan(root)
    if window:
        tasks = pilot_tasks(tasks)
        if not args.check:
            window.arm()
        inputs = pilot_inputs(root, tasks)
        lock_path = root / "pilot-v1.lock.json"
        lock_inputs(lock_path, inputs, args.freeze_pilot)
        endpoint.images = inputs["images"]
        endpoint.labels = ["--label", f"sparkbench.pilot={args.run_id}"]
        print("Pilot v1", digest(inputs), flush=True)
    for suite in ("ds", "tb"):
        for name in tasks[suite]:
            task = root / suite / "tasks" / name
            for file in ("instruction.md", "task.toml", "tests/test.sh",
                         "tests/test.patch" if suite == "ds" else "tests/test_outputs.py"):
                if not (task / file).is_file():
                    parser.error(f"Missing {suite}/{name}/{file}")
    for item in ("runtimes/x64/bin/node", "runtimes/pi/node_modules/.bin/pi",
                 "auto/.venv/bin/python", "grader/python313/bin/python3",
                 "upstream/evals/api/ab_pi.py"):
        if not (root / item).is_file():
            parser.error(f"Missing {item}")
    if any(not (root / "grader" / name).is_dir() for name in EXTRAS):
        parser.error("Missing task-specific verifier packages")
    if len(list((root / "wheels").glob("polars*.whl"))) < 2:
        parser.error("Missing offline Polars wheels")
    docker("info", "--format", "{{.ServerVersion}}")
    endpoint.check()
    print(args.model, {s: len(v) for s, v in tasks.items()}, flush=True)
    if args.check:
        return 0
    if args.not_before and not time_guard(args.not_before):
        parser.error("Outside the authorized start window")
    folder = root / ".bench-runs" / args.run_id
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        spec = dict(model=args.model, base=endpoint.base, tasks=tasks, pins=PINS,
                    effort="high", max_tokens=32768, multiplier=2.5,
                    runner=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
        if window:
            spec.pop("multiplier")
            spec.update(profile="pilot-v1", comparison_id=digest(inputs),
                        agent_seconds=PILOT_AGENT, grader_seconds=PILOT_GRADER,
                        pilot_day=args.pilot_day)
        path = folder / "manifest.json"
        if path.exists() and json.loads(path.read_text()) != spec:
            parser.error("Cannot mix different configurations in one run")
        save(path, spec)
        save(folder / "summary.json", summary(folder, tasks))
        return run(root, folder, tasks, endpoint)


if __name__ == "__main__":
    raise SystemExit(main())
