"""Exact tiny-domain cross-check and bounded time-expanded oracle tests."""
import unittest
from itertools import product
from engineering_lab import simulation_time_expanded_oracle as a2
from engineering_lab import simulation_joint_trajectory_oracle as a1
from engineering_lab import simulation_adverse_suite as suite

def fixture(gap=100000,weather="dry",ticks=2):
    c=suite.case("time-lattice",weather,2,5000,{1:(100000,20000),
        2:(100000+gap,20000)},manual=(2,))
    p=a1.problem(c["row"],c["width"],c["offsets"])
    p["ticks"]=ticks;p["calendar"]=p["calendar"][:ticks]
    return p

class TimeExpandedOracleTests(unittest.TestCase):
    def test_tiny_full_integer_independent_product(self):
        for weather in ("dry","wet"):
            for gap,expected in ((100000,True),(5000,False)):
                p=fixture(gap,weather,1)
                # Terminal centred and settled leaves dy=0.
                a,b=p["initial"][1],p["initial"][2]
                lo,hi=a2.coupled.envelope(a[2],0,0,weather)
                fixed=a1.manual_path(p,2)
                valid=[]
                for speed in range(lo,hi+1):
                    path=(a,a1.move(a,speed,0,p["length"]))
                    if a1.verify(p,{1:path,2:fixed}):
                        valid.append(speed)
                result=a2.search(p,full_integer=True)
                self.assertEqual(bool(valid),expected)
                self.assertEqual(result["status"],"WITNESS" if expected else "LATTICE_EXHAUSTED")
                if expected:
                    self.assertIn(result["paths"][1][-1][2],valid)
                    self.assertTrue(a2.solver_replay(p,result["paths"]))

    def test_two_tick_replay_and_budget(self):
        p=fixture()
        result=a2.search(p)
        self.assertEqual(result["status"],"WITNESS")
        self.assertTrue(a2.solver_replay(p,result["paths"]))
        self.assertEqual(a2.search(p,1)["status"],"BUDGET_EXHAUSTED")
        guided=a2.search(p,guide=result["paths"])
        self.assertEqual(guided["paths"],result["paths"])
        self.assertTrue(guided["guided"])
        self.assertFalse(result["guided"])

    def test_two_auto_joint_and_permutation(self):
        c=suite.case("time-two-auto","dry",4,5000,
            {1:(100000,20000),2:(105301,20000),3:(900000,20000),4:(1500000,20000)},
            manual=(3,4))
        p=a1.problem(c["row"],c["width"],c["offsets"])
        p["ticks"]=2;p["calendar"]=p["calendar"][:2]
        r=a2.search(p)
        self.assertEqual(r["status"],"WITNESS")
        self.assertTrue(a2.solver_replay(p,r["paths"]))
        p["ids"]=tuple(reversed(p["ids"]))
        self.assertEqual(a2.search(p)["paths"],r["paths"])
