import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from engineering_lab import simulation_monte_carlo as mc, simulation_predictive as p
from engineering_lab import simulation_foundation as f, simulation_runner as r, simulation_builder as b, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"
SHA="a"*40
def fixture():return reg.read_json(ROOT/"simulation-foundation.json")
def config():return reg.read_json(ROOT/"simulation-monte-carlo-dry.json")
def small():
    s=fixture();s["ticks"]=12;s["commands"]=[c for c in s["commands"] if c["tick"]<12]
    c=config();c["samples"]=2;c["baseline"]["calendar"]["events"]=[]
    return s,c
class MonteCarloTests(unittest.TestCase):
    def test_generation_reproducible_and_canonical(self):
        s,c=small();x=mc.generate(s,c);t=copy.deepcopy(s);t["cars"].reverse();t["commands"].reverse()
        self.assertEqual(x,mc.generate(t,c))
        self.assertEqual(len(x),2)
        self.assertNotEqual(x,mc.generate(s,dict(c,seed=c["seed"]+1)))
        self.assertEqual(s,small()[0])
        self.assertEqual(c,small()[1])
    def test_sample_prefix_independent_of_count(self):
        s,c=small();self.assertEqual(mc.generate(s,c),mc.generate(s,dict(c,samples=4))[:2])
    def test_manifest_domain_and_manual_commands(self):
        s,_=b.build(reg.read_json(ROOT/"simulation-builder.json"))
        c=reg.read_json(ROOT/"simulation-monte-carlo-wet.json")
        rows=mc.generate(s,c)
        self.assertEqual(len(rows),4)
        for row in rows:
            v=row["scenario"]
            self.assertEqual(v["commands"],s["commands"])
            self.assertEqual([(x["car_id"],x["control"],x["team_id"]) for x in v["cars"]],
                             [(x["car_id"],x["control"],x["team_id"]) for x in s["cars"]])
            self.assertEqual(len({x["progress_mm"] for x in v["cars"]}),24)
            self.assertTrue(8000<=row["spacing_mm"]<=18000)
            self.assertEqual(row["scenario_sha256"],reg.digest(v))
            self.assertEqual(row["config_sha256"],reg.digest(row["config"]))
    def test_invalid_budget_and_schema(self):
        s,c=small()
        for bad in (dict(c,samples=5),dict(c,samples=True),dict(c,seed=-1),dict(c,extra=1)):
            with self.assertRaises(ValueError):mc.Profile(s,bad)
        with self.assertRaises(ValueError):mc.Profile(dict(s,ticks=121),c)
    def test_exact_distribution(self):
        self.assertEqual(mc.distribution([3,-1,3]),dict(count=3,sum=5,min=-1,max=3,sorted_values=[-1,3,3]))
    def test_aggregate_preserves_adverse(self):
        keys=dict(distance_mm=1,focal_pair_ticks=0,global_onsets=0,final_speed_mmps=1)
        row=dict(index=0,scores={n:dict(keys) for n in mc.NAMES},checks={"predictive":{"infeasible_ticks":1}})
        row["scores"]["predictive"].update(focal_pair_ticks=2,global_onsets=1)
        a=mc.aggregate([row])
        self.assertEqual(a["contact_samples"]["predictive"],[0])
        self.assertEqual(a["predictive_global_regression_samples"],[0])
        self.assertEqual(a["predictive_infeasible_samples"],[0])
        self.assertEqual(a["deltas_vs_balanced"]["predictive"]["focal_pair_ticks"]["sum"],2)
    def test_pair_execution_and_reference(self):
        s,c=small();m=mc.Profile(s,c)
        for row in m.manifest:
            x=mc.sample(row)
            self.assertEqual(set(x["scores"]),set(mc.NAMES))
            self.assertTrue(all(v==0 for v in x["errors"].values()))
            self.assertEqual(x["traces"],x["reference_traces"])
    def test_manifest_binding_and_old_criteria(self):
        s,c=small();m=mc.Profile(s,c)
        self.assertTrue(all(m.CRITERIA[k]==v for k,v in p.Profile.CRITERIA.items()))
        self.assertEqual(m.CRITERIA["ensemble_policy_runs_completed"]["threshold"],8)
        m.manifest[0]["scenario"]["seed"]^=1
        with self.assertRaises(ValueError):m.validate(s)
    def test_registry_baseline_and_replay(self):
        s=fixture();c=config();c["samples"]=2;m=mc.Profile(s,c)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"source";out=Path(d)/"ensemble"
            f.freeze(src,s,"EXP-SOURCE",SHA)
            x=r.execute(src,"EXP-SOURCE",out,"EXP-MC",SHA,m)
            self.assertEqual(x["reported_status"],"PASS")
            self.assertEqual(x["metrics"]["ensemble_policy_runs_completed"],8)
            self.assertEqual(x["diagnostics"]["ensemble"]["trace_sha256"],x["diagnostics"]["ensemble"]["reference_trace_sha256"])
            self.assertEqual(x,r.check(out,"EXP-MC",SHA,m))
            with self.assertRaises(ValueError):r.check(out,"EXP-MC",SHA,mc.Profile(s,dict(c,seed=c["seed"]+1)))
    def test_reference_failure_counted(self):
        s,c=small();row=mc.generate(s,c)[0];real=mc.pred.evaluate
        def wrong(s,c):
            x=real(s,c);x["counts"]["replay"]+=1;return x
        with patch.object(mc.pred,"evaluate",wrong):x=mc.sample(row)
        self.assertGreater(x["errors"]["replay"],0)
