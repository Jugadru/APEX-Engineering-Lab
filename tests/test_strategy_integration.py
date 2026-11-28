import copy
import unittest
from engineering_lab import strategy_integration as g, experimental as e, stage_closure as c
from test_stage_closure import fixture

SHA="a"*40
class GateTests(unittest.TestCase):
    def reports(self):
        specs=e.specs();rows=[]
        for name,_,_ in g.ENTRIES:
            s=specs[name]
            rows.append(dict(experiment=name,revision=SHA,reported_status="PASS",origin="SYNTHETIC",
                promotion="NOT_AUTHORIZED",gameplay_validation="NOT_RUN",configuration=s["config"],
                metrics=[dict(metric=k,**rule,observed=rule["threshold"],criterion_met=True) for k,rule in s["criteria"].items()],
                result_sha256="b"*64))
        return rows,specs
    def test_complete_synthetic(self):
        rows,specs=self.reports()
        # Strict criteria, if any, need an observed value inside the boundary.
        for r in rows:
            for m in r["metrics"]:
                if m["op"]=="lt":m["observed"]-=1
                if m["op"]=="gt":m["observed"]+=1
        self.assertEqual(g.synthetic(rows,SHA,specs)["promotion"],"NOT_AUTHORIZED")
    def test_missing(self):
        rows,specs=self.reports()
        with self.assertRaises(ValueError):g.synthetic(rows[:-1],SHA,specs)
    def test_wrong_revision(self):
        rows,specs=self.reports();rows[0]["revision"]="b"*40
        with self.assertRaises(ValueError):g.synthetic(rows,SHA,specs)
    def test_promotion_rejected(self):
        rows,specs=self.reports();rows[0]["promotion"]="AUTHORIZED"
        with self.assertRaises(ValueError):g.synthetic(rows,SHA,specs)
    def test_criterion_tamper(self):
        rows,specs=self.reports();rows[0]["metrics"][0]["threshold"]+=1
        with self.assertRaises(ValueError):g.synthetic(rows,SHA,specs)
    def test_config_tamper(self):
        rows,specs=self.reports();rows[0]["configuration"]=dict(rows[0]["configuration"],seed=-1)
        with self.assertRaises(ValueError):g.synthetic(rows,SHA,specs)
    def test_historical_scope(self):
        bad=dict(kind="OBSERVATIONAL_PIT_INTERVAL_HOLDOUT",source_sha=g.hist.F1DB_SHA,status="PASS",promotion="AUTHORIZED")
        with self.assertRaises(ValueError):g.historical(bad,{},{},{},SHA)
    def test_closure_requires_ten(self):
        m=fixture();m.update(series="0.9",next_series="0.10")
        with self.assertRaises(ValueError):c.validate(m)
        for key,start in (("candidate_runs",100),("main_runs",200)):
            m[key]=[dict(id=start+i,attempt=1,path=p) for i,p in enumerate(sorted(c.STRATEGIC_REQUIRED))]
        self.assertEqual(len(c.STRATEGIC_REQUIRED),10)
        self.assertTrue(c.validate(m))
        m["main_runs"].pop()
        with self.assertRaises(ValueError):c.validate(m)
