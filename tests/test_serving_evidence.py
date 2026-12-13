import json
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from llm_serving_bench.cli import execute
from llm_serving_bench.client import RequestResult
from llm_serving_bench.monitor import HostMonitor
from llm_serving_bench.report import markdown_report


class ServingEvidenceTests(unittest.TestCase):
    def test_timeout_redacts_target(self):
        target = "dummy@example.invalid"
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired(["ssh", target], 10)):
            sample = HostMonitor({})._sample("rank0", target)
        self.assertEqual(sample["error"], "TimeoutExpired")
        self.assertNotIn(target, json.dumps(sample))

    def test_input_fallback_and_telemetry_coverage(self):
        with (tempfile.TemporaryDirectory() as directory,
              patch("llm_serving_bench.cli.OpenAIClient") as client,
              patch("llm_serving_bench.cli.HostMonitor") as monitor,
              patch("builtins.print")):
            path = Path(directory) / "suite.json"
            path.write_text(json.dumps({"scenarios": [{"name": "test", "prompt_tokens": 50}]}))
            args = Namespace(suite=path, model="mock", api_key_env=None, timeout=1,
                             monitor_host=["rank0=dummy"], monitor_interval=1, label="run",
                             base_url="http://example.invalid", server_label="redacted")
            monitor.return_value.samples = [{"host": "rank0", "mem_used_bytes": 1},
                                            {"host": "rank0", "error": "TimeoutExpired"}]
            client.return_value.models.return_value = {"data": [{"id": "mock"}]}
            client.return_value.metrics_text.return_value = None
            client.return_value.tokenize_count.return_value = 50
            client.return_value.chat.return_value = RequestResult(
                "test-0", 0, 1, 0.1, 0, 10, prompt_tokens_source="missing",
                fixed_length_mismatch=True,
            )
            run = execute(args)
        summary = run["scenarios"][0]["summary"]
        self.assertEqual(summary["total_prompt_tokens"], 50)
        self.assertEqual(summary["prompt_tokens_prepared_requests"], 1)
        self.assertEqual(summary["fixed_length_mismatches"], 1)
        self.assertEqual(run["telemetry_coverage"]["rank0"]["percent"], 50)
        self.assertIn("1/2 (50.0%)", markdown_report(run))
