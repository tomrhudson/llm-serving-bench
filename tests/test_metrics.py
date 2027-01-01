import unittest

from llm_serving_bench.metrics import metric_delta, parse_selected_metrics


class MetricsTests(unittest.TestCase):
    def test_bad_samples_do_not_discard_neighbors(self):
        for bad in ("1e", "1.2.3", "1e999", "-1e999", "NaN", "+Inf"):
            with self.subTest(bad=bad):
                parsed = parse_selected_metrics(
                    f"sglang:num_running_reqs 3\nsglang:token_usage {bad}\n"
                    "sglang:prompt_tokens_total 1.5e+2"
                )
                self.assertEqual(parsed, {
                    "sglang:num_running_reqs": 3, "sglang:prompt_tokens_total": 150,
                })

    def test_incomplete_labeled_total_cannot_inflate_delta(self):
        for bad in ("1e", "1e999", "NaN", "-1", "bad"):
            with self.subTest(bad=bad):
                before = parse_selected_metrics(
                    'sglang:num_requests_total{rank="0"} 3\n'
                    f'sglang:num_requests_total{{rank="1"}} {bad}\n'
                    'sglang:prompt_tokens_total 10'
                )
                after = {"sglang:num_requests_total": 104, "sglang:prompt_tokens_total": 15}
                self.assertEqual(before, {"sglang:prompt_tokens_total": 10})
                self.assertEqual(metric_delta(before, after), {"sglang:prompt_tokens_total": 5})

    def test_overflowing_counter_sum_is_unavailable(self):
        parsed = parse_selected_metrics(
            'sglang:prompt_tokens_total{model="a"} 1e308\n'
            'sglang:prompt_tokens_total{model="b"} 1e308\n'
            'sglang:prompt_tokens_total{model="c"} 3\n'
            'sglang:num_requests_total 7'
        )
        self.assertEqual(parsed, {"sglang:num_requests_total": 7})

    def test_parse_selected_and_sum_counters(self):
        text = """
# HELP ignored nope
sglang:num_running_reqs 3
sglang:prompt_tokens_total{model=\"a\"} 10
sglang:prompt_tokens_total{model=\"b\"} 5
other_metric 99
"""
        parsed = parse_selected_metrics(text)
        self.assertEqual(parsed["sglang:num_running_reqs"], 3)
        self.assertEqual(parsed["sglang:prompt_tokens_total"], 15)
        self.assertNotIn("other_metric", parsed)

    def test_delta_only_counters(self):
        before = {"sglang:prompt_tokens_total": 10, "sglang:num_running_reqs": 1}
        after = {"sglang:prompt_tokens_total": 15, "sglang:num_running_reqs": 2}
        self.assertEqual(metric_delta(before, after), {"sglang:prompt_tokens_total": 5})

    def test_reset_omitted_alongside_increasing_and_unchanged_counters(self):
        before = {"sglang:prompt_tokens_total": 100, "sglang:num_requests_total": 2,
                  "sglang:generation_tokens_total": 8}
        after = {"sglang:prompt_tokens_total": 5, "sglang:num_requests_total": 4,
                 "sglang:generation_tokens_total": 8}
        self.assertEqual(metric_delta(before, after), {
            "sglang:num_requests_total": 2, "sglang:generation_tokens_total": 0,
        })


if __name__ == "__main__":
    unittest.main()
