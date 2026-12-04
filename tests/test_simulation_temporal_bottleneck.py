"""Observational invariance and bounded temporal return evidence."""
import json
import unittest
from engineering_lab import simulation_temporal_bottleneck as diag
from engineering_lab import simulation_adverse_suite as suite
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated

class TemporalBottleneckTests(unittest.TestCase):
    def test_isolated_control(self):
        c=isolated("dry")
        report=diag.inspect(c["row"],5000,c["offsets"],(1,))
        self.assertTrue(report["trace_unchanged"])
        v=report["vehicles"][0]
        self.assertEqual(v["summary"]["final_mm"],0)
        self.assertIsNotNone(v["summary"]["first_fixed_peer_witness"])
        self.assertIsNotNone(v["summary"]["first_reserved"])
        self.assertTrue(all(h["candidates"]>=h["projected_clear"] for h in v["history"]))
        self.assertEqual(report["promotion"],"NOT_AUTHORIZED")

    def test_critical_temporal_evidence(self):
        report=diag.collect(ROOT)
        summaries=diag.summary(report)
        print("TEMPORAL_BOTTLENECK "+json.dumps(summaries,sort_keys=True),flush=True)
        self.assertEqual(sum(len(v) for v in summaries.values()),5)
        self.assertEqual(set(summaries),set(diag.CRITICAL))
        for c in report["cases"].values():
            self.assertTrue(c["trace_unchanged"])
            self.assertEqual(c["ticks"],120)
            for v in c["vehicles"]:
                self.assertGreater(v["summary"]["displaced_ticks"],0)
                self.assertTrue(all(h["projected_in_time"]<=h["projected_clear"]<=h["candidates"]
                                    for h in v["history"]))
        self.assertEqual(report["release_status"],"BLOCKED")
