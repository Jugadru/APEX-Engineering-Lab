"""B1.5 finite schedules, settled-time objective, physical certificates."""
import unittest
from engineering_lab import simulation_nominal_joint_early_settle as n
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import simulation_nominal_joint_neutralization as old
from engineering_lab import simulation_nominal_joint_prefix as prefix
from engineering_lab import racecraft_core as core

class EarlySettleTests(unittest.TestCase):
    def test_last_unsettled_state(self):
        a=(0,0,20000,0,0);x=(0,5,20000,-5,0)
        z=(0,0,20000,-5,0)
        self.assertEqual(n.settled_tick((a,x,z,a,a)),3)
        self.assertEqual(n.settled_tick((a,a)),0)
        self.assertEqual(n.settled_tick((a,x)),2)
        p={"ids":(1,2),"manual":frozenset()}
        early={1:(x,a,a,a),2:(a,a,a,a)}
        late={1:(x,x,a,a),2:(a,a,a,a)}
        self.assertTrue(n.dominates(p,early,late))
        self.assertFalse(n.dominates(p,late,early))
        self.assertFalse(n.dominates(p,early,early))

    def test_schedule_scope_and_witness(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,3000,19000),core.row(2,700000,0,19000)])
        z={1:0,2:0};q={1:(19150,0),2:(19000,0)};manual=frozenset((2,))
        c=n.Controller()
        p,_=c.forecast_problem(s,z,z,"wet","yellow",manual,q)
        schedules=tuple(n.schedules(p,1))
        self.assertLessEqual(len(schedules),n.MAX_SCHEDULES)
        self.assertEqual(len(schedules),len(set(schedules)))
        paths,detail=c.choose_paths(p,q,None)
        self.assertIsNotNone(paths)
        self.assertTrue(b.verify(p,paths,q))
        self.assertTrue(b.terminal_settled(paths[1],prefix.TERMINAL_RESERVE))
        self.assertEqual(paths[2][1][2:4],q[2])
        original,_=old.Controller().choose_paths(p,q,None)
        self.assertTrue(paths==original or n.dominates(p,paths,original))
        self.assertTrue(detail["early_settle_attempt"])
