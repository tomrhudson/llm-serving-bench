import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts import run_agent_benchmarks as pilots


class AgentPilotTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.names = pilots.PROFILES["terminal"][2]
        self.config = pilots.job([Path(n) for n in self.names], "local", "http://example.test/v1", self.root)
        self.result = {
            "task_name": "terminal-bench/" + self.names[0],
            "config": {"agent": self.config["agents"][0]},
            "agent_execution": {"started_at": "2026-01-01T00:00:00Z",
                                "finished_at": "2026-01-01T00:00:05Z"},
            "agent_result": {"n_input_tokens": 50, "n_output_tokens": 12,
                             "metadata": {"prompt": "private canary"}},
            "verifier_result": {"rewards": {"reward": 1}},
            "reward_valid": True,
        }

    def write(self, index):
        path = self.root / str(index)
        path.mkdir()
        (path / "result.json").write_text(json.dumps(self.result))

    def summary(self):
        return pilots.summarize(self.root, "terminal", "local")

    def test_budget_and_single_attempt(self):
        self.assertEqual(len(set(self.names)), 10)
        self.assertEqual(self.config["n_samples"], 1)
        self.assertEqual(self.config["n_concurrent_trials"], 3)
        self.assertEqual(self.config["agents"][0]["override_timeout_sec"], 600)
        self.assertTrue(self.config["environment"]["delete"])
        self.assertNotIn("llm_call_kwargs", self.config["agents"][0]["kwargs"])

    def test_extended_low_requests_thinking_and_separates_protocols(self):
        extended = pilots.job([Path(n) for n in self.names], "local",
                              "http://example.test/v1", self.root, "extended-low")
        agent = extended["agents"][0]
        self.assertEqual(agent["override_timeout_sec"], 3600)
        self.assertEqual(agent["kwargs"]["max_turns"], 128)
        self.assertEqual(agent["kwargs"]["llm_call_kwargs"]["extra_body"], {
            "chat_template_kwargs": {"enable_thinking": True},
            "reasoning_effort": "low",
        })
        for field in ("tasks", "environment", "n_samples", "n_concurrent_trials"):
            self.assertEqual(extended[field], self.config[field])
        self.result["config"]["agent"] = agent
        self.write(0)
        self.assertEqual(self.summary()["graded"], 0)
        summary = pilots.summarize(self.root, "terminal", "local", "extended-low")
        self.assertEqual(summary["graded"], 1)
        self.assertEqual(summary["requested_reasoning_effort"], "low")
        self.assertEqual((summary["seconds"], summary["max_turns"]), (3600, 128))

    def test_extended_low_rejects_missing_thinking_or_changed_effort(self):
        for change in ({"reasoning_effort": "high"}, {"chat_template_kwargs": {}}):
            agent = self.result["config"]["agent"]
            agent.update(pilots.agent_settings("extended-low"))
            agent["kwargs"]["llm_call_kwargs"]["extra_body"].update(change)
            with self.assertRaises(ValueError):
                pilots.grade(self.result, "terminal", "local", "extended-low")

    def test_complete_and_sanitized(self):
        for index, name in enumerate(self.names):
            self.result["task_name"] = "terminal-bench/" + name
            self.result["verifier_result"]["rewards"]["reward"] = index % 2
            self.write(index)
        summary = self.summary()
        self.assertEqual(summary["mean_reward"], 0.5)
        self.assertEqual(summary["full_credit"], 5)
        self.assertEqual(summary["median_success_seconds"], 5)
        self.assertNotIn("private canary", json.dumps(summary))
        self.assertNotIn("example.test", json.dumps(summary))

    def test_incomplete_with_timeout_and_grader_error(self):
        self.result["exception_info"] = {"exception_type": "AgentTimeoutError"}
        self.write(0)
        self.result["task_name"] = self.names[1]
        self.result["exception_info"] = {"exception_type": "VerifierTimeoutError"}
        self.write(1)
        summary = self.summary()
        self.assertIsNone(summary["mean_reward"])
        self.assertEqual(summary["graded"], 1)
        self.assertTrue(summary["trials"][self.names[0]]["timeout"])
        self.assertIn(self.names[1], summary["incomplete"])

    def test_reject_duplicate_or_foreign_trial(self):
        self.write(0)
        self.write(1)
        with self.assertRaises(ValueError):
            self.summary()
        with self.assertRaises(ValueError):
            pilots.summarize(self.root, "sweep", "local")

    def test_invalid_rewards_and_wrong_model(self):
        with self.assertRaises(ValueError):
            pilots.grade(self.result, "terminal", "other")
        for invalid in (-1, 2, True, float("nan")):
            self.result["verifier_result"]["rewards"]["reward"] = invalid
            with self.assertRaises(ValueError):
                pilots.grade(self.result, "terminal", "local")

    def test_sweep_requires_valid_grader(self):
        rewards = {"reward": 0.2, "n_subtasks": 10, "grader_failed": 0}
        self.result["verifier_result"]["rewards"] = rewards
        self.assertEqual(pilots.grade(self.result, "sweep", "local")["credited"], 2)
        rewards["grader_failed"] = 1
        with self.assertRaises(ValueError):
            pilots.grade(self.result, "sweep", "local")

    def test_arm_interpreter_pin_fails_closed(self):
        with self.assertRaises(ValueError):
            pilots.arm_verifier("FROM something-else")

    def test_trajectory_excludes_completion_marker_and_private_commands(self):
        self.write(0)
        directory = self.root / "0/agent"
        directory.mkdir()
        calls = [{"function_name": "bash_command", "arguments": "sensitive command"},
                 {"function_name": "mark_task_complete"}]
        (directory / "trajectory.json").write_text(json.dumps({
            "steps": [{"source": "user"}, {"source": "agent", "tool_calls": calls}],
        }))
        summary = self.summary()
        row = summary["trials"][self.names[0]]
        self.assertEqual((row["turns"], row["shell_calls"]), (1, 1))
        self.assertNotIn("sensitive command", json.dumps(summary))
