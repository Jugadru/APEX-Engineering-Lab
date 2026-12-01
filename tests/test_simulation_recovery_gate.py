"""Fail-closed aggregation contract; synthetic unit fixtures, not evidence."""
import copy
import unittest
from engineering_lab import simulation_recovery_gate as gate
from engineering_lab import simulation_adverse_suite as suite

def complete():
    return dict(strict_gate="PASS",classification="COMPLETE",status="COMPLETE",
        ticks=120,required_ticks=120,unchanged=True,reference_equal=True,max_nodes=24,
        metrics={k:0 for k in ("invariants","contacts","manual","physical","boundary","flags","replay")},
        return_evidence=[])

class RecoveryGateTests(unittest.TestCase):
    def test_strict_rejects_incomplete_or_forged_pass(self):
        a=complete()
        self.assertTrue(gate.strict_pass(a))
        for key,value in (("ticks",109),("status","COMPLETE_WITH_FIXED_MANUAL_CONTACTS"),
                          ("reference_equal",False),("unchanged",False),("max_nodes",4097),
                          ("metrics",{}),("classification","FIXED_CORRIDOR_BOUND_ATTAINED")):
            b=dict(a,**{key:value})
            self.assertFalse(gate.strict_pass(b),key)
        a["metrics"]["contacts"]=35
        self.assertFalse(gate.strict_pass(a))

    def test_blockers_and_coverage(self):
        legacy={g:dict(status="PASS",criteria={str(i):dict(status="PASS") for i in range(45)})
                for g in ("dry","wet")}
        frozen=[dict(case_id=g+"-"+str(i),group=g,index=i,**complete())
                for g in ("dry","wet") for i in range(4)]
        adverse=[dict(case_id=c["name"],name=c["name"],expectation=c["expectation"],**complete())
                 for c in suite.manifest()]
        for a in adverse:
            if a["expectation"]=="EMPTY_DOMAIN":
                a.update(status="EMPTY_DOMAIN",ticks=0,strict_gate="FAIL",
                    failure=dict(empty=[dict(id=1,cause="CAP_BELOW_MINIMUM_SPEED")]))
            elif a["expectation"]=="FIXED_MANUAL_CONTACT":
                a.update(status="FIXED_MANUAL_CONTACT",ticks=0,strict_gate="FAIL",
                    manual_evidence=[dict(pair=[2,3])])
        frozen[3].update(status="FIXED_MANUAL_CONTACT",ticks=85,strict_gate="FAIL",
                         classification="FIXED_MANUAL_CONTACT_VERIFIED")
        for a in adverse:
            if a["name"].startswith("narrow-closing-"):
                a.update(ticks=109,strict_gate="FAIL",status="NO_FEASIBLE_DISCRETE_OPTION",
                         classification="FIXED_CORRIDOR_BOUND_ATTAINED")
        report=gate.summarize(legacy,frozen,adverse)
        self.assertEqual(report["gates"]["frozen_strict"]["passed"],7)
        self.assertEqual(report["gates"]["adverse_stress"]["passed"],4)
        self.assertEqual(report["gates"]["negative_controls"]["passed"],4)
        self.assertEqual(report["gates"]["legacy"]["status"],"PASS")
        self.assertEqual(report["release_status"],"BLOCKED")
        self.assertEqual(report["promotion"],"NOT_AUTHORIZED")
        with self.assertRaises(ValueError):
            gate.summarize(legacy,frozen[:-1],adverse)
        with self.assertRaises(ValueError):
            gate.summarize(legacy,frozen,adverse[:-1])
        damaged=copy.deepcopy(legacy)
        damaged["wet"]["criteria"].pop("0")
        self.assertEqual(gate.summarize(damaged,frozen,adverse)["gates"]["legacy"]["status"],"FAIL")
