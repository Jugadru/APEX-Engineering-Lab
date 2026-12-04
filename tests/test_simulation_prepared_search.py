"""REV9.2.3: tick-local cache, equivalence and same-workload benchmarks."""
import json
import random
import statistics
import unittest
from time import perf_counter_ns
from engineering_lab import racecraft_core as core, racecraft_collision as col
from engineering_lab import racecraft_collision_integer as fast
from engineering_lab import simulation_multiagent as multi
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

class PreparedSearchTests(unittest.TestCase):
    def test_cache_scope_and_validation(self):
        s,a,b=col.fixture(100000,0,110300,2100,5000,0,0,2100)
        cached=fast.PreparedContacts(s)
        expected=col.oracle(s,1,2,a,b)["first_fraction"]
        for _ in range(100):
            self.assertEqual(cached.first(1,2,a,b),expected)
            self.assertEqual(cached.first(2,1,b,a),expected)
        self.assertEqual(cached.requests,400)
        self.assertEqual(len(cached.moves),2)
        for invalid in (dict(a,progress_mm=float(a["progress_mm"])),
                        dict(a,lateral_mm=False),dict(a,extra=1)):
            with self.assertRaises(ValueError):
                cached.first(1,2,invalid,b)
        with self.assertRaises(ValueError):
            cached.first(True,2,a,b)
        s2,a2,b2=col.fixture(100000,0,110301,2100,5000,0,0,2100)
        fresh=fast.PreparedContacts(s2)
        self.assertFalse(fresh.contact(1,2,a2,b2))
        self.assertEqual(len(fresh.moves),2)
        self.assertEqual(cached.first(1,2,a,b),expected)
        print("PREPARED_CACHE "+json.dumps(dict(requests=400,unique_motions=2)),flush=True)

    def test_random_plan_equivalence(self):
        rng=random.Random(923)
        count=0
        for _ in range(160):
            n=rng.choice((4,24))
            L=1000000
            start=rng.randrange(L)
            rows=[core.row(i,(start+i*rng.choice((5400,6000,20000)))%L,
                           rng.randrange(-3500,3501),rng.randrange(18000,21001)) for i in range(n)]
            snap=core.Snapshot.from_rows(0,L,5000,rows)
            old={i:rng.randrange(-10,11) for i in range(n)}
            rem={i:rng.randrange(1000) for i in range(n)}
            desired={c.id:(max(0,c.speed_mm_s+rng.randrange(-300,301)),
                           rng.randrange(-15,16)) for c in snap.cars}
            manual=tuple(i for i in range(n) if i%5==0)
            for i in manual:
                old[i]=0;desired[i]=(desired[i][0],0)
            weather=rng.choice(("dry","wet"))
            flag=rng.choice(("green","yellow","safety_car"))
            for solver in ("forward_filtered","sparse"):
                args=(snap,old,rem,desired,manual,weather,flag)
                base=multi.plan(*args,stop_guard=True,solver=solver)
                new=multi.plan(*args,stop_guard=True,solver=solver,kernel="prepared")
                oracle=multi.plan(*args,stop_guard=True,solver=solver,kernel="prepared",reference=True)
                self.assertEqual(base,new)
                self.assertEqual(new,oracle)
                count+=1
        print("PREPARED_PLAN "+json.dumps(dict(comparisons=count)),flush=True)

    def test_independent_complete_episodes(self):
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                for solver in ("forward_filtered","sparse"):
                    args=(row,3500,maneuver_policy)
                    a=ep.evaluate(*args,solver=solver,audit="integer",kernel="prepared")
                    b=ep.evaluate(*args,solver=solver,audit="integer")
                    self.assertEqual(a,b)
                    self.assertEqual(a["status"],"COMPLETE")
                    self.assertEqual(a["ticks"],120)
                    self.assertFalse(any(a["metrics"].values()))

    def test_frozen_benchmark(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                for solver in ("forward_filtered","sparse"):
                    samples={"original":[],"prepared":[]}
                    for order in (("original","prepared"),("prepared","original"),("original","prepared")):
                        results={}
                        for kernel in order:
                            t=perf_counter_ns()
                            results[kernel]=list(ep.stream(row,solver=solver,audit="integer",kernel=kernel))
                            samples[kernel].append(perf_counter_ns()-t)
                        self.assertEqual(results["original"],results["prepared"])
                    frames=results["prepared"]
                    ref=list(ep.stream(row,reference=True,solver=solver,audit="integer",kernel="prepared"))
                    self.assertEqual(frames,ref)
                    self.assertFalse(any(any(f["metrics"].values()) for f in frames))
                    report.append(dict(group=group,index=row["index"],solver=solver,
                        ticks=sum(f["status"]=="FEASIBLE" for f in frames),status=frames[-1]["status"],
                        nodes=max(f["nodes"] for f in frames),
                        original_ns=statistics.median(samples["original"]),
                        prepared_ns=statistics.median(samples["prepared"]),samples_ns=samples))
        self.assertEqual(len(report),16)
        print("PREPARED_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
