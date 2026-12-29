"""Temporary branch protection check. Close the PR without merging."""

import unittest


class BranchProtectionProbe(unittest.TestCase):
    def test_merge_gate(self):
        self.assertEqual(2 + 2, 5, "Temporary branch protection probe")
