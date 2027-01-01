import io
import json
import subprocess
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from llm_serving_bench.cli import execute, main
from llm_serving_bench.client import RequestResult
from llm_serving_bench.monitor import HostMonitor
from llm_serving_bench.report import markdown_report


class ServingEvidenceTests(unittest.TestCase):
    def test_duplicate_baselines_rejected_before_contacting_server(self):
        with (tempfile.TemporaryDirectory() as directory,
              patch("llm_serving_bench.cli.OpenAIClient") as client,
              patch("llm_serving_bench.cli.HostMonitor") as monitor,
              patch("sys.stderr", new_callable=io.StringIO) as stderr):
            suite = Path(directory) / "suite.json"
            output = Path(directory) / "run.json"
            suite.write_text(json.dumps({"scenarios": [
                {"name": "warmup", "flush_cache": True},
                {"name": "first", "comparison_group": "decode"},
                {"name": "parallel", "comparison_group": "decode", "concurrency": 4},
                {"name": "second", "comparison_group": "decode", "concurrency": "1"},
            ]}))
            with self.assertRaises(SystemExit) as error:
                main(["--suite", str(suite), "--output", str(output), "--label", "test",
                      "--base-url", "http://example.invalid", "--model", "mock"])
            client.assert_not_called()
            monitor.assert_not_called()
            self.assertEqual(error.exception.code, 2)
            for word in ("baseline", "decode", "first", "second"):
                self.assertIn(word, stderr.getvalue())
            self.assertFalse(output.exists())
            self.assertFalse(output.with_suffix(".md").exists())

    def test_cli_reports_counter_reset_and_keeps_valid_metrics(self):
        with (tempfile.TemporaryDirectory() as directory,
              patch("llm_serving_bench.cli.OpenAIClient") as client,
              patch("llm_serving_bench.cli.HostMonitor") as monitor,
              patch("builtins.print")):
            suite = Path(directory) / "suite.json"
            output = Path(directory) / "run.json"
            suite.write_text(json.dumps({"scenarios": [{"name": "decode"}]}))
            monitor.return_value.samples = []
            client.return_value.models.return_value = {"data": [{"id": "mock"}]}
            client.return_value.tokenize_count.return_value = 256
            client.return_value.chat.return_value = RequestResult("decode-0", 0, 1, 0.1, 256, 10)
            client.return_value.metrics_text.side_effect = [
                "sglang:token_usage 1e999",
                "sglang:prompt_tokens_total 100\nsglang:num_requests_total 2",
                "sglang:prompt_tokens_total 5\nsglang:num_requests_total 3",
                "sglang:token_usage 1.2.3\nsglang:num_running_reqs 4",
            ]
            main(["--suite", str(suite), "--output", str(output), "--label", "test",
                  "--base-url", "http://example.invalid", "--model", "mock"])
            run = json.loads(output.read_text())
            report = output.with_suffix(".md").read_text()

        json.dumps(run, allow_nan=False)
        scenario = run["scenarios"][0]
        self.assertEqual(scenario["metrics_before"]["sglang:prompt_tokens_total"], 100)
        self.assertEqual(scenario["metrics_after"]["sglang:prompt_tokens_total"], 5)
        self.assertEqual(scenario["metric_deltas"], {"sglang:num_requests_total": 1})
        self.assertEqual(run["server_metrics_after"], {"sglang:num_running_reqs": 4})
        warnings = [note for note in run["notes"] if "reset" in note.lower()]
        self.assertEqual(len(warnings), 1)
        self.assertIn("decode", warnings[0])
        self.assertIn("sglang:prompt_tokens_total", warnings[0])
        self.assertIn(warnings[0], report)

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
