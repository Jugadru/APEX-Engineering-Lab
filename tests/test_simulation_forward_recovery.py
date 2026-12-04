"""REV9.2 recovery: order-preserving forward pruning and measured profiling."""
import cProfile
import itertools
import json
import pstats
import random
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_joint_search as joint
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

def without_checks(result):
    return {k:v for k,v in result.items() if k!="pair_checks"}

def measured(row,solver):
    start=perf_counter_ns()
    frames=list(ep.stream(row,solver=solver))
    return frames,perf_counter_ns()-start

def profiled(row,solver):
    p=cProfile.Profile()
    frames=p.runcall(lambda:list(ep.stream(row,solver=solver)))
    stats=pstats.Stats(p)
    modules=("simulation_joint_search.py","simulation_multiagent.py",
             "racecraft_collision.py","simulation_multiagent_episode.py")
    relevant=[]
    for (filename,line,name),(cc,nc,tt,ct,_) in stats.stats.items():
        short=filename.replace(chr(92),"/").rsplit("/",1)[-1]
        if short in modules:
            relevant.append(dict(file=short,line=line,function=name,calls=nc,
                                 self_s=tt,cumulative_s=ct))
    relevant.sort(key=lambda d:(-d["self_s"],d["file"],d["line"]))
    return dict(solver=solver,frames=len(frames),total_calls=stats.total_calls,
                total_self_s=stats.total_tt,hotspots=relevant[:12])

class ForwardRecoveryTests(unittest.TestCase):
    def test_order_and_budget_exact(self):
        rng=random.Random(921)
        for _ in range(500):
            options={i:tuple(range(rng.randint(1,4))) for i in range(rng.randint(2,6))}
            edges=[(i,k) for i,k in itertools.combinations(options,2) if rng.randrange(3)==0]
            blocked={(i,a,k,b) for i,k in edges for a in options[i] for b in options[k] if rng.randrange(3)==0}
            hit=lambda *args:args in blocked
            for budget in (1,10,4096):
                old=joint.resolve_forward(options,hit,budget)
                new=joint.resolve_forward(options,hit,budget,edges=edges)
                self.assertEqual(without_checks(old),without_checks(new))
                self.assertLessEqual(new["pair_checks"],old["pair_checks"])
                self.assertEqual(new,joint.resolve_forward(dict(reversed(list(options.items()))),
                                    hit,budget,edges=list(reversed(edges))))

    def test_independent_episodes(self):
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                a=ep.evaluate(row,3500,maneuver_policy,solver="forward_filtered")
                self.assertEqual(a["status"],"COMPLETE")
                self.assertEqual(a["ticks"],120)
                self.assertFalse(any(a["metrics"].values()))
                self.assertTrue(all(c["lateral_mm"]==0 for c in a["last"]["snapshot"]["cars"]))
                self.assertTrue(all(v==0 for v in a["last"]["steps"].values()))

    def test_frozen_recovery_and_profile(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        profiles=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                old,old_ns=measured(row,"forward")
                new,new_ns=measured(row,"forward_filtered")
                sparse,sparse_ns=measured(row,"sparse")
                legacy,legacy_ns=measured(row,"legacy")
                self.assertEqual([without_checks(f) for f in old],
                                 [without_checks(f) for f in new])
                old_checks=sum(f["pair_checks"] for f in old)
                new_checks=sum(f["pair_checks"] for f in new)
                self.assertLessEqual(new_checks,old_checks)
                ref=list(ep.stream(row,reference=True,solver="forward_filtered"))
                self.assertEqual(new,ref)
                self.assertTrue(all(not any(f["metrics"].values()) for f in new))
                self.assertLessEqual(max(f["nodes"] for f in new),4096)
                def summary(frames,elapsed):
                    return dict(ticks=sum(f["status"]=="FEASIBLE" for f in frames),
                                status=frames[-1]["status"],nodes=max(f["nodes"] for f in frames),
                                pair_checks=sum(f.get("pair_checks",0) for f in frames)
                                    if "pair_checks" in frames[0] else None,
                                elapsed_ns=elapsed)
                report.append(dict(group=group,index=row["index"],
                    legacy=summary(legacy,legacy_ns),forward=summary(old,old_ns),
                    filtered=summary(new,new_ns),sparse=summary(sparse,sparse_ns)))
                if group=="wet" and row["index"]==0:
                    for solver in ("legacy","forward","forward_filtered","sparse"):
                        profiles.append(profiled(row,solver))
        self.assertEqual(len(report),8)
        self.assertTrue(any(r["filtered"]["pair_checks"]<r["forward"]["pair_checks"] for r in report))
        print("JOINT_RECOVERY_COMPARISON "+json.dumps(report,sort_keys=True),flush=True)
        print("JOINT_RECOVERY_PROFILE "+json.dumps(profiles,sort_keys=True),flush=True)
