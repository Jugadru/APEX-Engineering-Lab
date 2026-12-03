"""Counterfactual isolation and terminal observation semantics."""
import unittest
from engineering_lab import simulation_nominal_suffix_diagnostic as d
from engineering_lab import simulation_nominal_joint_planner as b
from engineering_lab import racecraft_core as core

class NominalSuffixDiagnosticTests(unittest.TestCase):
    def test_probe_selection(self):
        rows=[dict(paths=None) for _ in range(10)]
        for i in (1,4,7):
            rows[i]["paths"]={}
        self.assertEqual(d.probe_indices(rows),(0,1,2,4,7,9))
        self.assertEqual(d.probe_indices([]),())

    def test_terminal_manual_increment_and_carry(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
            [core.row(1,100000,0,20000),core.row(2,700000,0,119900)])
        p=b.problem(s,{1:0,2:0},{1:17,2:999},"dry","green",frozenset((2,)))
        q={1:(20150,0),2:(120000,0)}
        fixed=b.manual_paths(p,q)
        path=b.auto_path(p,1,(0,0,0),20000)
        paths={1:path,2:fixed[2]}
        tail,nextq=d.continuation_problem(p,paths,q)
        self.assertEqual(tail["initial"],{i:a[-1] for i,a in paths.items()})
        self.assertEqual(nextq[2],(120000,0))
        self.assertEqual(p["initial"][1][4],17)
        self.assertEqual(p["initial"][2][4],999)
        self.assertEqual(tail["calendar"],p["calendar"])
