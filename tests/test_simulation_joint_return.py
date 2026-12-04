"""Joint rollout Pareto gate and causal simulation controls."""
import unittest
from engineering_lab import simulation_joint_return as joint
from engineering_lab import simulation_cooperative_gap as baseline
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import racecraft_core as core
from engineering_lab import registry as reg

class JointReturnTests(unittest.TestCase):
    def test_pareto_rejects_transfer_and_failure(self):
        a=dict(status="COMPLETE",costs={1:(100,10,10),4:(1000,100,100)})
        b=dict(status="COMPLETE",costs={1:(200,20,20),4:(0,0,0)})
        self.assertFalse(joint.compare_forecasts(a,b)["admissible"])
        self.assertEqual(joint.compare_forecasts(a,b)["worse"],[1])
        b["costs"][1]=a["costs"][1]
        self.assertTrue(joint.compare_forecasts(a,b)["improved"])
        b["status"]="NO_FEASIBLE_DISCRETE_OPTION"
        self.assertFalse(joint.compare_forecasts(a,b)["admissible"])

    def test_manual_forecast_preserves_current_observation(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,0,20000),core.row(2,700000,0,25000)])
        self.assertEqual(joint.future_proposals(s,{2},"dry","constant")[2],(25000,0))
        self.assertEqual(joint.future_proposals(s,{2},"dry","full_throttle")[2],(25300,0))
        self.assertEqual(joint.future_proposals(s,{2},"wet","constant")[1],(20105,0))

    def test_non_green_and_remainder_hook(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,3000,20000),core.row(2,700000,0,20000)])
        c=joint.Controller()
        c.observe_remainders(0,{1:999,2:101})
        args=(s,{1:0,2:0},"dry","yellow",{1:(20150,0),2:(20000,0)},frozenset((2,)))
        self.assertEqual(c(*args),baseline.Controller()(*args))
        self.assertEqual(c.evidence()[0]["joint_decision"]["status"],"BASELINE")

    def test_isolated_joint_rollout(self):
        c=suite.case("joint-isolated","dry",4,5000,
            {1:(100000,20000),2:(900000,20000),3:(1500000,20000),4:(2200000,20000)},
            manual=(2,3,4),offsets={1:500},return_ids=(1,))
        row=c["row"];digest=reg.digest(row)
        result=joint.evaluate(row,5000,c["offsets"])
        self.assertEqual(result["status"],"COMPLETE")
        self.assertFalse(any(result["metrics"].values()))
        self.assertEqual(result["trace_sha256"],result["reference_sha256"])
        self.assertEqual(reg.digest(row),digest)
        self.assertEqual(result["last"]["snapshot"]["cars"][0]["lateral_mm"],0)
