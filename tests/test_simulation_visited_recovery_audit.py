"""Exact lateral bound, shifted manual histories and witnessed suffix."""
import unittest
from engineering_lab import simulation_visited_recovery_audit as d
from engineering_lab import simulation_joint_trajectory_oracle as a1
from engineering_lab import simulation_adverse_suite as suite

class VisitedRecoveryTests(unittest.TestCase):
    def test_relaxed_lateral_bound_small_exhaustive(self):
        for old in range(-10,11):
            reachable={(0,old)}
            for n in range(5):
                settled=[y for y,step in reachable if step==0]
                bounds=d.displacement_bounds(old,n)
                self.assertEqual(bounds,None if not settled else (min(settled),max(settled)))
                for y in settled:
                    self.assertTrue(d.relaxed_possible(-y,old,n))
                reachable={(y+v,v) for y,step in reachable
                    for v in range(max(-d.lat.STEP,step-d.lat.ACCEL),
                                   min(d.lat.STEP,step+d.lat.ACCEL)+1)}

    def test_late_return_necessary_bound(self):
        self.assertEqual(d.earliest_lower_bound(0,0),0)
        self.assertFalse(d.relaxed_possible(-30,20,1))
        self.assertFalse(d.relaxed_possible(-600,-75,5))
        self.assertEqual(d.earliest_lower_bound(100,0),d.earliest_lower_bound(-100,0))

    def test_shifted_manual_suffix_and_joint_witness(self):
        c=suite.case("suffix-contract","dry",2,5000,
            {1:(100000,20000),2:(900000,20000)},manual=(2,),
            offsets={1:1000},commands=[dict(tick=10,car_id=2,
                throttle_permille=1000,brake_permille=0)])
        p=a1.problem(c["row"],c["width"],c["offsets"])
        # Independent, physically valid synthetic complete paths.
        ref={1:a1.auto_path(p,1,0,0,0,(20000,)*p["ticks"]),2:a1.manual_path(p,2)}
        self.assertTrue(a1.verify(p,ref))
        q=d.suffix_problem(p,ref,10)
        self.assertEqual(q["commands"][(0,2)],p["commands"][(10,2)])
        self.assertEqual(a1.manual_path(q,2),ref[2][10:])
        self.assertEqual(q["calendar"],p["calendar"][10:])
        result=d.probe(p,ref,20,1,None)
        self.assertEqual(result["status"],"JOINT_WITNESS")
        self.assertTrue(result["joint"]["solver_replay"])
        self.assertTrue(result["focal_only"]["solver_replay"])

    def test_dense_bounds_and_first_difference(self):
        p=dict(ids=(1,),manual=frozenset(),ticks=2)
        paths={1:((0,0,0,0,0),(0,5,0,5,0),(0,15,0,10,0))}
        out=d.dense_bounds(p,paths,1)
        self.assertEqual(out["first_lateral_motion"][1],1)
        self.assertEqual(out["first_bound_fail"][1],1)
        self.assertEqual(out["first_fleet_bound_fail"],1)
        self.assertEqual(len(out["timeline"]),3)
        self.assertIsNone(d.first_difference((1,2),(1,2)))
        self.assertEqual(d.first_difference((1,2),(1,3)),1)
        self.assertEqual(d.first_difference((1,),(1,2)),1)

    def test_nominal_counterfactual_detects_observed_command_change(self):
        c=suite.case("nominal-attribution-contract","dry",2,5000,
            {1:(100000,20000),2:(900000,20000)},manual=(2,),
            offsets={1:1000},commands=[dict(tick=10,car_id=2,
                throttle_permille=1000,brake_permille=0)])
        p=a1.problem(c["row"],c["width"],c["offsets"])
        paths={1:a1.auto_path(p,1,0,0,0,(20000,)*p["ticks"]),
               2:a1.manual_path(p,2)}
        self.assertTrue(a1.verify(p,paths))
        out=d.nominal_witness_audit(p,paths,paths)
        self.assertEqual(out["first_manual_state_divergence"][2],11)
        self.assertIsNone(out["first_environment_divergence"])
        self.assertIsNone(out["first_auto_action_change"][1])
        self.assertIsNone(out["first_auto_invalid_edge"][1])
