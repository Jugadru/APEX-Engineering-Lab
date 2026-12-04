"""Intervention controls and one complete two-car factorial comparison."""
import unittest
from engineering_lab import simulation_return_intervention as iv
from engineering_lab import simulation_adverse_suite as suite

class ReturnInterventionTests(unittest.TestCase):
    def test_subsets(self):
        self.assertEqual(iv.subsets((4,1)),[(),(1,),(4,),(1,4)])

    def test_two_car_controls(self):
        c=next(c for c in suite.manifest() if c["name"]=="sandwich-wrap-dry")
        r=iv.inspect(c["name"],c["row"],c["width"],c["offsets"],"strict")
        self.assertEqual(len(r["variants"]),4)
        for v in r["variants"]:
            self.assertTrue(v["comparison"]["unchanged"])
            self.assertTrue(v["comparison"]["replay_equal"])
            for d in v["drivers"]:
                if d["id"] not in v["allowed"]:
                    self.assertIsNone(d["first_early_active"])
        self.assertEqual(r["variants"][0]["comparison"]["old_held"],
                         r["variants"][0]["comparison"]["new_held"])
        self.assertEqual(r["promotion"],"NOT_AUTHORIZED")
