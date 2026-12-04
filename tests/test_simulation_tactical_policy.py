"""REV9.2.5 — causal threat proposals and frozen scenario comparison."""
import copy
import json
import unittest
from time import perf_counter_ns
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_recovery_candidate as old
from engineering_lab import simulation_tactical_policy as tactical
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture

def rear_case(weather):
    row=fixture(4,weather,manual=(2,))
    for c,p,v in zip(row["scenario"]["cars"],(100000,75000,400000,700000),(20000,30000,20000,20000)):
        c["progress_mm"]=p;c["speed_mmps"]=v
    return row

class TacticalPolicyTests(unittest.TestCase):
    def test_observed_front_and_rear(self):
        snap=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,0,24000),core.row(2,112000,0,20000),
            core.row(3,75000,0,34000),core.row(4,400000,0,20000)])
        proposals={1:(24150,0),2:(20000,0),3:(34000,0),4:(20150,0)}
        steps={i:0 for i in proposals}
        for weather in ("dry","wet"):
            a=tactical.requests(snap,steps,weather,"green",proposals,frozenset((2,3)))
            self.assertLess(a[1][0],24000)
            self.assertNotEqual(a[1][1],0)
            self.assertEqual(a[2],proposals[2]);self.assertEqual(a[3],proposals[3])
            self.assertEqual(a[4],proposals[4])
            b=tactical.requests(snap,steps,weather,"yellow",proposals,frozenset((2,3)))
            self.assertLessEqual(b[1][0],20000)
        # No permanent safety-car cap under green.
        lone=core.Snapshot.from_rows(0,1000000,5000,[core.row(1,100000,0,40000)])
        self.assertEqual(tactical.requests(lone,{1:0},"dry","green",{1:(40150,0)},frozenset()),{1:(40150,0)})

    def test_rear_escape_and_narrow_proposal(self):
        report=[]
        for weather in ("dry","wet"):
            row=rear_case(weather)
            a=tactical.evaluate(row,5000)
            self.assertEqual(a["status"],"COMPLETE",a["last"])
            self.assertEqual(a["ticks"],120)
            self.assertFalse(any(a["metrics"].values()),a)
            frames=list(ep.stream(row,solver="sparse",audit="integer",fleet_policy=tactical.requests))
            offsets=[f["snapshot"]["cars"][0]["lateral_mm"] for f in frames]
            self.assertGreater(max(map(abs,offsets)),2100)
            # This episode uses positive-side preference; no abrupt side flip.
            self.assertFalse(any(x>0 for x in offsets) and any(x<0 for x in offsets))
            report.append(dict(weather=weather,max_offset=max(map(abs,offsets)),ticks=a["ticks"]))
        narrow=core.Snapshot.from_rows(0,1000000,3000,[
             core.row(1,100000,0,20000),core.row(2,75000,0,30000)])
        self.assertEqual(tactical.requests(narrow,{1:0,2:0},"dry","green",
             {1:(20150,0),2:(30000,0)},frozenset((2,)))[1][1],0)
        print("TACTICAL_REAR "+json.dumps(report,sort_keys=True),flush=True)

    def test_no_future_event_access(self):
        row=fixture(4,"dry",manual=(2,))
        altered=copy.deepcopy(row)
        altered["config"]["calendar"]["events"]=[dict(tick=80,kind="flag",value="yellow")]
        a=list(ep.stream(row,solver="sparse",audit="integer",fleet_policy=tactical.requests))
        b=list(ep.stream(altered,solver="sparse",audit="integer",fleet_policy=tactical.requests))
        self.assertGreaterEqual(len(a),80);self.assertGreaterEqual(len(b),80)
        self.assertEqual(a[:80],b[:80])

    def test_frozen_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                frozen=reg.digest(row)
                start=perf_counter_ns()
                baseline=old.evaluate(row)
                middle=perf_counter_ns()
                new=tactical.evaluate(row)
                elapsed=perf_counter_ns()-middle
                self.assertEqual(reg.digest(row),frozen)
                self.assertFalse(any(new["metrics"].values()),new)
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                self.assertLessEqual(new["max_nodes"],4096)
                report.append(dict(group=group,index=row["index"],
                    baseline_ticks=baseline["ticks"],baseline_status=baseline["status"],
                    new_ticks=new["ticks"],new_status=new["status"],required_ticks=row["scenario"]["ticks"],
                    baseline_ns=middle-start,new_ns=elapsed,nodes=new["max_nodes"],
                    failure=new["last"].get("failure"),metrics=new["metrics"]))
        self.assertEqual(len(report),8)
        # Diagnostic comparison, not the release gate: retain every failure.
        print("TACTICAL_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
