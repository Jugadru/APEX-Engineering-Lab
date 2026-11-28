import unittest
from engineering_lab import strategy_risk as r, strategy_safety_car as sc, strategy_stack as stack

class RiskTests(unittest.TestCase):
    def test_equal_cost(self):
        d=r.distribution((7,7),(1,9))
        self.assertEqual((d["mean"],d["low"],d["high"]),(70,70,70))

    def test_partial_tail(self):
        d=r.distribution((0,100),(9,1))
        self.assertEqual((d["den"],d["mean"],d["low"],d["high"],d["perfect"]),(10,100,0,500,9))
        self.assertEqual(d,r.reference_distribution((0,100),(9,1)))

    def test_asymmetric_and_permutation(self):
        v=(10,0,30,90);w=(2,7,3,1)
        d=r.distribution(v,w)
        self.assertEqual(d,r.reference_distribution(v,w))
        self.assertEqual(d,r.distribution(v[::-1],w[::-1]))
        self.assertLessEqual(d["low"],d["mean"])
        self.assertLessEqual(d["mean"],d["high"])

    def test_profiles_can_differ(self):
        # Stable plan versus volatile plan under the same equal probabilities.
        stats={"stable":r.distribution((20,20),(1,1)),
               "volatile":r.distribution((0,60),(1,1))}
        self.assertEqual(r.select(stats,"conservative"),"stable")
        self.assertEqual(r.select(stats,"balanced"),"stable")
        self.assertEqual(r.select(stats,"aggressive"),"volatile")

    def test_invalid(self):
        for v,w in (((True,),(1,)),((0,),(0,)),((-1,),(1,)),((0,1),(1,))):
            with self.assertRaises(ValueError):r.distribution(v,w)
        with self.assertRaises(ValueError):r.objective(r.distribution((0,),(1,)),"unknown")

    def test_matrix_and_balanced(self):
        s=sc.State(stack.fixture(0,(4,4),False,0,manual=(2,2)),True)
        rows,w=r.matrix(s)
        self.assertEqual((rows,w),r.matrix(s,True))
        picks=r.choose(s);base=sc.choose(s)
        self.assertEqual((picks["balanced"]["mode"],picks["balanced"]["plans"]),(base["mode"],base["plans"]))
        for p in picks.values():
            self.assertEqual(tuple(a[0] for a in p["plans"]),(2,2))

    def test_oracle_translation_invariance(self):
        rows={"a":(10,30),"b":(20,20)};w=(3,7)
        shifted={p:tuple(a+b for a,b in zip(v,(100,200))) for p,v in rows.items()}
        self.assertEqual(r.summarize(rows,w),r.summarize(shifted,w))

    def test_fixture(self):
        cfg=dict(r.spec(lambda op,v:dict(op=op,threshold=v))["config"],cases=2)
        x=r.evaluate(cfg)
        self.assertTrue(all(v==0 for v in x["metrics"].values()))
