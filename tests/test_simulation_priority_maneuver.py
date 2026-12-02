"""Ordering invariants and independent comparative maneuver evidence."""
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_priority_maneuver as priority
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated, held

class DynamicPriorityTests(unittest.TestCase):
    def test_priority_uses_motion_and_wait_age(self):
        s=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(i,i*50000,(-1 if i==4 else 1)*3000,20000)
            for i in range(1,7)])
        c=priority.Controller()
        c.intents={1:pm.Intent("HOLD",20000),2:pm.Intent("CREATE_GAP",18000,7),
                   3:pm.Intent("RETURN",18000,7),4:pm.Intent("RETURN",18000,7)}
        c.waited={1:3,2:15,3:25,4:2,5:10}
        steps={1:0,2:0,3:0,4:30,5:0,6:0}
        manual=frozenset((6,))
        self.assertEqual([x.id for x in c.ordered_cars(s,steps,"green",manual)],
                         [4,3,2,5,1,6])
        self.assertEqual(c.ordered_cars(s,steps,"yellow",manual),s.cars)
        self.assertEqual(c.ordered_cars(s,steps,"safety_car",manual),s.cars)
        self.assertEqual(pm.Controller().ordered_cars(s,steps,"green",manual),s.cars)

    def test_isolated_controls_and_replay(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                c=isolated(weather,sign)
                a=priority.evaluate(c["row"],5000,c["offsets"])
                self.assertEqual(a["status"],"COMPLETE",a["last"])
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertEqual(a["trace_sha256"],a["reference_sha256"])
                self.assertEqual(held(a),[],a["last"])

    def test_comparative_frozen_and_adverse(self):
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
            a=pm.evaluate(row,width,offsets,manual_contact_mode=mode)
            b=priority.evaluate(row,width,offsets,manual_contact_mode=mode)
            self.assertEqual(reg.digest(row),digest)
            self.assertEqual(b["trace_sha256"],b["reference_sha256"],name)
            self.assertFalse(any(v for k,v in b["metrics"].items()
                                if k not in ("contacts","fixed_manual_contacts")),name)
            self.assertEqual(a["metrics"],b["metrics"],name)
            self.assertEqual(a["ticks"],b["ticks"],name)
            self.assertEqual(a["status"],b["status"],name)
            old_held=held(a);new_held=held(b)
            # Do not lose any previously centred completed episode.
            if a["status"].startswith("COMPLETE") and not old_held:
                self.assertEqual(new_held,[],name)
            report.append(dict(name=name,ticks=b["ticks"],status=b["status"],
                old_held=old_held,new_held=new_held,
                old_mm=sum(abs(x[1]) for x in old_held),
                new_mm=sum(abs(x[1]) for x in new_held),
                old_trace=a["trace_sha256"],new_trace=b["trace_sha256"]))
        self.assertEqual(len(report),20)
        print("PRIORITY_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        old_total=sum(a["old_mm"] for a in report)
        new_total=sum(a["new_mm"] for a in report)
        worse=[a["name"] for a in report if a["new_mm"]>a["old_mm"]
               or len(a["new_held"])>len(a["old_held"])]
        print("PRIORITY_RETURN_GATE "+json.dumps(dict(
            old_mm=old_total,new_mm=new_total,
            old_held=sum(len(a["old_held"]) for a in report),
            new_held=sum(len(a["new_held"]) for a in report),
            regressed=worse,
            improvement="PASS" if new_total<old_total and not worse else "FAIL",
            full_return="PASS" if not any(a["new_held"] for a in report) else "FAIL",
            promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
