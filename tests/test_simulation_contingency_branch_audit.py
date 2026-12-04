"""Branch independence, exact first manual action, honest incomplete comparisons."""
import unittest
from engineering_lab import simulation_contingency_branch_audit as d
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import racecraft_core as core

class ContingencyBranchTests(unittest.TestCase):
    def test_independent_manual_branches(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,400000,0,20000),
             core.row(3,700000,0,20000)])
        q={1:(20150,0),2:(20100,0),3:(19900,0)}
        hs=d.hypotheses(s,q,frozenset((2,3)))
        self.assertEqual(len(hs),16)
        self.assertIn({2:300,3:-500},hs)
        self.assertIn({2:100,3:-100},hs)

    def test_manual_mismatch_releases_suffix(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
        z={1:0,2:0};manual=frozenset((2,));q={1:(20150,0),2:(20000,0)}
        p=b.problem(s,z,z,"dry","green",manual)
        paths={1:b.auto_path(p,1,(0,0,0),20000),**b.manual_paths(p,q)}
        ordinary=b.baseline.Controller()
        first=ordinary(s,z,"dry","green",q,manual)
        args=dict(snapshot=s,steps=z,rem=z,weather="dry",flag="green",manual=manual,
            proposals=q,ordinary=ordinary,first=first,paths=paths,horizon=3)
        a=d.rollout(**args,hypothesis={2:0})
        c=d.rollout(**args,hypothesis={2:300})
        self.assertEqual(a["status"],"COMPLETE")
        self.assertEqual(c["status"],"COMPLETE")
        self.assertEqual(a["used_suffix"],3)
        self.assertEqual(c["used_suffix"],1)
        self.assertEqual(c["lost_suffix"],1)
        self.assertEqual(ordinary.last_tick,0)

    def test_incomplete_not_scored_as_improvement(self):
        a=dict(status="COMPLETE",costs={1:(1,1,1)})
        b=dict(status="EMPTY_DOMAIN",costs={1:(0,0,0)})
        self.assertEqual(d.compare(a,b),"CANDIDATE_INCOMPLETE")
        self.assertEqual(d.compare(b,b),"BOTH_INCOMPLETE")
        self.assertEqual(d.compare(a,a),"EQUAL_COST")
