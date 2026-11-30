"""REV9.2.2 exact integer collision-audit equivalence and timing."""
import itertools
import json
import random
import statistics
import unittest
from time import perf_counter_ns
from engineering_lab import racecraft_collision as col, racecraft_core as core
from engineering_lab import racecraft_collision_integer as fast
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

def measure(row,solver,audit):
    t=perf_counter_ns()
    frames=list(ep.stream(row,solver=solver,audit=audit))
    return frames,perf_counter_ns()-t

class IntegerAuditTests(unittest.TestCase):
    def test_exact_pair_oracle(self):
        rng=random.Random(922)
        # Contact exactly at the endpoint, initial equality, separated by
        # one mm, lateral tunnelling, longitudinal wrap, multiple images.
        cases=[
            col.fixture(100000,0,110300,2100,5000,0,0,2100),
            col.fixture(100000,0,105300,2100,0,0,0,2100),
            col.fixture(100000,0,105301,2100,0,0,0,2100),
            col.fixture(100000,-3000,100000,3000,10000,3000,10000,-3000),
            col.fixture(99000,0,1000,0,5000,0,0,0,100000),
            col.fixture(90000,0,10000,0,0,0,100000,0,100000),
            col.fixture(100000,-3000,110000,3000,20000,-3000,0,3000)]
        for _ in range(2500):
            L=rng.choice((100000,1000000,5000000,20000000))
            x=rng.randrange(L)
            y=(x+rng.randrange(-100000,100001))%L
            cases.append(col.fixture(x,rng.randrange(-5000,5001),y,rng.randrange(-5000,5001),
                rng.randrange(100001),rng.randrange(-5000,5001),rng.randrange(100001),
                rng.randrange(-5000,5001),L))
        hits=0;interior=0
        for s,a,b in cases:
            old=col.oracle(s,1,2,a,b)
            new=fast.oracle_integer(s,1,2,a,b)
            self.assertEqual(new,old)
            self.assertEqual(new,col.contact(s,1,2,a,b))
            self.assertEqual(new,fast.oracle_integer(s,2,1,b,a))
            hits+=new["contact"]
            interior+=new["contact"] and new["first_fraction"] not in ([0,1],[1,1])
        self.assertGreater(hits,0)
        self.assertLess(hits,len(cases))
        self.assertGreater(interior,0)
        print("INTEGER_AUDIT_PAIR "+json.dumps(dict(cases=len(cases),hits=hits,interior=interior)),flush=True)

    def test_batch_all_pairs_and_validation(self):
        rng=random.Random(9221)
        checked=0
        for n in (4,24):
            for _ in range(40):
                L=rng.choice((100000,1000000))
                rows=[core.row(i,rng.randrange(L),rng.randrange(-5000,5001)) for i in range(n)]
                s=core.Snapshot.from_rows(0,L,5000,rows)
                ends={c.id:col.endpoint(c.progress_mm+rng.randrange(100001),
                      rng.randrange(-5000,5001)) for c in s.cars}
                expected=[]
                for i,j in itertools.combinations(sorted(ends),2):
                    item=col.oracle(s,i,j,ends[i],ends[j])
                    if item["contact"]:
                        expected.append((i,j,item))
                    checked+=1
                self.assertEqual(fast.contacts(s,ends),expected)
                self.assertEqual(fast.contacts(s,dict(reversed(list(ends.items())))),expected)
        bad=dict(ends)
        del bad[0]
        with self.assertRaises(ValueError):
            fast.contacts(s,bad)
        bad=dict(ends)
        bad[0]=col.endpoint(s.car(0).progress_mm,5001)
        with self.assertRaises(ValueError):
            fast.contacts(s,bad)
        print("INTEGER_AUDIT_BATCH "+json.dumps(dict(pairs=checked)),flush=True)

    def test_complete_independent_episodes(self):
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                for solver in ("forward_filtered","sparse"):
                    old=list(ep.stream(row,3500,maneuver_policy,solver=solver))
                    new=list(ep.stream(row,3500,maneuver_policy,solver=solver,audit="integer"))
                    ref=list(ep.stream(row,3500,maneuver_policy,reference=True,solver=solver,audit="integer"))
                    self.assertEqual(new,old)
                    self.assertEqual(new,ref)
                    self.assertEqual(len(new),120)
                    self.assertEqual(new[-1]["status"],"FEASIBLE")
                    self.assertFalse(any(any(f["metrics"].values()) for f in new))

    def test_frozen_same_frame_benchmark(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                for solver in ("forward_filtered","sparse"):
                    old_ns=[];new_ns=[]
                    # Alternate order; repeated same-workload measurements.
                    for order in (("fraction","integer"),("integer","fraction"),("fraction","integer")):
                        pair={}
                        for audit in order:
                            frames,elapsed=measure(row,solver,audit)
                            pair[audit]=frames
                            (old_ns if audit=="fraction" else new_ns).append(elapsed)
                        self.assertEqual(pair["fraction"],pair["integer"])
                    frames=pair["integer"]
                    ref=list(ep.stream(row,reference=True,solver=solver,audit="integer"))
                    self.assertEqual(frames,ref)
                    self.assertFalse(any(any(f["metrics"].values()) for f in frames))
                    report.append(dict(group=group,index=row["index"],solver=solver,
                        ticks=sum(f["status"]=="FEASIBLE" for f in frames),status=frames[-1]["status"],
                        fraction_ns=statistics.median(old_ns),integer_ns=statistics.median(new_ns),
                        fraction_samples_ns=old_ns,integer_samples_ns=new_ns,
                        nodes=max(f["nodes"] for f in frames)))
        self.assertEqual(len(report),16)
        print("INTEGER_AUDIT_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
