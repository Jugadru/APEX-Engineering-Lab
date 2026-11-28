import unittest
from engineering_lab import strategy_historical_refinement as r, strategy_historical as h

class RefinementTests(unittest.TestCase):
    def rows(self,a=10,b=20):
        return (("a","x",1,a,24000),("b","y",1,b,24000))

    def test_mixture_mass(self):
        model=r.fit({1:self.rows()},4)
        self.assertEqual(r.distribution(model,"x",1,8),((10,10),(20,8)))
        self.assertEqual(r.distribution(model,"x",1,0),((10,2),))
        self.assertEqual(r.distribution(model,"x",1,None),((10,1),(20,1)))

    def test_fallback(self):
        model=r.fit({1:self.rows()},4)
        for strength in r.STRENGTHS:
            self.assertEqual(r.prediction(model,"unknown",2,strength),(20,30,40))

    def test_quantile_boundary(self):
        d=((10,1),(20,1))
        self.assertEqual(tuple(r.quantile_x2(d,p) for p in (10,50,90)),(20,30,40))
        self.assertEqual(r.quantile_x2(((5,9),(20,1)),90),10)
        with self.assertRaises(ValueError):r.quantile_x2(((5,0),),50)

    def test_interval_score(self):
        self.assertEqual(r.measures((10,20,30),20),(0,1,20,20))
        self.assertEqual(r.measures((10,20,30),40),(20,0,20,120))
        self.assertEqual(r.measures((10,20,30),0),(20,0,20,120))

    def test_nested_chronology(self):
        rounds={i:self.rows(i,i+10) for i in range(1,21)}
        before=r.select(rounds,8);model=r.fit(rounds,8)
        changed=dict(rounds)
        for i in (4,8,9,12,20):changed[i]=self.rows(90,99)
        self.assertEqual(before,r.select(changed,8))
        self.assertEqual(model,r.fit(changed,8))
        self.assertEqual(before[1],(2,3,5,6,7))

    def test_tie_favors_pooled(self):
        rounds={i:self.rows(10,10) for i in range(1,8)}
        self.assertIsNone(r.select(rounds,8)[0])

    def test_specialization_can_help(self):
        rounds={i:self.rows(10,30) for i in range(1,8)}
        best,_,_,errors=r.select(rounds,8)
        self.assertIsNotNone(best)
        self.assertLess(min(errors[1:]),errors[0])

    def test_benchmark_reconciliation(self):
        rounds={i:self.rows(i,i+10) for i in range(1,21)}
        x=r.benchmark(rounds);old=h.benchmark(rounds)
        self.assertEqual(x,r.benchmark(rounds))
        self.assertEqual(x["metrics"]["pooled"]["mae_laps"],old["baseline_mae_laps"])
        self.assertEqual(x["metrics"]["team"]["mae_laps"],old["team_mae_laps"])
        self.assertEqual(x["fresh_holdout"],"NOT_RUN")
        self.assertEqual(x["promotion"],"NOT_AUTHORIZED")
