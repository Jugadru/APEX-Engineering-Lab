"""B1.3 nominal prefix bounds, reserve and exact manual authority."""
import unittest
from engineering_lab import simulation_nominal_joint_prefix as v
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import simulation_joint_trajectory_oracle as geom
from engineering_lab import racecraft_core as core

def problem(gap):
    s=core.Snapshot.from_rows(0,1000000,5000,
        [core.row(1,500000,3000,20000),core.row(2,100000,0,30000),
         core.row(3,100000+gap,0,20000)])
    z={i:0 for i in (1,2,3)}
    p=b.problem(s,z,z,"dry","green",frozenset((2,3)))
    p=dict(p,ticks=v.MAX_HORIZON,calendar=(("dry","green"),)*v.MAX_HORIZON)
    return p,{1:(20150,0),2:(30000,0),3:(20000,0)}

class NominalPrefixTests(unittest.TestCase):
    def test_manual_conflict_prefix_and_exact_boundary(self):
        p,q=problem(50000)
        short,e=v.forecast_prefix(p,q)
        self.assertIsNotNone(short)
        self.assertLess(short["ticks"],p["ticks"])
        self.assertEqual(short["ticks"],e["forecast_limit"]["tick"])
        self.assertEqual(e["forecast_limit"]["pair"],[2,3])
        fixed=b.manual_paths(short,q)
        self.assertIsNone(geom.pair_conflict(short,2,fixed[2],3,fixed[3],reference=True))
        longer=dict(short,ticks=short["ticks"]+1,calendar=p["calendar"][:short["ticks"]+1])
        fixed=b.manual_paths(longer,q)
        self.assertIsNotNone(geom.pair_conflict(longer,2,fixed[2],3,fixed[3],reference=True))
        self.assertEqual(p["ticks"],v.MAX_HORIZON)

    def test_near_conflict_is_not_a_plan(self):
        p,q=problem(6000)
        short,e=v.forecast_prefix(p,q)
        self.assertIsNone(short)
        self.assertEqual(e["reason"],"NOMINAL_MANUAL_CONFLICT_TOO_NEAR")

    def test_reserve_and_variable_suffix_length(self):
        p,q=problem(200000)
        short,e=v.forecast_prefix(p,q)
        self.assertEqual(short["ticks"],v.MAX_HORIZON)
        paths,detail=b.build_plan(short,q,None,terminal_reserve=v.TERMINAL_RESERVE)
        self.assertIsNotNone(paths)
        self.assertTrue(b.verify(short,paths,q))
        self.assertTrue(b.terminal_settled(paths[1],v.TERMINAL_RESERVE))
        self.assertEqual(paths[2][1][2:4],q[2])
        c=v.Controller();c.paths=paths
        self.assertEqual(c.plan_length(),v.MAX_HORIZON)
        self.assertFalse(b.terminal_settled(((0,1,0,0,0),(0,0,0,0,0)),1))
