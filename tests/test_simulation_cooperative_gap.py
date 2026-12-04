"""Cooperative gap proposals, independent controls and preserved episodes."""
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_cooperative_gap as gap
from engineering_lab import simulation_priority_maneuver as old
from engineering_lab import simulation_coupled as coupled
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated, held

def observation(rear=False,sign=1):
    return core.Snapshot.from_rows(0,1000000,5000,[
        core.row(1,100000,sign*3000,20000),
        core.row(2,97000,0,20000),
        core.row(3,87000 if rear else 700000,0,30000)])

class CooperativeGapTests(unittest.TestCase):
    def test_helper_and_vetoes(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                s=observation(sign=sign)
                steps={1:0,2:0,3:0}
                base={1:(20000,0),2:(20000,0),3:(30000,0)}
                out,e=gap.assist(s,steps,weather,"green",base,{3},s.cars)
                self.assertEqual([(a["focal"],a["helper"]) for a in e],[(1,2)])
                lo,hi=coupled.envelope(20000,0,0,weather)
                self.assertTrue(lo<=out[2][0]<20000<=hi)
                self.assertEqual(out[1],base[1]);self.assertEqual(out[3],base[3])
                self.assertEqual(base[2],(20000,0))
                for flag in ("yellow","safety_car"):
                    self.assertEqual(gap.assist(s,steps,weather,flag,base,{3},s.cars),(base,[]))
                self.assertEqual(gap.assist(s,steps,weather,"green",base,{2,3},s.cars),(base,[]))
                rear=observation(rear=True,sign=sign)
                self.assertEqual(gap.assist(rear,steps,weather,"green",base,{3},rear.cars),(base,[]))

    def test_cooperative_episode_and_controls(self):
        report=[]
        for weather in ("dry","wet"):
            for sign in (-1,1):
                c=suite.case("cooperative-gap-"+weather,weather,4,5000,
                    {1:(100000,20000),2:(97000,20000),3:(800000,20000),
                     4:(1300000,20000)},manual=(3,),offsets={1:sign*3000},return_ids=(1,))
                row=c["row"];offsets=c["offsets"]
                a=old.evaluate(row,5000,offsets)
                b=gap.evaluate(row,5000,offsets)
                frames=list(gap.stream(row,5000,offsets))
                assists=sum(1 for f in frames for m in f["maneuver_requests"] if m["assistance"])
                self.assertGreater(assists,0)
                self.assertEqual(b["status"],"COMPLETE",b["last"])
                self.assertFalse(any(b["metrics"].values()),b)
                self.assertEqual(b["trace_sha256"],b["reference_sha256"])
                report.append(dict(weather=weather,sign=sign,assists=assists,
                                   old_held=held(a),new_held=held(b)))
                c=isolated(weather,sign)
                control=gap.evaluate(c["row"],5000,c["offsets"])
                self.assertEqual(control["status"],"COMPLETE",control["last"])
                self.assertFalse(any(control["metrics"].values()),control)
                self.assertEqual(control["trace_sha256"],control["reference_sha256"])
                self.assertEqual(held(control),[])
        print("COOPERATIVE_GAP_CONTROLS "+json.dumps(report,sort_keys=True),flush=True)

    def test_frozen_and_adverse_comparison(self):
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
            b=gap.evaluate(row,width,offsets,manual_contact_mode=mode)
            oh,nh=held(a),held(b)
            report.append(dict(name=name,old_ticks=a["ticks"],new_ticks=b["ticks"],
                old_status=a["status"],new_status=b["status"],
                old_metrics=a["metrics"],new_metrics=b["metrics"],
                replay_equal=b["trace_sha256"]==b["reference_sha256"],
                unchanged=reg.digest(row)==digest,old_held=oh,new_held=nh,
                old_mm=sum(abs(x[1]) for x in oh),new_mm=sum(abs(x[1]) for x in nh)))
        print("COOPERATIVE_GAP_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        self.assertEqual(len(report),20)
        old_total=sum(a["old_mm"] for a in report)
        new_total=sum(a["new_mm"] for a in report)
        worse=[a["name"] for a in report if a["new_mm"]>a["old_mm"] or
               len(a["new_held"])>len(a["old_held"])]
        print("COOPERATIVE_GAP_GATE "+json.dumps(dict(old_mm=old_total,new_mm=new_total,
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
