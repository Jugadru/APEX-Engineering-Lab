import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_competition as c, simulation_events as e, simulation_agents as a
from engineering_lab import simulation_runner as r, simulation_foundation as f, simulation_builder as b, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():return reg.read_json(ROOT/"simulation-foundation.json")
def config():return reg.read_json(ROOT/"simulation-competition-dry.json")
class CompetitionTests(unittest.TestCase):
    def test_all_policies_and_baseline(self):
        s=fixture();x=c.Profile(s,config()).evaluate(s)
        self.assertEqual(x["metrics"]["ticks_executed"],120)
        self.assertEqual(x["metrics"]["policy_runs_completed"],3)
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k not in ("ticks_executed","policy_runs_completed")))
        self.assertEqual(x["trace_sha256"],x["reference_trace_sha256"])
        self.assertEqual(x["diagnostics"]["total_policy_ticks"],360)
        self.assertEqual(x["policy_results"]["balanced"]["trace"],e.Profile(s,config()["calendar"]).evaluate(s)["trace"])
    def test_full_grid(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        x=c.Profile(s,reg.read_json(ROOT/"simulation-competition-wet.json")).evaluate(s)
        self.assertEqual(x["metrics"]["policy_runs_completed"],3)
        self.assertEqual(x["metrics"]["replay_mismatches"],0)
        self.assertEqual(x["metrics"]["balanced_baseline_mismatches"],0)
        self.assertEqual(len(x["policy_results"]["aggressive"]["final_state"]),24)
    def test_open_track_exact(self):
        s=fixture();s["cars"]=[dict(s["cars"][1],speed_mmps=0)];s["commands"]=[];s["ticks"]=1;s["tick_ms"]=1000
        p=c.Profile(s,dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=[])))
        x=p.evaluate(s)["diagnostics"]["scores"]
        self.assertEqual([x[n]["distance_mm"] for n in ("conservative","balanced","aggressive")],[2100,3000,4500])
        self.assertEqual([x[n]["requested_pedal_permille_ticks"] for n in ("conservative","balanced","aggressive")],[350,500,750])
    def test_only_focal_policy(self):
        s=fixture();s["cars"]=[dict(s["cars"][0],progress_mm=500000,speed_mmps=0),dict(s["cars"][1],progress_mm=0,speed_mmps=0),dict(s["cars"][3],progress_mm=1000000,speed_mmps=0)]
        s["commands"]=[];s["ticks"]=1;s["tick_ms"]=1000
        x=c.Profile(s,dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=[]))).evaluate(s)
        results=x["policy_results"]
        for i in (0,2):
            self.assertEqual(results["conservative"]["final_state"][i],results["aggressive"]["final_state"][i])
        self.assertNotEqual(results["conservative"]["final_state"][1],results["aggressive"]["final_state"][1])
    def test_margin(self):
        s=fixture();s["cars"]=[dict(s["cars"][1],progress_mm=0,speed_mmps=30000),dict(s["cars"][0],progress_mm=12000,speed_mmps=0)]
        s["commands"]=[];s["ticks"]=1;s["tick_ms"]=1000
        x=c.Profile(s,dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=[]))).evaluate(s)["diagnostics"]["scores"]
        self.assertEqual(x["conservative"]["distance_mm"],1699)
        self.assertEqual(x["balanced"]["distance_mm"],6699)
        self.assertEqual(x["aggressive"]["distance_mm"],6699)
    def test_permutation_and_repeat(self):
        s=fixture();d=config();t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        p=copy.deepcopy(d);p["calendar"]["events"].reverse()
        self.assertEqual(c.Profile(s,d).evaluate(s),c.Profile(t,p).evaluate(t))
        self.assertEqual(s,fixture());self.assertEqual(d,config())
    def test_future_causal(self):
        s=fixture();d=config();p=copy.deepcopy(d);p["calendar"]["events"]=p["calendar"]["events"][:3]
        x=c.Profile(s,d).evaluate(s);y=c.Profile(s,p).evaluate(s)
        for n in c.POLICIES:
            self.assertEqual(x["policy_results"][n]["trace"][:80],y["policy_results"][n]["trace"][:80])
    def test_invalid_focal(self):
        s=fixture();d=config()
        for v in (True,1,99):
            with self.assertRaises(ValueError):c.Profile(s,dict(d,focal_car_id=v))
        with self.assertRaises(ValueError):c.Profile(dict(s,ticks=241),d)
        with self.assertRaises(ValueError):c.Profile(s,dict(d,extra=True))
    def test_compare_signed_deltas(self):
        rows={"balanced":{"a":10,"b":4},"conservative":{"a":8,"b":2},"aggressive":{"a":15,"b":4}}
        self.assertEqual(c.compare(rows),{"balanced":{"a":0,"b":0},"conservative":{"a":-2,"b":-2},"aggressive":{"a":5,"b":0}})
    def test_registry_and_binding(self):
        s=fixture();p=c.Profile(s,config())
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"competition"
            f.freeze(src,s,"EXP-SRC",SHA)
            x=r.execute(src,"EXP-SRC",out,"EXP-COMP",SHA,p)
            self.assertEqual(x,r.check(out,"EXP-COMP",SHA,p))
            self.assertEqual(x["reported_status"],"PASS")
            with self.assertRaises(ValueError):r.check(out,"EXP-COMP",SHA,c.Profile(s,dict(config(),focal_car_id=4)))
            with self.assertRaises(ValueError):r.check(out,"EXP-COMP",SHA,e.Profile(s,config()["calendar"]))
    def test_adverse_replay_preserved(self):
        s=fixture();p=c.Profile(s,config());real=a.reference
        def wrong(s,timeline=None,policy=None):
            for frame in real(s,timeline,policy):
                if policy is not None and frame[0]==1:
                    yield frame[:4]+(["wet","green",[]],)
                else:yield frame
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"competition"
            f.freeze(src,s,"EXP-SRC",SHA)
            with patch.object(a,"reference",wrong):
                x=r.execute(src,"EXP-SRC",out,"EXP-COMP",SHA,p)
                self.assertEqual(x["reported_status"],"FAIL")
                self.assertEqual(r.check(out,"EXP-COMP",SHA,p)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,"EXP-COMP")["reported_status"],"FAIL")
    def test_policy_application_detected(self):
        s=fixture();p=c.Profile(s,config());real=a.frames
        def wrong(s,timeline=None,policy=None):
            for frame in real(s,timeline,policy):
                if policy is not None and frame[0]==1:
                    for d in frame[2]:
                        if d[0]==policy[0]:d[2]+=1
                yield frame
        with patch.object(a,"frames",wrong):x=p.evaluate(s)
        self.assertGreater(x["metrics"]["policy_application_mismatches"],0)
    def test_artifact_budget(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"));s["ticks"]=240
        x=c.Profile(s,reg.read_json(ROOT/"simulation-competition-wet.json")).evaluate(s)
        self.assertLess(len(reg.canonical(x)),reg.LIMIT)
