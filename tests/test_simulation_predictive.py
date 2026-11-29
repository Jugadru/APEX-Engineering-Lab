import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_predictive as p, simulation_contact_audit as a
from engineering_lab import simulation_builder as b, simulation_foundation as f, simulation_runner as r, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():return reg.read_json(ROOT/"simulation-foundation.json")
def config():return reg.read_json(ROOT/"simulation-competition-dry.json")
def tiny(cars):
    s=fixture();s.update(cars=cars,ticks=1,tick_ms=1000,commands=[])
    return s,dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=[]))
class PredictiveTests(unittest.TestCase):
    def test_adverse_original_and_corrective_target(self):
        s=fixture();cfg=config();x=p.Profile(s,cfg).evaluate(s);old=a.Profile(s,cfg).evaluate(s)
        self.assertEqual(x["policy_results"],old["policy_results"])
        self.assertEqual(x["diagnostics"]["contact_audit"],old["diagnostics"]["contact_audit"])
        self.assertEqual(x["trace_sha256"],old["trace_sha256"])
        self.assertEqual(x["diagnostics"]["predictive"]["baseline_focal_contacts"],12)
        self.assertEqual(x["metrics"]["predictive_new_focal_contacts"],0)
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k not in ("ticks_executed","policy_runs_completed")))
    def test_wet_full_grid(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        x=p.Profile(s,reg.read_json(ROOT/"simulation-competition-wet.json")).evaluate(s)
        self.assertEqual(x["metrics"]["predictive_new_focal_contacts"],0)
        self.assertEqual(x["metrics"]["predictive_global_contact_regression"],0)
        self.assertEqual(x["metrics"]["predictive_replay_mismatches"],0)
    def test_permutation_and_future_causality(self):
        s=fixture();cfg=config();x=p.evaluate(s,cfg)
        t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        z=copy.deepcopy(cfg);z["calendar"]["events"].reverse()
        self.assertEqual(x,p.evaluate(t,z))
        z=copy.deepcopy(cfg);z["calendar"]["events"]=z["calendar"]["events"][:3]
        self.assertEqual(x["trace"][:80],p.evaluate(s,z)["trace"][:80])
    def test_nominal_rate_and_ttc(self):
        speed,d=p.select(20000,21000,"green",50,0,120000,0)
        self.assertEqual(speed,19700);self.assertFalse(d["infeasible"])
        self.assertEqual(p.ttc(10301,5000),1000);self.assertIsNone(p.ttc(10000,0))
    def test_impossible_manual_rear_preserved(self):
        cars=fixture()["cars"][:2];cars[0].update(progress_mm=0,speed_mmps=100000)
        cars[1].update(progress_mm=6000,speed_mmps=0)
        s,cfg=tiny(cars);x=p.evaluate(s,cfg)
        self.assertEqual(x["counts"]["manual"],0)
        self.assertEqual(x["counts"]["new_focal_contacts"],1)
        self.assertEqual(x["counts"]["infeasible_ticks"],1)
        self.assertEqual(x["counts"]["unexplained_contacts"],0)
        self.assertTrue(x["first_infeasible"]["rear_constraint_unmet"])
        self.assertEqual(x["counts"]["replay"],0)
    def test_emergency_front_constraint(self):
        cars=fixture()["cars"][1:3];cars[0].update(progress_mm=0,speed_mmps=30000)
        cars[1].update(progress_mm=6000,speed_mmps=0)
        s,cfg=tiny(cars);x=p.evaluate(s,cfg)
        self.assertEqual(x["counts"]["new_focal_contacts"],0)
        self.assertEqual(x["counts"]["emergency_ticks"],1)
        self.assertEqual(x["counts"]["replay"],0)
    def test_wrap(self):
        cars=fixture()["cars"][:2];cars[0].update(progress_mm=5297000,speed_mmps=10000)
        cars[1].update(progress_mm=0,speed_mmps=10000)
        s,cfg=tiny(cars);x=p.evaluate(s,cfg)
        self.assertEqual(x["counts"]["replay"],0)
        self.assertEqual(x["counts"]["new_focal_contacts"],0)
    def test_reference_mismatch_detected(self):
        s=fixture();real=p.oracle
        def wrong(*args):
            d=real(*args);d["desired_speed_mmps"]+=1;return d
        with patch.object(p,"oracle",wrong):x=p.evaluate(s,config())
        self.assertEqual(x["counts"]["replay"],120)
    def test_registry_and_failure_preserved(self):
        cars=fixture()["cars"][:2];cars[0].update(progress_mm=0,speed_mmps=100000)
        cars[1].update(progress_mm=6000,speed_mmps=0)
        s,cfg=tiny(cars);profile=p.Profile(s,cfg)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"run";f.freeze(src,s,"EXP-SOURCE",SHA)
            x=r.execute(src,"EXP-SOURCE",out,"EXP-PRED",SHA,profile)
            self.assertEqual(x["reported_status"],"FAIL")
            self.assertEqual(r.check(out,"EXP-PRED",SHA,profile)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,"EXP-PRED")["reported_status"],"FAIL")
