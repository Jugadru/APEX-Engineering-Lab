"""Conditional screening rejects unresolved branches and verifies common actions."""
import unittest
from unittest.mock import patch
from engineering_lab import simulation_nominal_joint_recourse as c
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import racecraft_core as core

def fixture():
    s=core.Snapshot.from_rows(0,1000000,5000,
        [core.row(1,100000,0,20000),core.row(2,700000,0,20000)])
    z={1:0,2:0};manual=frozenset((2,));q={1:(20150,0),2:(20000,0)}
    p=b.problem(s,z,z,"dry","green",manual)
    paths={1:b.auto_path(p,1,(0,0,0),20000),**b.manual_paths(p,q)}
    ordinary=b.baseline.Controller()
    first=ordinary(s,z,"dry","green",q,manual)
    args=dict(snapshot=s,steps=z,rem=z,weather="dry",flag="green",
        manual=manual,proposals=q,ordinary=ordinary,first=first)
    return args,paths

class RecourseTests(unittest.TestCase):
    def test_common_first_action_and_exact_observation(self):
        args,paths=fixture()
        alt,detail=c.repair(args,paths,{2:300})
        self.assertIsNotNone(alt)
        self.assertEqual(c.action_at(alt,0),c.action_at(paths,0))
        a=c.audit.rollout(**args,paths=alt,hypothesis={2:300})
        self.assertEqual(a["status"],"COMPLETE")
        self.assertEqual(a["used_suffix"],c.audit.HORIZON)
        self.assertTrue(c.matching(alt,0,args["snapshot"],args["steps"],
            args["rem"],args["proposals"],args["manual"]))
        q=dict(args["proposals"]);q[2]=(20300,0)
        self.assertFalse(c.matching(alt,0,args["snapshot"],args["steps"],
            args["rem"],q,args["manual"]))

    def test_unresolved_branches_never_pass(self):
        args,paths=fixture()
        bad=dict(status="NO_FEASIBLE_DISCRETE_OPTION",costs={1:(0,0,0)},
            ticks=2,fixed_pairs=[])
        with patch.object(c.audit,"rollout",return_value=bad):
            ok,alts,report=c.screen(args,paths,paths,repair_limit=0)
        self.assertFalse(ok)
        self.assertEqual(alts,())
        self.assertLess(report["branches"],report["required"])
        self.assertEqual(report["outcomes"],{"BOTH_INCOMPLETE":1})

    def test_all_hypotheses_required(self):
        args,paths=fixture()
        ok,alts,report=c.screen(args,paths,paths)
        self.assertTrue(ok)
        self.assertEqual(report["branches"],report["required"])
        self.assertEqual(report["required"],3)
        self.assertEqual(report["outcomes"],{"EQUAL_COST":3})
        self.assertFalse(c.admissible_comparison("CANDIDATE_COST_REGRESSION"))
        self.assertFalse(c.admissible_comparison("BOTH_INCOMPLETE"))
