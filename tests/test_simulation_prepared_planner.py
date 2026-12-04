"""Prepared planner differential contract; no timing threshold."""
import random
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_persistent_maneuver as pm

class PreparedPlannerTests(unittest.TestCase):
    def test_cached_uncached_plans_equal(self):
        rng=random.Random(9293)
        for weather in ("dry","wet"):
            for _ in range(100):
                x=rng.randrange(1000000)
                a=core.row(1,x,rng.choice((-3000,3000)),rng.randrange(10000,40001))
                b=core.row(2,(x+rng.randint(-50000,50000))%1000000,
                           rng.choice((-3000,0,3000)),rng.randrange(10000,40001))
                snap=core.Snapshot.from_rows(0,1000000,5000,[a,b])
                steps={1:0,2:rng.randint(-20,20)}
                desired={1:(a["speed_mm_s"],0),2:(b["speed_mm_s"]+100,0)}
                reservations={}
                if rng.randrange(2):
                    path=pm.trajectory(snap.car(2),steps[2],b["speed_mm_s"],weather,0,3800)
                    if path is not None:
                        reservations[2]=path
                for target in (a["speed_mm_s"],max(0,a["speed_mm_s"]-8000),a["speed_mm_s"]+8000):
                    args=(snap,steps,desired,frozenset(),1,weather,target,reservations,True)
                    self.assertEqual(pm.plan(*args,prepared=False),pm.plan(*args))
