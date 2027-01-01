import unittest
from copy import deepcopy

from scripts import openevals_results as pilot


class PilotResultsTests(unittest.TestCase):
    def setUp(self):
        self.key = next(iter(pilot.RUNS))
        date, model = pilot.RUNS[self.key]
        self.row = dict(date=date, model=model, comparison_id=pilot.COMPARISON, suites={
            k: dict(graded=n, passed=5, errors=0, graded_timeouts=0)
            for k, n in pilot.SIZES.items()
        })

    def test_pending_partial_and_equal_weight(self):
        self.assertIn("Awaiting verified results", pilot.render({}))
        complete = pilot.render({self.key: self.row})
        self.assertIn("38.90%", complete)
        self.assertIn("50/50", complete)
        self.row["suites"]["ds"].update(graded=9, errors=1)
        partial = pilot.render({self.key: self.row})
        self.assertIn("49/50", partial)
        self.assertNotIn("%", partial)
        self.assertIn("5/9", partial)

    def test_reject_nonaggregate_data_and_invalid_counts(self):
        for row in (dict(self.row, prompt="untrusted"), dict(self.row, model="other"),
                    dict(self.row, date="other"), dict(self.row, comparison_id="other")):
            with self.assertRaises(ValueError):
                pilot.render({self.key: row})
        for bad in ({"passed": True}, {"passed": -1}, {"passed": 11}, {"errors": 1},
                    {"graded_timeouts": 11}, {"logs": []}):
            row = deepcopy(self.row)
            row["suites"]["ds"].update(bad)
            with self.assertRaises(ValueError):
                pilot.render({self.key: row})
        with self.assertRaises(ValueError):
            pilot.render({"unknown": self.row})
