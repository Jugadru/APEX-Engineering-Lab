"""Neutralization scope: original caps, crossings and actual negative controls."""
import unittest
from engineering_lab import simulation_nominal_joint_neutralization as n
from engineering_lab import simulation_nominal_joint_prefix as p
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_adverse_suite as suite

class NominalNeutralizationTests(unittest.TestCase):
    def test_neutralization_scope_and_caps(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,3000,19000),core.row(2,700000,0,19000)])
        z={1:0,2:0};q={1:(19150,0),2:(19000,0)}
        manual=frozenset((2,))
        for flag in ("yellow","safety_car"):
            c=n.Controller()
            self.assertTrue(c.eligible(s,flag))
            self.assertFalse(p.Controller().eligible(s,flag))
            prob,_=c.forecast_problem(s,z,z,"dry",flag,manual,q)
            paths,detail=c.choose_paths(prob,q,None)
            self.assertIsNotNone(paths)
            self.assertTrue(b.verify(prob,paths,q))
            self.assertTrue(b.terminal_settled(paths[1],p.TERMINAL_RESERVE))
            self.assertTrue(all(a[2]<=n.pred.CAPS[flag] for a in paths[1][1:]))
            self.assertEqual(paths[2][1][2:4],q[2])
            narrow=core.Snapshot.from_rows(0,1000000,3000,
                [core.row(1,100000,0,19000),core.row(2,700000,0,19000)])
            self.assertFalse(c.eligible(narrow,flag))

    def test_negative_actual_controls_not_waived(self):
        for c in suite.manifest():
            if not c["name"].startswith(("sudden-cap-","fixed-manual-")):
                continue
            a=next(p.stream(c["row"],c["width"],c["offsets"]))
            got=next(n.stream(c["row"],c["width"],c["offsets"]))
            for key in ("status","snapshot","steps","remainders","metrics","fixed_pairs"):
                self.assertEqual(got[key],a[key])
            self.assertEqual(got["status"],c["expectation"])
