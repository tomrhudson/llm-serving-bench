import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
from urllib.request import Request, urlopen

from scripts import run_openevals as bench


class OpenEvalsTests(unittest.TestCase):
    def test_early_start_and_naive_time(self):
        self.assertFalse(bench.time_guard("2099-01-01T07:00:00-05:00"))
        self.assertFalse(bench.time_guard("2000-01-01T07:00:00"))
        self.assertTrue(bench.time_guard("2000-01-01T07:00:00-05:00"))

    def test_plan(self):
        self.assertEqual(len(set(bench.TERMINAL)), 37)
        self.assertEqual(sum(bench.DENOMINATORS.values()), 501)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            upstream = root / "upstream/harbor_hf/benchmarks"
            (upstream / "subsets").mkdir(parents=True)
            (upstream / "tb21_scored_tasks.txt").write_text("\n".join(bench.TERMINAL))
            (upstream / "subsets/deep-swe-test.txt").write_text("\n".join(map(str, range(113))))
            with self.assertRaisesRegex(ValueError, "DeepSWE"):
                bench.plan(root)
            for i in range(113):
                folder = root / "ds/tasks" / str(i)
                folder.mkdir(parents=True)
                (folder / "task.toml").touch()
            (root / "subset.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "sample"):
                bench.plan(root)

    def test_endpoint(self):
        for url in ("http://user@example.org/v1", "https://example.org/v1?key=value", "file:///v1"):
            with self.assertRaises(ValueError):
                bench.Endpoint(url, "example")
        ep = bench.Endpoint("http://localhost/v1", "example")
        ep.client = Mock()
        ep.client.open.return_value = io.BytesIO(b'{"data":[{"id":"changed"}]}')
        with self.assertRaises(RuntimeError):
            ep.request({"model": "example"})
        self.assertTrue(ep.failed.is_set())
        self.assertEqual(ep.client.open.call_count, 1)

    def test_relay(self):
        ep = bench.Endpoint("http://localhost/v1", "example")
        ep.client = Mock()
        reply = io.BytesIO(b"ok")
        reply.headers = {"Content-Type": "text/plain"}
        ep.client.open.side_effect = [io.BytesIO(b'{"data":[{"id":"example"}]}'), reply]
        with bench.relay(ep) as srv:
            req = Request(f"http://127.0.0.1:{srv.server_port}/v1/chat/completions",
                          b'{"model":"example","max_completion_tokens":5}')
            with urlopen(req, timeout=5) as response:
                self.assertEqual(response.read(), b"ok")
        request = ep.client.open.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["reasoning_effort"], "high")
        self.assertTrue(body["chat_template_kwargs"]["enable_thinking"])
        self.assertNotIn("max_completion_tokens", body)

    def test_binary_grades(self):
        ds = "Baseline exit code: 0\nNew tests exit code: 1\nreward=0"
        self.assertFalse(bench.score_test("ds", 0, ds))
        self.assertTrue(bench.score_test("ds", 0, ds.replace(": 1", ": 0").replace("=0", "=1")))
        self.assertFalse(bench.score_test("tb", 1, "1 failed"))
        self.assertTrue(bench.score_test("tb", 0, "2 passed"))
        for bad in [("ds", 1, ds), ("ds", 0, "reward=1"), ("tb", 2, "1 error"),
                    ("tb", 1, "1 failed, 1 error")]:
            with self.assertRaises(ValueError):
                bench.score_test(*bad)

    def test_automation_grade(self):
        task = dict(name="one", score=0.5, passed=False, steps=3, assertions_total=2)
        data = dict(meta=dict(model="example", harness="pi", reasoning_effort="high"), tasks=[task])
        self.assertFalse(bench.auto_grade(data, "one", "example"))
        task.update(score=1, passed=True)
        self.assertTrue(bench.auto_grade(data, "one", "example"))
        task.update(errors=["connection failure"])
        with self.assertRaises(ValueError):
            bench.auto_grade(data, "one", "example")

    def test_incomplete_and_resumed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks = {"tb": ["one", "two"]}
            for name in tasks["tb"]:
                folder = root / "tb" / name
                folder.mkdir(parents=True)
            bench.save(root / "tb/one/grade.json", {"task": "one", "pass": True})
            bench.save(root / "tb/two/error.json", {})
            part = bench.summary(root, tasks)["tb"]
            self.assertIsNone(part["local_pass_pct"])
            self.assertEqual(part["infrastructure_errors"], ["two"])
            bench.save(root / "tb/two/grade.json", {"task": "two", "pass": False})
            full = bench.summary(root, tasks)["tb"]
            self.assertEqual(full["local_pass_pct"], 50)
            self.assertEqual(full["infrastructure_errors"], [])


    def test_pilot_identity_and_order(self):
        original = json.loads(bench.PILOT_FILE.read_text())
        for model in ["glm", "deepseek", "tencent"]:
            with self.subTest(model=model):
                tasks = bench.pilot_tasks({s: list(reversed(v)) for s, v in original.items()})
                self.assertEqual(bench.digest(tasks), bench.PILOT_DIGEST)
                self.assertEqual([len(tasks[k]) for k in ("ds", "tb", "auto")], [10, 10, 30])
                for domain in bench.DOMAINS:
                    self.assertEqual(sum(n.startswith(domain + ".") for n in tasks["auto"]), 5)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "changed.json"
            original["tb"].reverse()
            bench.save(path, original)
            with self.assertRaisesRegex(ValueError, "order"):
                bench.pilot_tasks(original, path)
        original["ds"].pop()
        with self.assertRaisesRegex(ValueError, "selection"):
            bench.pilot_tasks(original)

    def test_frozen_inputs(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "pilot.lock"
            inputs = {"tasks": bench.PILOT_DIGEST, "images": {"first": "original"}}
            bench.lock_inputs(path, inputs, True)
            bench.lock_inputs(path, inputs, False)
            with self.assertRaises(FileExistsError):
                bench.lock_inputs(path, inputs, True)
            inputs["images"]["first"] = "changed"
            with self.assertRaisesRegex(ValueError, "changed"):
                bench.lock_inputs(path, inputs, False)

    def test_pilot_bounds(self):
        window = bench.PilotWindow("2027-01-01")
        for instant, expected in [("2027-01-01T11:59:59+00:00", False),
                                  ("2027-01-01T12:00:00+00:00", True),
                                  ("2027-01-02T03:29:59+00:00", True),
                                  ("2027-01-02T03:30:00+00:00", False),
                                  ("2027-01-02T05:00:00+00:00", False),
                                  ("2027-01-02T12:00:00+00:00", False)]:
            self.assertEqual(window.permits(bench.datetime.fromisoformat(instant)), expected)
        self.assertLess((window.end - window.start).total_seconds(), 16 * 3600)
        self.assertEqual(window.end.strftime("%H:%M"), "22:55")
        self.assertEqual(bench.PilotWindow("2027-07-01").start.astimezone(bench.timezone.utc).hour, 11)
        tasks = json.loads(bench.PILOT_FILE.read_text())
        seconds = {k: len(v) * (bench.PILOT_AGENT[k] + bench.PILOT_GRADER[k])
                   for k, v in tasks.items()}
        self.assertEqual(seconds["ds"] + seconds["tb"], 870 * 60)
        self.assertEqual(seconds["auto"], 840 * 60)

    def test_closing_window_blocks_calls_and_queue(self):
        window = Mock()
        window.permits.side_effect = [True, False]
        ep = bench.Endpoint("http://localhost/v1", "example", window)
        ep.client = Mock()
        ep.client.open.return_value = io.BytesIO(b'{"data":[{"id":"example"}]}')
        with self.assertRaisesRegex(RuntimeError, "window closed"):
            ep.request({"model": "example"})
        self.assertEqual(ep.client.open.call_count, 1)
        window.permits.side_effect = None
        window.permits.return_value = False
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            tasks = {"tb": ["one"], "ds": ["two"], "auto": ["three"]}
            self.assertEqual(bench.run(folder, folder, tasks, ep), 1)
            self.assertFalse((folder / "tb").exists())
            self.assertFalse((folder / "auto").exists())
            self.assertEqual(ep.client.open.call_count, 1)
