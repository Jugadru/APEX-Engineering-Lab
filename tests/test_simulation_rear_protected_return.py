"""Contingency shield tests; strict comparison against prior safe baseline."""
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_cooperative_gap as old
from engineering_lab import simulation_rear_protected_return as shield
from engineering_lab import simulation_early_return_failure as gate
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated, held

class RearProtectedReturnTests(unittest.TestCase):
    def test_rear_veto_mirror_wrap_and_clear(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                for x in (100000,1000):
                    length=1000000
                    for relative,expected in ((-35000,True),(35000,False),(-400000,False)):
                        s=core.Snapshot.from_rows(0,length,5000,[
                            core.row(1,x,sign*3000,22000),
                            core.row(2,(x+relative)%length,0,30000)])
                        path=pm.trajectory(s.car(1),0,22000,weather,0,3800)
                        self.assertIsNotNone(path)
                        got=shield.rear_veto(s,{1:(22000,0),2:(30000,0)},frozenset((2,)),1,path)
                        self.assertEqual(got is not None,expected,(weather,sign,x,relative,got))
                        self.assertIsNone(shield.rear_veto(s,{1:(22000,0),2:(30000,0)},frozenset(),1,path))
                        self.assertGreater(shield.escape_ticks(3800),0)

    def test_isolated_mirrors_and_manual_authority(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                c=isolated(weather,sign)
                b=shield.evaluate(c["row"],5000,c["offsets"])
                self.assertEqual(b["status"],"COMPLETE",b["last"])
                self.assertFalse(any(b["metrics"].values()),b)
                self.assertEqual(b["trace_sha256"],b["reference_sha256"])
                self.assertEqual(held(b),[],b["last"])
                s=core.Snapshot.from_rows(0,1000000,5000,[
                    core.row(1,100000,sign*500,20000),core.row(2,700000,0,20000)])
                steps={1:sign*10,2:0};desired={1:(20000,0),2:(20000,0)}
                controller=shield.Controller()
                out=controller(s,steps,weather,"green",desired,frozenset((2,)))
                self.assertEqual(out[2],desired[2])
                self.assertTrue(controller.evidence()[0]["early_shield_active"])
                for flag in ("yellow","safety_car"):
                    self.assertEqual(shield.Controller()(s,steps,weather,flag,desired,frozenset((2,))),
                                     old.Controller()(s,steps,weather,flag,desired,frozenset((2,))))

    def test_original_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        cases=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                cases.append((group+"-"+str(row["index"]),row,5000,{},"record"))
        for c in suite.manifest():
            cases.append((c["name"],c["row"],c["width"],c["offsets"],"strict"))
        report=[]
        for name,row,width,offsets,mode in cases:
            digest=reg.digest(row)
            a=old.evaluate(row,width,offsets,manual_contact_mode=mode)
            b=shield.evaluate(row,width,offsets,manual_contact_mode=mode)
            oh,nh=held(a),held(b)
            report.append(dict(name=name,old_ticks=a["ticks"],new_ticks=b["ticks"],
                old_status=a["status"],new_status=b["status"],
                old_metrics=a["metrics"],new_metrics=b["metrics"],
                replay_equal=b["trace_sha256"]==b["reference_sha256"],
                unchanged=reg.digest(row)==digest,old_held=oh,new_held=nh,
                old_mm=sum(abs(x[1]) for x in oh),new_mm=sum(abs(x[1]) for x in nh),
                failure=b["last"].get("failure")))
        self.assertEqual(len(report),20)
        print("REAR_PROTECTED_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        print("REAR_PROTECTED_GATE "+json.dumps(gate.comparative_gate(report),sort_keys=True),flush=True)
        for a in report:
            self.assertTrue(a["unchanged"] and a["replay_equal"],a)
            self.assertEqual(a["old_metrics"],a["new_metrics"],a)
            self.assertEqual(a["old_ticks"],a["new_ticks"],a)
            self.assertEqual(a["old_status"],a["new_status"],a)
            if a["old_status"].startswith("COMPLETE") and not a["old_held"]:
                self.assertEqual(a["new_held"],[],a)
