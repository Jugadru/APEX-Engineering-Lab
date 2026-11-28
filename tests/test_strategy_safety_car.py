import unittest
from dataclasses import replace
from engineering_lab import strategy_safety_car as s, strategy_stack as stack, strategy_window as w

class SafetyCarTests(unittest.TestCase):
    def state(self,active=False,**kw):
        return s.State(stack.fixture(0,(4,4),False,0,**kw),active)

    def test_green_matches_prior(self):
        state=self.state();p=((1,"soft"),(2,"medium"));path=(False,)*4
        x=s.outcome(state,p,path,path,"opportunity")
        old=stack.result(state.team,p,path)
        for key in old:
            self.assertEqual(x[key],old[key])

    def test_observed_opportunity(self):
        state=self.state();p=((3,"soft"),(3,"soft"));wpath=(False,)*4
        x=s.outcome(state,p,wpath,(False,True,True,False),"opportunity")
        self.assertEqual(x["actual"],((1,"soft"),(1,"soft")))
        self.assertEqual(x["waits"],(0,3000))
        self.assertEqual(x["neutral_stops"],2)

    def test_manual_and_no_stop(self):
        state=self.state(True,manual=(2,None),required=(True,False))
        x=s.outcome(state,((2,"soft"),w.NONE),(False,)*4,(True,)*4,"opportunity")
        self.assertEqual(x["actual"],((2,"soft"),w.NONE))
        self.assertEqual(x["waits"],(0,0))

    def test_future_not_visible(self):
        state=self.state();p=((3,"soft"),(3,"soft"));weather=(False,)*4
        a=s.outcome(state,p,weather,(False,True,False,False),"opportunity")
        b=s.outcome(state,p,weather,(False,True,True,True),"opportunity")
        self.assertEqual(a["actions"],b["actions"])
        self.assertEqual(a["actual"],b["actual"])

    def test_weights_and_costs(self):
        for active in (False,True):
            self.assertEqual(sum(w for _,w in s.safety_paths(active)),1000**3)
        self.assertLess(s.pit_cost(True),s.pit_cost(False))
        self.assertGreater(s.lap_cost("medium",4,False,True),s.lap_cost("medium",4,False,False))

    def test_invalid_and_earliest(self):
        state=self.state(True)
        d=replace(state.team.drivers[0],earliest=2)
        state=replace(state,team=replace(state.team,drivers=(d,state.team.drivers[1])))
        p=((3,"soft"),(3,"soft"))
        x=s.outcome(state,p,(False,)*4,(True,)*4,"opportunity")
        self.assertEqual(x["actual"][0],(2,"soft"))
        with self.assertRaises(ValueError):s.outcome(state,p,(False,)*4,(False,)*4,"opportunity")
        with self.assertRaises(ValueError):s.outcome(state,p,(False,)*4,(True,)*4,"vsc")

    def test_reference_and_optimum(self):
        state=self.state(True,manual=(2,2))
        scores,den=s.search(state);refs,rden=s.search(state,True)
        self.assertEqual((scores,den),(refs,rden))
        self.assertGreaterEqual(s.choose(state)["expected_gain_ms"],0)

    def test_fixture(self):
        cfg=dict(s.spec(lambda op,v:dict(op=op,threshold=v))["config"],cases=2)
        x=s.evaluate(cfg)
        self.assertTrue(all(v==0 for v in x["metrics"].values()))
