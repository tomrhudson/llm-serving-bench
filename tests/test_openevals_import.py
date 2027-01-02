import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import generate_results_summary as gen
from scripts import import_openevals as imp
from scripts import openevals_results as public
from scripts import run_openevals as runner


class PilotImportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        tasks = json.loads(runner.PILOT_FILE.read_text())
        lock = dict(tasks=runner.digest(tasks), agent=runner.PILOT_AGENT, grading=runner.PILOT_GRADER,
                    effort="high", max_tokens=32768, pins=runner.PINS, runner="fixture")
        (self.root / "pilot-v1.lock.json").write_text(json.dumps(lock))
        patcher = patch.object(imp, "COMPARISON", runner.digest(lock))
        patcher.start()
        self.addCleanup(patcher.stop)
        public_lock = patch.object(public, "COMPARISON", runner.digest(lock))
        public_lock.start()
        self.addCleanup(public_lock.stop)
        self.run_id = next(iter(imp.RUNS))
        day, model = imp.RUNS[self.run_id]
        self.folder = self.root / ".bench-runs" / self.run_id
        self.folder.mkdir(parents=True)
        (self.folder / "lock").touch()
        self.manifest = self.folder / "manifest.json"
        self.spec = dict(profile="pilot-v1", tasks=tasks, comparison_id=imp.COMPARISON, model=model,
                         pilot_day=day, agent_seconds=lock["agent"], grader_seconds=lock["grading"],
                         effort="high", max_tokens=32768, pins=runner.PINS, runner="fixture")
        self.manifest.write_text(json.dumps(self.spec))
        for suite, names in tasks.items():
            for i, name in enumerate(names):
                dest = self.folder / suite / name
                (dest / "attempt-test").mkdir(parents=True)
                grade = {"task": name, "pass": i < 5, "attempt": "attempt-test", "private": "omit me"}
                (dest / "grade.json").write_text(json.dumps(grade))
        self.task = self.folder / "ds" / tasks["ds"][0]

    def collect(self):
        return imp.collect(self.root, self.run_id)

    def test_incomplete(self):
        (self.task / "grade.json").unlink()
        (self.task / "error.json").write_text("{}")
        row = self.collect()
        self.assertEqual(row["suites"]["ds"]["errors"], 1)
        text = imp.render({self.run_id: row})
        self.assertIn("4/9", text)
        self.assertIn("49/50", text)
        self.assertTrue(text.strip().endswith("— |"))

    def test_reject_mixed_inputs(self):
        for key, bad in [("model", "wrong"), ("tasks", {}), ("comparison_id", "bad"),
                         ("agent_seconds", {}), ("pilot_day", "2027-01-05")]:
            self.manifest.write_text(json.dumps(dict(self.spec, **{key: bad})))
            with self.assertRaises(ValueError):
                self.collect()

    def test_reject_invalid_grades_and_extra_fields(self):
        row = self.collect()
        with self.assertRaises(ValueError):
            imp.validate(dict(row, prompt="private"), self.run_id)
        row["suites"]["ds"]["passed"] = 11
        with self.assertRaises(ValueError):
            imp.validate(row, self.run_id)
        (self.task / "grade.json").write_text(json.dumps({"task": self.task.name, "pass": 1}))
        with self.assertRaises(ValueError):
            self.collect()

    def test_catalog_and_summary(self):
        (self.task / "attempt-test" / "timeout").touch()
        row = self.collect()
        self.assertEqual(row["suites"]["ds"]["graded_timeouts"], 1)
        self.assertNotIn("omit me", json.dumps(row))
        self.assertIn("38.90%", imp.render({self.run_id: row}))
        catalog, summary = self.root / "catalog.json", self.root / "README.md"
        data = json.loads(gen.CATALOG.read_text())
        data["openevals"] = {}
        catalog.write_text(json.dumps(data, indent=2))
        with patch.object(gen, "CATALOG", catalog), patch.object(gen, "SUMMARY", summary):
            summary.write_text(gen._summary_markdown(*gen._load_catalog(), {}))
            imp.update(self.run_id, row)
            self.assertIn("38.90%", summary.read_text())
            self.assertEqual(json.loads(catalog.read_text())["baselines"], data["baselines"])
            original = catalog.read_bytes()
            imp.update(self.run_id, row)
            imp.update(self.run_id, row, check=True)
            self.assertEqual(original, catalog.read_bytes())
            row["suites"]["tb"]["passed"] -= 1
            with self.assertRaisesRegex(ValueError, "differs"):
                imp.update(self.run_id, row)
