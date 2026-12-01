"""Return guard: observed threats, wrap, bounded abort and comparative replay."""
import copy
import json
import unittest
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_tactical_policy as old
from engineering_lab import simulation_return_guard as guard
from engineering_lab import simulation_manual_contact_replay as replay
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture
from test_simulation_tactical_policy import rear_case

class ReturnGuardTests(unittest.TestCase):
    def test_return_path_and_periodic_warning(self):
        for sign in (-1,1):
            path=guard.return_path(sign*3000,0)
            self.assertIsNotNone(path)
            self.assertEqual(path[-21:],(0,)*21)
            steps=[0]+[b-a for a,b in zip(path,path[1:])]
            self.assertLessEqual(max(map(abs,steps)),100)
            self.assertTrue(all(abs(a-b)<=5 for a,b in zip(steps,steps[1:])))
            for start in (100000,1000):
                snap=core.Snapshot.from_rows(0,1000000,5000,[
                    core.row(1,start,sign*3000,20000),
                    core.row(2,(start-38000)%1000000,0,30000)])
                proposals={1:(20000,0),2:(30000,0)}
                a=old.requests(snap,{1:0,2:0},"dry","green",proposals,frozenset((2,)))
                self.assertNotEqual(a[1][1],0)
                self.assertEqual(guard.blocked_peers(snap,{1:0,2:0},a,(2,),1,a[1][0]),(2,))
                b=guard.requests(snap,{1:0,2:0},"dry","green",proposals,frozenset((2,)))
                self.assertEqual(b[1][1],0)
                self.assertEqual(b[2],proposals[2])

    def test_replan_brakes_lateral_step(self):
        # A faster peer can enter the corridor late in an ongoing return.
        snap=core.Snapshot.from_rows(10,1000000,5000,[
            core.row(1,100000,2800,20000),core.row(2,66000,0,29000)])
        steps={1:-30,2:0};proposals={1:(20000,0),2:(29000,0)}
        a=old.requests(snap,steps,"dry","green",proposals,frozenset((2,)))
        self.assertEqual(a[1][1],ep.target_step(2800,-30,0))
        # Use direct certificate to distinguish a newly observed threat from
        # the tactical baseline's own earlier warning.
        self.assertEqual(guard.blocked_peers(snap,steps,a,(2,),1,a[1][0]),(2,))
        b=guard.requests(snap,steps,"dry","green",proposals,frozenset((2,)))
        self.assertEqual(b[1][1],-25)
        self.assertEqual(b[2],proposals[2])

    def test_clear_return_and_rear_episode(self):
        for weather in ("dry","wet"):
            for n in (4,24):
                row=fixture(n,weather,manual=(2,))
                # Isolate the return from nearby traffic in a wide grid.
                row["scenario"]["track_length_mm"]=5303000
                for c in row["scenario"]["cars"]:
                    c["progress_mm"]=c["car_id"]*180000
                a=guard.evaluate(row,initial_offsets={1:3000})
                self.assertEqual(a["status"],"COMPLETE",a["last"])
                self.assertFalse(any(a["metrics"].values()))
                self.assertEqual(a["last"]["snapshot"]["cars"][0]["lateral_mm"],0)
                self.assertEqual(a["last"]["steps"][1],0)
            row=rear_case(weather)
            a=guard.evaluate(row)
            self.assertEqual(a["status"],"COMPLETE",a["last"])
            self.assertFalse(any(a["metrics"].values()))

    def test_frozen_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                digest=reg.digest(row)
                baseline=replay.evaluate(row)
                new=guard.evaluate(row,manual_contact_mode="record")
                self.assertEqual(reg.digest(row),digest)
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                self.assertFalse(any(v for k,v in new["metrics"].items()
                                    if k not in ("contacts","fixed_manual_contacts")))
                self.assertEqual(new["metrics"]["contacts"],new["metrics"]["fixed_manual_contacts"])
                report.append(dict(group=group,index=row["index"],old_ticks=baseline["ticks"],
                    new_ticks=new["ticks"],old_status=baseline["status"],new_status=new["status"],
                    old_manual_contacts=baseline["metrics"]["fixed_manual_contacts"],
                    new_manual_contacts=new["metrics"]["fixed_manual_contacts"],
                    metrics=new["metrics"],failure=new["last"].get("failure"),
                    nodes=new["max_nodes"],final_offsets=[c["lateral_mm"] for c in new["last"]["snapshot"]["cars"]]))
        self.assertEqual(len(report),8)
        print("RETURN_GUARD_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
        self.assertTrue(all(r["new_ticks"]==r["old_ticks"]==120 for r in report),report)
        self.assertTrue(all(r["new_manual_contacts"]==r["old_manual_contacts"] for r in report),report)
