"""REV9.2.6: preserve fixed manual contacts as evidence, not a release pass."""
import json
import unittest
from itertools import combinations
from engineering_lab import racecraft_core as core, racecraft_collision as col
from engineering_lab import simulation_runner as runner
from engineering_lab import simulation_multiagent as multi
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_tactical_policy as tactical
from engineering_lab import simulation_manual_contact_replay as replay
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture

def manual_oracle(row):
    """Independent original longitudinal runner + full rational contact oracle."""
    s=row["scenario"];manual={c["car_id"] for c in s["cars"] if c["control"]=="manual"}
    prev=runner.initial(s);length=s["track_length_mm"];hits=[];states=[]
    for tick,next_rows in runner.frames(s):
        old={r[0]:r for r in prev if r[0] in manual}
        new={r[0]:r for r in next_rows if r[0] in manual}
        snap=core.Snapshot.from_rows(tick-1,length,5000,[core.row(i,r[1],0,r[2]) for i,r in old.items()])
        endpoints={i:col.endpoint(old[i][1]+new[i][3]-old[i][3],0) for i in old}
        for i,j in combinations(sorted(old),2):
            if col.oracle(snap,i,j,endpoints[i],endpoints[j])["contact"]:
                hits.append([tick-1,i,j])
        states.append(new);prev=next_rows
    return hits,states

class ManualContactReplayTests(unittest.TestCase):
    def test_strict_and_record(self):
        snap=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,0,25000),core.row(2,105301,0,20000),core.row(3,400000,0,20000)])
        args=(snap,{1:0,2:0,3:0},{1:0,2:0,3:0},
              {1:(25000,0),2:(20000,0),3:(20000,0)},(1,2),"dry","green")
        strict=multi.plan(*args,solver="sparse")
        self.assertEqual(strict["status"],"FIXED_MANUAL_CONTACT")
        self.assertIsNone(strict["selected"])
        record=multi.plan(*args,solver="sparse",manual_contact_mode="record")
        self.assertEqual(record["status"],"FEASIBLE")
        self.assertEqual(record["fixed_pairs"],[(1,2)])
        self.assertEqual(record["selected"][1],(25000,0))
        self.assertEqual(record["selected"][2],(20000,0))
        self.assertEqual(record,multi.plan(*args,solver="sparse",reference=True,manual_contact_mode="record"))

    def test_automatic_contact_still_blocks(self):
        snap=core.Snapshot.from_rows(0,1000000,5000,[
            core.row(1,100000,0,25000),core.row(2,105301,0,20000),core.row(3,105301,0,20000)])
        args=(snap,{1:0,2:0,3:0},{1:0,2:0,3:0},
              {1:(25000,0),2:(20000,0),3:(20000,0)},(1,2),"dry","green")
        result=multi.plan(*args,solver="sparse",manual_contact_mode="record")
        self.assertEqual(result["status"],"NO_FEASIBLE_DISCRETE_OPTION")
        self.assertIsNone(result["selected"])
        self.assertEqual(result["fixed_pairs"],[(1,2)])

    def test_complete_recorded_episode(self):
        row=fixture(4,"dry",ticks=5,manual=(1,2))
        # Competition metadata requires an automatic focal car; the manual
        # contact pair and all motion/acceptance assertions remain unchanged.
        row["config"]["focal_car_id"]=3
        for c,x,v in zip(row["scenario"]["cars"],(100000,105301,400000,700000),(25000,20000,20000,20000)):
            c["progress_mm"]=x;c["speed_mmps"]=v
        a=replay.evaluate(row)
        self.assertEqual(a["status"],"COMPLETE_WITH_FIXED_MANUAL_CONTACTS")
        self.assertEqual(a["ticks"],5)
        self.assertEqual(a["metrics"]["contacts"],5)
        self.assertEqual(a["metrics"]["fixed_manual_contacts"],5)
        self.assertFalse(any(v for k,v in a["metrics"].items() if k not in ("contacts","fixed_manual_contacts")))
        self.assertEqual(a["promotion"],"NOT_AUTHORIZED")
        self.assertEqual(tactical.evaluate(row)["status"],"FIXED_MANUAL_CONTACT")

    def test_frozen_full_replay(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                digest=reg.digest(row)
                expected,states=manual_oracle(row)
                a=replay.evaluate(row)
                frames=list(ep.stream(row,solver="sparse",audit="integer",diagnostics=True,
                            fleet_policy=tactical.requests,manual_contact_mode="record"))
                observed=[]
                for frame in frames:
                    if frame["status"]!="FEASIBLE":
                        continue
                    t=frame["tick"]
                    for c in frame["snapshot"]["cars"]:
                        i=c["id"]
                        if i in states[t]:
                            manual=states[t][i]
                            self.assertEqual((c["progress_mm"],c["speed_mm_s"],c["lateral_mm"],
                                              frame["remainders"][i]),(manual[1],manual[2],0,manual[4]))
                    observed.extend([t,i,j] for i,j in frame["contact_pairs"])
                self.assertEqual(reg.digest(row),digest)
                self.assertEqual(a["trace_sha256"],a["reference_sha256"])
                self.assertEqual(observed,[hit for hit in expected if hit[0]<a["ticks"]])
                self.assertFalse(any(v for k,v in a["metrics"].items() if k not in ("contacts","fixed_manual_contacts")))
                self.assertEqual(a["metrics"]["contacts"],len(observed))
                self.assertEqual(a["metrics"]["fixed_manual_contacts"],len(observed))
                report.append(dict(group=group,index=row["index"],status=a["status"],ticks=a["ticks"],
                    nodes=a["max_nodes"],manual_pair_ticks=observed,expected_manual_pair_ticks=expected,
                    metrics=a["metrics"],failure=a["last"].get("failure")))
        self.assertEqual(len(report),8)
        print("MANUAL_CONTACT_FULL_REPLAY "+json.dumps(report,sort_keys=True),flush=True)
        # Complete diagnostic workloads are required; nonzero manual contacts
        # are explicitly NOT an approval of a collision-free release gate.
        self.assertTrue(all(r["ticks"]==120 for r in report),report)
        self.assertEqual([r["status"] for r in report if r["manual_pair_ticks"]],
                         ["COMPLETE_WITH_FIXED_MANUAL_CONTACTS"])
