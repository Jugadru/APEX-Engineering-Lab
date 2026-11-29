import unittest
import tempfile
from pathlib import Path
from engineering_lab import simulation_robustness as a, simulation_monte_carlo as mc
from engineering_lab import simulation_foundation as f, simulation_runner as r
from engineering_lab import simulation_predictive as p, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():return reg.read_json(ROOT/"simulation-foundation.json")
def config():return reg.read_json(ROOT/"simulation-monte-carlo-dry.json")

class RobustnessTests(unittest.TestCase):
    def test_exact_squeeze_reproduction(self):
        row=mc.generate(fixture(),config())[2];old=mc.sample(row);x=a.diagnose(row,old)
        self.assertEqual(old["scores"]["predictive"]["distance_mm"],115496)
        self.assertEqual(x["pair_ticks"],29)
        self.assertEqual(x["new_focal_contacts"],1)
        self.assertEqual(x["certificate_mismatches"],0)
        self.assertEqual(x["trace_mismatches"],0)
        self.assertEqual(x["contact_mismatches"],0)
        first=x["first_new_contact"];sq=first["manual_sandwich"]
        self.assertEqual(first["tick_zero_based"],91)
        self.assertEqual(first["pair"],[2,3])
        self.assertEqual(first["cause"],"geometry")
        self.assertEqual((sq["front_id"],sq["rear_id"]),(1,3))
        self.assertTrue(sq["order_preserving_clearance_infeasible"])
        self.assertLess(sq["projected_span_mm"],10602)
        self.assertLess(x["first_warning"]["tick_zero_based"],91)
    def test_cause_distinctions(self):
        for low,high,prop,nominal,expected in (
            (11,10,20,0,"geometry"),(11,20,10,0,"actuation_or_flag"),
            (0,20,20,21,"nominal_deceleration"),(0,20,20,20,"feasible")):
            self.assertEqual(a.classify(dict(lower_speed_mmps=low,upper_speed_mmps=high),prop,"green",nominal),expected)
    def test_reserve_adverse_retained(self):
        row=mc.generate(fixture(),config())[2];old=mc.sample(row);x=a.compare_reserve(row,old)
        self.assertEqual(x["replay_mismatches"],0)
        self.assertEqual(x["contract_violations"],0)
        self.assertEqual(x["manual_violations"],0)
        self.assertEqual(x["scores"]["focal_pair_ticks"],29)
        self.assertEqual(x["scores"]["distance_mm"],115496)
    def test_reference_controller_pair_required(self):
        row=mc.generate(fixture(),config())[0]
        with self.assertRaises(ValueError):p.evaluate(row["scenario"],row["config"],a.reserve_candidate)
    def test_legacy_and_full_manifest_preserved(self):
        s=fixture();cfg=config();x=a.Profile(s,cfg).evaluate(s);old=mc.Profile(s,cfg).evaluate(s)
        self.assertEqual(x["ensemble"],old["ensemble"])
        self.assertEqual(x["predictive_result"],old["predictive_result"])
        self.assertEqual({k:x["metrics"][k] for k in old["metrics"]},old["metrics"])
        self.assertEqual(x["diagnostics"]["robustness"]["contacts"],29)
        self.assertEqual(x["diagnostics"]["robustness"]["challenger_promotion"],"NOT_AUTHORIZED")
        self.assertTrue(all(v==0 for k,v in x["metrics"].items() if k not in
            ("ticks_executed","policy_runs_completed","ensemble_samples_completed","ensemble_policy_runs_completed","robustness_samples_completed")))
    def test_wrong_evidence_detected(self):
        row=mc.generate(fixture(),config())[2];old=mc.sample(row)
        old["traces"]["predictive"]="0"*64
        old["scores"]["predictive"]["focal_pair_ticks"]=0
        x=a.diagnose(row,old)
        self.assertEqual(x["trace_mismatches"],1)
        self.assertGreater(x["contact_mismatches"],0)
    def test_registry_replay(self):
        s=fixture();cfg=config();cfg["samples"]=2;profile=a.Profile(s,cfg)
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"src";out=Path(d)/"robustness"
            f.freeze(source,s,"EXP-SOURCE",SHA)
            x=r.execute(source,"EXP-SOURCE",out,"EXP-ROB",SHA,profile)
            self.assertEqual(x["reported_status"],"PASS")
            self.assertEqual(r.check(out,"EXP-ROB",SHA,profile),x)
            with self.assertRaises(ValueError):r.check(out,"EXP-ROB",SHA,mc.Profile(s,cfg))
