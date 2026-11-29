import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_agents as a, simulation_runner as r, simulation_foundation as f, simulation_builder as b, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def car(i,pos,speed,control="automatic"):
    return dict(car_id=i,team_id="T",progress_mm=pos,speed_mmps=speed,control=control)
def scenario(cars,**kw):
    s=dict(schema=1,scenario_id="SCN-AGENTS-TEST",rules="2012-research-v1",seed=42,tick_ms=1000,ticks=1,
           track_length_mm=1000000,initial_weather="dry",cars=cars,commands=[])
    s.update(kw);return s
class AgentTests(unittest.TestCase):
    def test_following_and_reference(self):
        s=scenario([car(1,0,30000),car(2,10000,0,"manual")])
        x=a.evaluate(s)
        self.assertEqual(x["final_state"][0]["distance_mm"],4699)
        self.assertEqual(x["diagnostics"]["automatic_limited_steps"],1)
        self.assertEqual(x["diagnostics"]["swept_contact_pair_ticks"],0)
        self.assertEqual(x["trace_sha256"],x["reference_trace_sha256"])
        self.assertEqual(x["metrics"]["ticks_executed"],1)
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k!="ticks_executed"))
    def test_wrap(self):
        s=scenario([car(1,995000,30000),car(2,5000,0,"manual")])
        x=a.evaluate(s)
        self.assertEqual(x["final_state"][0]["distance_mm"],4699)
        self.assertEqual(x["metrics"]["replay_mismatches"],0)
    def test_manual_unchanged_contacts_reported(self):
        s=scenario([car(1,0,30000,"manual"),car(2,10000,0,"manual")])
        x=a.evaluate(s)
        self.assertEqual(x["final_state"],r.evaluate(s)["final_state"])
        self.assertEqual(x["diagnostics"]["new_contact_pair_ticks"],1)
        self.assertEqual(x["metrics"]["manual_override_violations"],0)
    def test_coincident_and_tie(self):
        s=scenario([car(3,0,10000),car(2,0,0,"manual"),car(1,0,0,"manual")])
        tick,rows,decisions,hits=next(a.frames(f.normalize(s)))
        self.assertEqual(decisions[2][1],[0,1])
        self.assertEqual(rows[2][2],0)
        self.assertEqual(a.evaluate(s)["diagnostics"]["initial_contact_pairs"],3)
    def test_radius_boundary(self):
        s=scenario([car(1,0,10000),car(2,150000,0,"manual")])
        self.assertEqual(next(a.frames(f.normalize(s)))[2][0][1],[150000,2])
        s["cars"][1]["progress_mm"]=150001
        self.assertIsNone(next(a.frames(f.normalize(s)))[2][0][1])
    def test_single_car_legacy_equivalence(self):
        s=scenario([car(1,999000,1000)],ticks=10,tick_ms=50,initial_weather="wet")
        self.assertEqual(a.evaluate(s)["final_state"],r.evaluate(s)["final_state"])
    def test_24_car_repeat_permutation(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        x=a.evaluate(s);t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        self.assertEqual(x,a.evaluate(t))
        self.assertEqual(x["trace_sha256"],x["reference_trace_sha256"])
        self.assertGreater(x["diagnostics"]["automatic_limited_steps"],0)
        self.assertEqual(x["metrics"]["ticks_executed"],120)
    def test_fractional_and_budget(self):
        s=scenario([car(1,0,1001),car(2,5302,0,"manual")],tick_ms=1,ticks=10)
        x=a.evaluate(s)
        self.assertEqual(x["metrics"]["automatic_budget_violations"],0)
        self.assertEqual(x["metrics"]["state_invariant_violations"],0)
        self.assertEqual(x["metrics"]["replay_mismatches"],0)
        self.assertLessEqual(x["final_state"][0]["distance_mm"],1)
    def test_budget_bound(self):
        s=scenario([car(1,0,0)],tick_ms=1,ticks=1001)
        with self.assertRaises(ValueError):a.evaluate(s)
    def test_future_command_causal(self):
        s=scenario([car(1,0,5000),car(2,10000,0,"manual")],ticks=3,commands=[dict(tick=2,car_id=2,throttle_permille=1000,brake_permille=0)])
        t=copy.deepcopy(s);t["commands"]=[]
        self.assertEqual(a.evaluate(s)["trace"][:2],a.evaluate(t)["trace"][:2])
        self.assertNotEqual(a.evaluate(s)["trace"][2],a.evaluate(t)["trace"][2])
    def test_reference_mismatch_detected(self):
        s=scenario([car(1,0,10000),car(2,10000,0,"manual")])
        real=a.reference
        def altered(s):
            for tick,rows,decisions,hits in real(s):
                decisions[0][1]=None
                yield tick,rows,decisions,[[1,2]]
        with patch.object(a,"reference",altered):x=a.evaluate(s)
        self.assertEqual(x["metrics"]["observation_mismatches"],1)
        self.assertEqual(x["metrics"]["contact_diagnostic_mismatches"],1)
        self.assertEqual(x["metrics"]["replay_mismatches"],1)
    def test_registry_and_legacy_separation(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"multi";legacy=Path(d)/"legacy"
            b.freeze(source,reg.read_json(ROOT/"simulation-builder.json"),"EXP-SRC",SHA)
            x=r.execute(source,"EXP-SRC",out,"EXP-MULTI",SHA,a)
            self.assertEqual(x,r.check(out,"EXP-MULTI",SHA,a))
            self.assertEqual(x["reported_status"],"PASS")
            self.assertEqual(b.check(source,"EXP-SRC",SHA)["simulation_status"],"NOT_RUN")
            with self.assertRaises(ValueError):r.check(out,"EXP-MULTI",SHA)
            old=r.execute(source,"EXP-SRC",legacy,"EXP-LEGACY",SHA)
            self.assertEqual(old,r.check(legacy,"EXP-LEGACY",SHA))
            self.assertNotEqual(old["trace_sha256"],x["trace_sha256"])
            with self.assertRaises(ValueError):r.check(out,"EXP-MULTI","b"*40,a)
    def test_failure_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"multi"
            f.freeze(source,scenario([car(1,0,0)]),"EXP-SRC",SHA)
            with patch.object(a,"reference",lambda s:iter(())):
                x=r.execute(source,"EXP-SRC",out,"EXP-MULTI",SHA,a)
                self.assertEqual(x["reported_status"],"FAIL")
                self.assertEqual(r.check(out,"EXP-MULTI",SHA,a)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,"EXP-MULTI")["reported_status"],"FAIL")
            with self.assertRaises(ValueError):r.check(out,"EXP-MULTI",SHA,a)
