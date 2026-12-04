"""B1.8 delayed histories, exact prefix boundaries, closed-loop parity."""
import unittest
from engineering_lab import simulation_nominal_joint_delayed as d
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import simulation_early_return as historical
from engineering_lab import racecraft_core as core

class DelayedScreenTests(unittest.TestCase):
    def test_delayed_manual_command_and_first_action(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
        z={1:0,2:0};q={1:(20150,0),2:(20300,0)}
        p=b.problem(s,z,z,"dry","green",frozenset((2,)))
        h={"dwell":16,"dv":{2:0}}
        self.assertIn(h,d.histories(s,q,p["manual"]))
        self.assertEqual(d.manual_request(p,q,h,2,0,p["initial"][2]),20300)
        self.assertEqual(d.manual_request(p,q,h,2,15,(0,0,24000,0,0)),24300)
        self.assertEqual(d.manual_request(p,q,h,2,16,(0,0,24000,0,0)),24000)

    def test_manual_prefix_and_isolation(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,500000,0,20000),core.row(2,100000,0,30000),
             core.row(3,150000,0,20000)])
        z={i:0 for i in (1,2,3)};q={1:(20150,0),2:(30000,0),3:(20000,0)}
        p=b.problem(s,z,z,"dry","green",frozenset((2,3)))
        h=dict(dwell=1,dv={2:0,3:0})
        n,hit=d.common_horizon(p,q,h)
        self.assertEqual(n,hit["tick"])
        self.assertEqual(hit["pair"],[2,3])
        self.assertLess(n,p["ticks"])
        self.assertFalse(historical.longitudinally_isolated(s,2))
        far=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,500,20000),core.row(2,700000,0,20000)])
        self.assertTrue(historical.longitudinally_isolated(far,1))
        wrap=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,1000,500,20000),core.row(2,995000,0,20000)])
        self.assertFalse(historical.longitudinally_isolated(wrap,1))

    def test_same_policy_same_observation(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
        z={1:0,2:0};q={1:(20150,0),2:(20000,0)}
        manual=frozenset((2,));p=b.problem(s,z,z,"dry","green",manual)
        c=d.Controller();c.observe_remainders(0,z);c.last_tick=0
        first=c.ordinary(s,z,"dry","green",q,manual)
        h=dict(dwell=1,dv={2:300})
        args=(p,q,h,s,z,z,first,5)
        a=d.rollout(d.seed(c,None,s,"dry","green",manual),*args)
        other=d.rollout(d.seed(c,None,s,"dry","green",manual),*args)
        self.assertEqual(a,other)
        self.assertEqual(a["status"],"COMPLETE")
        self.assertEqual(c.ordinary.last_tick,0)
