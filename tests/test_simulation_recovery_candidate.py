"""REV9.2.4 — freeze research baseline and expose failure evidence."""
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_joint_diagnostics as diag
from engineering_lab import simulation_recovery_candidate as candidate
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

class RecoveryCandidateTests(unittest.TestCase):
    def test_empty_domain_certificate(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[core.row(1,100000,0,25000)])
        args=(s,{1:0},{1:0},{1:(20000,0)},(),"dry","safety_car")
        out=ep.advance(*args,solver="sparse")
        self.assertEqual(out["status"],"EMPTY_DOMAIN")
        evidence=diag.inspect(*args,out)
        self.assertEqual(evidence["empty"][0]["cause"],"CAP_BELOW_MINIMUM_SPEED")
        self.assertTrue(all(a["min_speed"]>20000 for a in evidence["empty"][0]["lateral_candidates"]))
        self.assertEqual(out["snapshot"],s)

    def test_fixed_pair_certificate(self):
        s=core.Snapshot.from_rows(0,1000000,5000,
              [core.row(1,100000,0,25000),core.row(2,105301,0,20000)])
        args=(s,{1:0,2:0},{1:0,2:0},{1:(25000,0),2:(20000,0)},(1,2),"dry","green")
        out=ep.advance(*args,solver="sparse")
        self.assertEqual(out["status"],"FIXED_MANUAL_CONTACT")
        evidence=diag.inspect(*args,out)
        self.assertEqual(evidence["fixed_pairs"],[[1,2]])
        self.assertEqual(evidence["blocked_pairs"],[dict(pair=[1,2],combinations=1,
                                                         contacts=1,crossings=0,manual=[1,2])])

    def test_independent_complete(self):
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                result=candidate.evaluate(row,3500,maneuver_policy)
                base=ep.evaluate(row,3500,maneuver_policy,solver="sparse",audit="integer")
                self.assertEqual(result,base)
                self.assertEqual(result["status"],"COMPLETE")
                self.assertEqual(result["ticks"],120)
                self.assertFalse(any(result["metrics"].values()))

    def test_frozen_diagnostics_and_equivalence(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                result=candidate.evaluate(row)
                base=ep.evaluate(row,solver="sparse",audit="integer")
                for k in ("status","ticks","metrics","max_nodes","pair_checks"):
                    self.assertEqual(result[k],base[k])
                self.assertEqual(result["trace_sha256"],result["reference_sha256"])
                self.assertFalse(any(result["metrics"].values()))
                self.assertEqual({k:v for k,v in result["last"].items() if k!="failure"},base["last"])
                failure=result["last"].get("failure")
                if result["status"]!="COMPLETE":
                    self.assertIsNotNone(failure)
                    self.assertEqual(failure["status"],result["status"])
                    self.assertEqual(failure["scope"],"CURRENT_DISCRETE_TICK_ONLY")
                report.append(dict(group=group,index=row["index"],status=result["status"],
                     ticks=result["ticks"],declared_ticks=row["scenario"]["ticks"],
                     nodes=result["max_nodes"],failure=failure))
        self.assertEqual(len(report),8)
        print("RECOVERY_CANDIDATE_FAILURES "+json.dumps(report,sort_keys=True),flush=True)
