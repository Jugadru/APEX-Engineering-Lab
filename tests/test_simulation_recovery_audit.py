"""Consolidated strict/diagnostic recovery evidence, no waived gates."""
import json
import unittest
from engineering_lab import simulation_recovery_audit as audit
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_narrow_corridor as narrow
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT

class RecoveryAuditTests(unittest.TestCase):
    def check_common(self,a):
        self.assertTrue(a["unchanged"])
        self.assertTrue(a["reference_equal"])
        self.assertFalse(any(a["metrics"].values()))
        self.assertLessEqual(a["max_nodes"],4096)
        self.assertEqual(a["promotion"],"NOT_AUTHORIZED")

    def test_frozen_integrated_audit(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                a=audit.inspect(row,diagnostic=True)
                self.check_common(a)
                d=a["diagnostic"]
                self.assertEqual(d["ticks"],120)
                self.assertTrue(d["reference_equal"])
                self.assertFalse(any(v for k,v in d["metrics"].items()
                                    if k not in ("contacts","fixed_manual_contacts")))
                self.assertEqual(d["metrics"]["contacts"],d["metrics"]["fixed_manual_contacts"])
                report.append(dict(group=group,index=row["index"],**a))
        print("RECOVERY_INTEGRATED_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
        self.assertEqual(len(report),8)
        self.assertEqual(sum(a["strict_gate"]=="PASS" for a in report),7)
        failed=[a for a in report if a["strict_gate"]=="FAIL"]
        self.assertEqual([(a["group"],a["index"],a["classification"],a["ticks"]) for a in failed],
                         [("dry",3,"FIXED_MANUAL_CONTACT_VERIFIED",85)])
        self.assertEqual(failed[0]["manual_evidence"][0]["pair"],[1,3])
        self.assertEqual(failed[0]["diagnostic"]["metrics"]["fixed_manual_contacts"],35)

    def test_adverse_integrated_audit(self):
        report=[]
        for c in suite.manifest():
            cert=None
            if c["name"].startswith("narrow-closing-"):
                cert=narrow.fixed_corridor_certificate(c["row"],c["width"],1,2,3,c["offsets"])
            a=audit.inspect(c["row"],c["width"],c["offsets"],cert)
            self.check_common(a)
            report.append(dict(name=c["name"],expectation=c["expectation"],**a))
        print("RECOVERY_INTEGRATED_ADVERSE "+json.dumps(report,sort_keys=True),flush=True)
        self.assertEqual(len(report),12)
        for a in report:
            if a["name"].startswith("narrow-closing-"):
                self.assertEqual(a["classification"],"FIXED_CORRIDOR_BOUND_ATTAINED")
                self.assertEqual(a["ticks"],109)
                self.assertEqual(a["strict_gate"],"FAIL")
            elif a["expectation"] in ("EMPTY_DOMAIN","FIXED_MANUAL_CONTACT"):
                self.assertEqual(a["status"],a["expectation"])
                self.assertEqual(a["ticks"],0)
                self.assertEqual(a["strict_gate"],"FAIL")
            else:
                self.assertEqual(a["strict_gate"],"PASS",a)
        stress=[a for a in report if a["expectation"]=="INVESTIGATE"]
        print("RECOVERY_STRICT_STRESS_GATE "+json.dumps(dict(
            status="PASS" if all(a["strict_gate"]=="PASS" for a in stress) else "FAIL",
            completed=sum(a["strict_gate"]=="PASS" for a in stress),
            required=len(stress),promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
