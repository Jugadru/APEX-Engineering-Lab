"""Individual return gates and predeclared additional scenario coverage."""
import unittest
from engineering_lab import simulation_rear_forecast_holdout as holdout
from engineering_lab import simulation_adverse_suite as suite

def comparison(old,new,old_ticks=120,new_ticks=120):
    return dict(name="synthetic",old_held=old,new_held=new,
        old_ticks=old_ticks,new_ticks=new_ticks,old_status="COMPLETE",
        new_status="COMPLETE" if old_ticks==new_ticks else "NO_FEASIBLE_DISCRETE_OPTION",
        old_metrics={"contacts":0},new_metrics={"contacts":0},
        unchanged=True,replay_equal=True,
        old_mm=sum(abs(x[1]) for x in old),new_mm=sum(abs(x[1]) for x in new))

class RearForecastHoldoutTests(unittest.TestCase):
    def test_aggregate_improvement_can_hide_individual_regression(self):
        r=holdout.individual_gate([comparison([[1,680,-85],[4,2610,-60]],[[1,2610,-60]])])
        self.assertEqual(r["aggregate"]["improvement"],"PASS")
        self.assertEqual(r["individual_improvement"],"FAIL")
        self.assertEqual([v["id"] for v in r["vehicle_regressions"]],[1])
        self.assertEqual([v["id"] for v in r["recovered_vehicles"]],[4])

    def test_identity_and_truncation(self):
        r=holdout.individual_gate([comparison([[1,-3000,0]],[[2,0,5]])])
        self.assertEqual(r["individual_nonregression"],"FAIL")
        self.assertEqual(r["newly_held"][0]["id"],2)
        r=holdout.individual_gate([comparison([[1,3000,0]],[],new_ticks=65)])
        self.assertEqual(r["individual_improvement"],"FAIL")
        self.assertEqual(r["aggregate"]["noncomparable"],["synthetic"])
        r=holdout.individual_gate([comparison([[1,3000,0]],[])])
        self.assertEqual(r["individual_improvement"],"PASS")

    def test_holdout_manifest(self):
        rows=list(holdout.holdout_cases())
        self.assertEqual(len(rows),12)
        self.assertEqual(len({suite.binding(r) for r in rows}),12)
        self.assertTrue(all(r["row"]["scenario"]["ticks"]==120 for r in rows))
        self.assertEqual(sum(any(c["throttle_permille"]==1000
            for c in r["row"]["scenario"]["commands"]) for r in rows),8)
        self.assertEqual(sum(bool(r["row"]["config"]["calendar"]["events"]) for r in rows),4)
        self.assertEqual(holdout.DV,150)
        self.assertIsNone(holdout.CAP)
