import copy
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_contact_audit as a, simulation_competition as c
from engineering_lab import simulation_foundation as f, simulation_builder as b, simulation_runner as r, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():return reg.read_json(ROOT/"simulation-foundation.json")
def config():return reg.read_json(ROOT/"simulation-competition-dry.json")
class ContactAuditTests(unittest.TestCase):
    def test_boundary_oracle(self):
        self.assertEqual(a.first_contact(6005,-985,5303000),Fraction(141,197))
        self.assertEqual(a.first_contact(5300,1,1000000),Fraction(0))
        self.assertEqual(a.first_contact(994000,1000,1000000),Fraction(7,10))
        self.assertIsNone(a.first_contact(5301,0,1000000))
        self.assertEqual(a.first_contact(-6000,12000,1000000),Fraction(7,120))
    def test_reproduce_adverse_and_preserve_trace(self):
        s=fixture();p=a.Profile(s,config());x=p.evaluate(s)
        old=c.Profile(s,config()).evaluate(s)
        self.assertEqual(x["policy_results"],old["policy_results"])
        self.assertEqual(x["trace_sha256"],old["trace_sha256"])
        self.assertEqual(x["diagnostics"]["scores"],old["diagnostics"]["scores"])
        audit=x["diagnostics"]["contact_audit"];bad=audit["conservative"]
        self.assertEqual((bad["pair_ticks"],bad["new_pair_ticks"],bad["initial_overlap_ticks"]),(12,1,11))
        self.assertEqual(bad["rear_manual_infeasible_onsets"],1)
        self.assertEqual(bad["pairs"][0]["pair"],[1,2])
        d=bad["pairs"][0]["first_onset"]
        self.assertEqual(d["tick_zero_based"],4)
        self.assertEqual(d["first_fraction"],[141,197])
        self.assertEqual(d["signed_start_gap_mm"],6005)
        self.assertGreater(d["rear_manual_required_advance_mm"],d["max_admissible_advance_mm"])
        self.assertEqual(audit["balanced"]["pair_ticks"],0)
        self.assertEqual(audit["aggressive"]["pair_ticks"],0)
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k not in ("ticks_executed","policy_runs_completed")))
    def test_wet_full_grid_and_permutation(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        cfg=reg.read_json(ROOT/"simulation-competition-wet.json")
        x=a.Profile(s,cfg).evaluate(s)
        self.assertEqual(x["metrics"]["contact_oracle_mismatches"],0)
        self.assertEqual(x["metrics"]["advance_bound_mismatches"],0)
        self.assertTrue(all(v["pair_ticks"]==0 for v in x["diagnostics"]["contact_audit"].values()))
        t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        self.assertEqual(x,a.Profile(t,cfg).evaluate(t))
    def test_initial_overlap_not_onset(self):
        s=fixture();s["cars"]=[dict(s["cars"][0],progress_mm=0,speed_mmps=0),dict(s["cars"][1],progress_mm=0,speed_mmps=0)]
        s["ticks"]=1;s["commands"]=[]
        cfg=dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=[]))
        x=a.Profile(s,cfg).evaluate(s)["diagnostics"]["contact_audit"]["conservative"]
        self.assertEqual((x["pair_ticks"],x["new_pair_ticks"],x["initial_overlap_ticks"]),(1,0,1))
        self.assertIsNone(x["pairs"][0]["first_onset"])
    def test_bad_oracle_detected_and_preserved(self):
        s=fixture();p=a.Profile(s,config())
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"audit"
            f.freeze(src,s,"EXP-SOURCE",SHA)
            with patch.object(a,"first_contact",return_value=None):
                x=r.execute(src,"EXP-SOURCE",out,"EXP-AUDIT",SHA,p)
                self.assertEqual(x["reported_status"],"FAIL")
                self.assertGreater(x["metrics"]["contact_oracle_mismatches"],0)
                self.assertEqual(r.check(out,"EXP-AUDIT",SHA,p)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,"EXP-AUDIT")["reported_status"],"FAIL")
    def test_registry_and_separate_profile(self):
        s=fixture();p=a.Profile(s,config())
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"audit"
            f.freeze(src,s,"EXP-SOURCE",SHA)
            x=r.execute(src,"EXP-SOURCE",out,"EXP-AUDIT",SHA,p)
            self.assertEqual(x["reported_status"],"PASS")
            self.assertEqual(x,r.check(out,"EXP-AUDIT",SHA,p))
            with self.assertRaises(ValueError):r.check(out,"EXP-AUDIT",SHA,c.Profile(s,config()))
