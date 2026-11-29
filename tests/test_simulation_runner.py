import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_runner as r, simulation_foundation as f, simulation_builder as b, registry as reg

SHA="a"*40
SRC="EXP-SOURCE-001"
ID="EXP-RUN-001"
ROOT=Path(__file__).resolve().parent.parent/"research"
def scenario(**kw):
    s=dict(schema=1,scenario_id="SCN-RUN-TEST",rules="2012-research-v1",seed=42,tick_ms=1000,ticks=3,
           track_length_mm=1000000,initial_weather="dry",
           cars=[dict(car_id=1,team_id="A",progress_mm=999000,speed_mmps=1000,control="manual")],
           commands=[dict(tick=0,car_id=1,throttle_permille=500,brake_permille=0),
                     dict(tick=2,car_id=1,throttle_permille=0,brake_permille=1000)])
    s.update(kw);return s
class RunnerTests(unittest.TestCase):
    def test_manual_exact_and_wrap(self):
        x=r.evaluate(scenario());v=x["final_state"][0]
        self.assertEqual(v["distance_mm"],8000);self.assertEqual(v["progress_mm"],7000)
        self.assertEqual(v["line_crossings"],1);self.assertEqual(v["speed_mmps"],0)
        self.assertEqual(v["manual_commands"],2)
        self.assertEqual(x["metrics"],dict(ticks_executed=3,invalid_commands=0,replay_mismatches=0,state_invariant_violations=0))
    def test_fractional_motion(self):
        s=scenario(tick_ms=1,ticks=3,commands=[])
        s["cars"][0]["speed_mmps"]=501
        x=r.evaluate(s)["final_state"][0]
        self.assertEqual((x["distance_mm"],x["remainder"]),(1,503))
    def test_automatic_weather_and_speed_cap(self):
        s=scenario(commands=[],ticks=1);s["cars"][0].update(control="automatic",speed_mmps=0)
        self.assertEqual(r.evaluate(s)["final_state"][0]["speed_mmps"],3000)
        s["initial_weather"]="wet"
        self.assertEqual(r.evaluate(s)["final_state"][0]["speed_mmps"],2100)
        s["cars"][0]["speed_mmps"]=119999
        self.assertEqual(r.evaluate(s)["final_state"][0]["speed_mmps"],120000)
    def test_negative_truncation(self):
        s=scenario(tick_ms=1,ticks=1,commands=[dict(tick=0,car_id=1,throttle_permille=0,brake_permille=1)])
        self.assertEqual(r.evaluate(s)["final_state"][0]["speed_mmps"],1000)
    def test_full_grid_repeat(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        a=r.evaluate(s);self.assertEqual(a,r.evaluate(s))
        self.assertEqual(a["metrics"],dict(ticks_executed=120,invalid_commands=0,replay_mismatches=0,state_invariant_violations=0))
        self.assertEqual(a["trace_sha256"],a["reference_trace_sha256"])
        self.assertEqual(len(a["final_state"]),24)
    def test_permutation_and_input_immutable(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"));original=copy.deepcopy(s)
        t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        self.assertEqual(r.evaluate(s),r.evaluate(t));self.assertEqual(s,original)
    def test_future_command_causal(self):
        s=scenario();t=copy.deepcopy(s);t["commands"].pop()
        a=r.evaluate(s);z=r.evaluate(t)
        self.assertEqual(a["trace"][:2],z["trace"][:2]);self.assertNotEqual(a["trace"][2],z["trace"][2])
    def test_reference_disagreement_detected(self):
        s=scenario();real=r.reference
        def bad(v):
            for tick,rows in real(v):
                if tick==2:rows=[tuple([rows[0][0],rows[0][1]+1,*rows[0][2:]])]
                yield tick,rows
        with patch.object(r,"reference",bad):
            x=r.evaluate(s)
        self.assertEqual(x["metrics"]["replay_mismatches"],1);self.assertEqual(x["first_mismatch"]["tick"],2)
    def test_missing_tick_detected(self):
        real=r.frames
        with patch.object(r,"frames",lambda s:iter(list(real(s))[:-1])):
            x=r.evaluate(scenario())
        self.assertEqual(x["metrics"]["ticks_executed"],2);self.assertGreater(x["metrics"]["replay_mismatches"],0)
    def test_max_tick_trace_budget(self):
        s=scenario(tick_ms=1,ticks=10000,commands=[])
        x=r.evaluate(s)
        self.assertEqual(x["metrics"]["ticks_executed"],10000)
        self.assertLess(len(reg.canonical(x)),reg.LIMIT)
    def test_registry_and_builder_compatibility(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"run"
            b.freeze(source,reg.read_json(ROOT/"simulation-builder.json"),SRC,SHA)
            x=r.execute(source,SRC,out,ID,SHA)
            self.assertEqual(x,r.check(out,ID,SHA));self.assertEqual(x["reported_status"],"PASS")
            self.assertEqual(b.check(source,SRC,SHA)["simulation_status"],"NOT_RUN")
            self.assertEqual(reg.verify(out,ID)["artifact_bytes"],"MATCH")
            with self.assertRaises(FileExistsError):r.execute(source,SRC,out,ID,SHA)
    def test_plain_source_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"run"
            f.freeze(source,scenario(),SRC,SHA);r.execute(source,SRC,out,ID,SHA)
            with self.assertRaises(ValueError):r.check(out,ID,"b"*40)
            a=reg.read_json(out/"artifacts"/"simulation.json");a["observations"]["trace"][0]="0"*64
            (out/"artifacts"/"simulation.json").write_bytes(reg.canonical(a))
            with self.assertRaises(ValueError):r.check(out,ID,SHA)
    def test_source_and_id_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"run"
            f.freeze(source,scenario(),SRC,SHA)
            with self.assertRaises(ValueError):r.execute(source,SRC,out,SRC,SHA)
            (source/"recipe.json").write_text("{}")
            with self.assertRaises(ValueError):r.execute(source,SRC,out,ID,SHA)
            self.assertFalse(out.exists())
    def test_failure_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"source";out=Path(d)/"run"
            f.freeze(source,scenario(),SRC,SHA);real=r.reference
            with patch.object(r,"reference",lambda s:iter(list(real(s))[:-1])):
                x=r.execute(source,SRC,out,ID,SHA)
                self.assertEqual(x["reported_status"],"FAIL")
                self.assertEqual(r.check(out,ID,SHA)["reported_status"],"FAIL")
            self.assertEqual(reg.verify(out,ID)["reported_status"],"FAIL")
            with self.assertRaises(ValueError):r.check(out,ID,SHA)
