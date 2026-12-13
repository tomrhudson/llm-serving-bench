import hashlib
import json
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

from llm_serving_bench.client import RequestResult
from llm_serving_bench.provenance import capture
from llm_serving_bench.stats import summarize
from llm_serving_bench.workloads import PromptFactory, prepare_requests


class WordCounter:
    def tokenize_count(self, text):
        return len(text.split())


class MethodologyTests(unittest.TestCase):
    def test_v2_reuses_prefix_and_separates_replay(self):
        root = Path(__file__).resolve().parents[1]
        suite = json.loads((root / "configs/qwen-native-standard-v2.json").read_text())
        self.assertEqual(suite["name"], "qwen-native-standard-v2")
        factory = PromptFactory(WordCounter(), suite["seed"])
        groups = {}
        for scenario in suite["scenarios"]:
            if scenario.get("prompt_mode") == "shared" or scenario.get("kind") == "needle":
                config = dict(scenario, prompt_tokens=128)
                groups[config["name"]] = [r.prompt for r in prepare_requests(config, factory)]
        cold = groups["prefix-cold-32k-c4"]
        warm = groups["prefix-warm-32k-c4"]
        self.assertTrue(set(cold).isdisjoint(warm))
        self.assertEqual(len({p.rsplit(": ", 1)[1] for p in warm}), 4)
        self.assertEqual(len({p.rsplit("\nRequest variant", 1)[0] for p in cold + warm}), 1)
        self.assertEqual(cold, groups["prefix-replay-32k-c4"])
        self.assertEqual(len(set(groups["needle-240k-c1"])), 3)

    def test_ttft_variability_requires_multiple_observations(self):
        samples = [RequestResult(str(i), 0, 4, i, 5, 8) for i in (1, 2, 3, None)]
        stats = summarize(samples, 10, 1)
        self.assertEqual(stats["ttft_samples"], 3)
        self.assertEqual(stats["ttft_stdev_ms"], 1000)
        self.assertEqual(stats["ttft_min_ms"], 1000)
        self.assertEqual(stats["ttft_max_ms"], 3000)
        self.assertIsNone(summarize(samples[:1], 10, 1)["ttft_stdev_ms"])

    @patch("llm_serving_bench.provenance.harness_revision", return_value="a" * 40)
    def test_provenance_keeps_only_verified_fields(self, _):
        args = Namespace(checkpoint_revision="b" * 40)
        model = {"runtime_image_digest": "sha256:" + "c" * 64, "path": "unrelated"}
        info = capture(args, b"{}", model)
        self.assertEqual(info["suite_sha256"], hashlib.sha256(b"{}").hexdigest())
        self.assertEqual(info["runtime_image_digest_source"], "endpoint")
        self.assertEqual(info["checkpoint_revision_source"], "operator")
        self.assertNotIn("path", info)
        with self.assertRaises(ValueError):
            capture(args, b"{}", dict(model, checkpoint_revision="d" * 40))
