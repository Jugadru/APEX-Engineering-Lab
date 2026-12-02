"""Earlier return search: causal gates, no regression, measured comparison."""
import copy
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_cooperative_gap as old
from engineering_lab import simulation_early_return as early
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated, held

class EarlyReturnTests(unittest.TestCase):
    def test_moving_small_offset_and_recovery(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                s=core.Snapshot.from_rows(0,1000000,5000,[
                    core.row(1,100000,sign*500,20000),
                    core.row(2,700000,0,20000)])
                steps={1:sign*10,2:0}
                proposals={1:(20000,0),2:(20000,0)}
                manual=frozenset((2,))
                c=early.Controller()
                c.intents[1]=pm.Intent("RECOVERY",20000,1)
                out=c(s,steps,weather,"green",proposals,manual)
                evidence=c.evidence()[0]
                self.assertEqual(evidence["id"],1)
                self.assertTrue(evidence["reserved"])
                self.assertEqual(evidence["phase"],"RETURN")
                self.assertLess(abs(out[1][1]),abs(steps[1]))
                self.assertEqual(out[2],proposals[2])
                for flag in ("yellow","safety_car"):
                    a=old.Controller()(s,steps,weather,flag,proposals,manual)
                    b=early.Controller()(s,steps,weather,flag,proposals,manual)
                    self.assertEqual(a,b)

    def test_isolated_mirrors_and_causality(self):
        report=[]
        for weather in ("dry","wet"):
            for sign in (-1,1):
                c=isolated(weather,sign);row=c["row"];offsets=c["offsets"]
                b=early.evaluate(row,5000,offsets)
                self.assertEqual(b["status"],"COMPLETE",b["last"])
                self.assertFalse(any(b["metrics"].values()),b)
                self.assertEqual(b["trace_sha256"],b["reference_sha256"])
                self.assertEqual(held(b),[],b["last"])
                frames=list(early.stream(row,5000,offsets))
                other=copy.deepcopy(row)
                other["config"]["calendar"]["events"]=[dict(tick=80,kind="flag",value="yellow")]
                changed=list(early.stream(other,5000,offsets))
                self.assertEqual(frames[:80],changed[:80])
                report.append(dict(weather=weather,sign=sign,held=held(b)))
        print("EARLY_RETURN_CONTROLS "+json.dumps(report,sort_keys=True),flush=True)

    def test_original_frozen_and_adverse(self):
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
            b=early.evaluate(row,width,offsets,manual_contact_mode=mode)
            oh,nh=held(a),held(b)
            report.append(dict(name=name,old_ticks=a["ticks"],new_ticks=b["ticks"],
                old_status=a["status"],new_status=b["status"],
                old_metrics=a["metrics"],new_metrics=b["metrics"],
                replay_equal=b["trace_sha256"]==b["reference_sha256"],
                unchanged=reg.digest(row)==digest,old_held=oh,new_held=nh,
                old_mm=sum(abs(x[1]) for x in oh),new_mm=sum(abs(x[1]) for x in nh)))
        self.assertEqual(len(report),20)
        print("EARLY_RETURN_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        old_total=sum(a["old_mm"] for a in report)
        new_total=sum(a["new_mm"] for a in report)
        worse=[a["name"] for a in report if a["new_mm"]>a["old_mm"]
               or len(a["new_held"])>len(a["old_held"])]
        print("EARLY_RETURN_GATE "+json.dumps(dict(old_mm=old_total,new_mm=new_total,
            old_held=sum(len(a["old_held"]) for a in report),
            new_held=sum(len(a["new_held"]) for a in report),regressed=worse,
            improvement="PASS" if new_total<old_total and not worse else "FAIL",
            full_return="PASS" if not any(a["new_held"] for a in report) else "FAIL",
            promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
        for a in report:
            self.assertTrue(a["unchanged"] and a["replay_equal"],a)
            self.assertEqual(a["old_metrics"],a["new_metrics"],a)
            self.assertEqual(a["old_ticks"],a["new_ticks"],a)
            self.assertEqual(a["old_status"],a["new_status"],a)
            if a["old_status"].startswith("COMPLETE") and not a["old_held"]:
                self.assertEqual(a["new_held"],[],a)
