import unittest
from engineering_lab import strategy_historical_validation as v

class ValidationTests(unittest.TestCase):
    def row(self,age=1,y=0,team="x",track=("a","RACE",5000,12),ordinal=1):
        return ("d",team,track,age,age,ordinal,y)
    def test_prior_and_fallback(self):
        m=v.fit([self.row(y=0),self.row(y=1)])
        self.assertEqual(v.predict(m,self.row()),(.5,.5,.5,.5))
        self.assertEqual(v.predict(m,self.row(99,team="unknown")),(.5,.5,.5,.5))
    def test_no_label_feature(self):
        m=v.fit([self.row(y=0),self.row(y=1),self.row(2,y=1)])
        self.assertEqual(v.predict(m,self.row(y=0)),v.predict(m,self.row(y=1)))
        self.assertEqual(v.features(self.row(y=0)),v.features(self.row(y=1)))
    def test_bounds_and_fingerprint(self):
        rows=[self.row(y=0),self.row(4,y=1)]
        m=v.fit(rows);before=v.fingerprint(m)
        self.assertEqual(before,v.fingerprint(v.fit(reversed(rows))))
        self.assertTrue(all(0<p<1 for p in v.predict(m,self.row())))
        v.summarize(rows,m)
        self.assertEqual(before,v.fingerprint(m))
    def test_losses(self):
        b,ll=v.loss(.5,1)
        self.assertEqual(b,.25);self.assertAlmostEqual(ll,.6931471805599453)
        self.assertEqual(v.loss(.5,0),(b,ll))
    def test_calibration(self):
        rows=[self.row(y=0),self.row(y=1)]
        out=v.summarize(rows,v.fit(rows))
        self.assertEqual(out["M0"]["ece"],0)
        self.assertEqual(sum(x["n"] for x in out["M0"]["reliability"]),2)
        self.assertEqual(out["M0"]["brier"],.25)
    def test_selection_chronology(self):
        train={i:[self.row(y=i%2)] for i in range(1,21)}
        a=v.select(train)
        self.assertEqual(a,v.select(dict(reversed(list(train.items())))))
        self.assertEqual(a[2][0]["training_rounds"],[1,2,3,4,5])
        self.assertTrue(all(max(r["training_rounds"])<r["round"] for r in a[2]))
    def test_bootstrap_constant_gain(self):
        metrics={"M1":{"brier":.1,"log_loss":.2},"M2":{"brier":.09,"log_loss":.18}}
        a=v.bootstrap([{"observations":10,"metrics":metrics}]*3,"M2")
        self.assertAlmostEqual(a["brier"][0],.01)
        self.assertEqual(a,v.bootstrap([{"observations":10,"metrics":metrics}]*3,"M2"))
    def test_gate_negative(self):
        m={k:{"brier":.1,"log_loss":.2,"ece":.01} for k in v.MODELS}
        rounds=[{"metrics":m}]
        tests,status=v.gate(m,"M2",{"brier":[0,0],"log_loss":[0,0]},rounds,{})
        self.assertEqual(status,"INCONCLUSIVE");self.assertFalse(tests["beats_M1_brier"])
    def test_gate_positive(self):
        m={k:{"brier":.1,"log_loss":.2,"ece":.01} for k in v.MODELS}
        m["M2"]={"brier":.09,"log_loss":.18,"ece":.01}
        tests,status=v.gate(m,"M2",{"brier":[.001,.02],"log_loss":[.001,.04]},[{"metrics":m}],{})
        self.assertEqual(status,"PASS");self.assertTrue(all(tests.values()))
        self.assertEqual(v.gate(m,"M2",{"brier":[.001,.02],"log_loss":[.001,.04]},[{"metrics":m}],{"excluded_pits":1})[1],"INCONCLUSIVE")
    def test_complete_reserved_and_replay(self):
        rows=[self.row(y=0),self.row(4,y=1)]
        model=v.fit(rows);test={i:rows for i in range(1,20)}
        a=v.evaluate(model,"M2",test,{})
        self.assertEqual(a,v.evaluate(model,"M2",test,{}))
        self.assertEqual(a["observations"],38)
        self.assertEqual(a["promotion"],"NOT_AUTHORIZED")
        with self.assertRaises(ValueError):v.evaluate(model,"M2",{1:rows},{})
