"""Regression gate must never reward early episode termination."""
import unittest
from engineering_lab import simulation_early_return_failure as diag
from engineering_lab import racecraft_core as core

def row(name,old_ticks=120,new_ticks=120,old_mm=3000,new_mm=0):
    return dict(name=name,old_ticks=old_ticks,new_ticks=new_ticks,
        old_status="COMPLETE",new_status="COMPLETE" if new_ticks==120 else "NO_FEASIBLE_DISCRETE_OPTION",
        old_metrics={"contacts":0},new_metrics={"contacts":0},unchanged=True,replay_equal=True,
        old_mm=old_mm,new_mm=new_mm,old_held=[[1,old_mm,0]] if old_mm else [],
        new_held=[[1,new_mm,0]] if new_mm else [])

class EarlyReturnFailureTests(unittest.TestCase):
    def test_truncated_episode_cannot_improve(self):
        report=diag.comparative_gate([row("complete"),row("stopped",new_ticks=65,new_mm=1)])
        self.assertEqual(report["improvement"],"FAIL")
        self.assertEqual(report["full_return"],"FAIL")
        self.assertEqual(report["noncomparable"],["stopped"])
        self.assertEqual(report["regressed"],["stopped"])
        self.assertEqual(report["compared"],1)
        self.assertEqual(report["old_mm"],3000)
        self.assertEqual(report["new_mm"],0)
        self.assertEqual(diag.comparative_gate([row("complete")])["improvement"],"PASS")

    def test_pair_probe_safe_and_immutable_collision(self):
        for x,expected in ((200000,"PAIR_WITNESS"),(100000,"PAIR_DOMAIN_EXHAUSTED")):
            s=core.Snapshot.from_rows(0,1000000,5000,[
                core.row(1,100000,0,20000),core.row(2,x,0,20000)])
            got=diag.pair_probe(s,{1:0,2:0},{1:0,2:0},
                {1:(20000,0),2:(20000,0)},frozenset((1,2)),"dry","green",(1,2))
            self.assertEqual(got["status"],expected)
            self.assertEqual(got["examined"],1)
