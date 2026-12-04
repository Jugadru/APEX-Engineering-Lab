"""REV9.2: bounded forward checking; compare exact discrete feasibility."""
import itertools
import json
import random
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_joint_search as joint
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

class ForwardSearchTests(unittest.TestCase):
    def test_exhaustive_and_permutation(self):
        rng=random.Random(1932)
        for _ in range(500):
            options={i:tuple(range(rng.randint(1,4))) for i in range(rng.randint(2,5))}
            blocked={(i,a,j,b) for i,j in itertools.combinations(options,2)
                     for a in options[i] for b in options[j] if rng.randrange(4)==0}
            hit=lambda *args:args in blocked
            possible=any(not any(hit(i,x[i],j,x[j]) for i,j in itertools.combinations(options,2))
                         for x in itertools.product(*options.values()))
            new=joint.resolve_forward(options,hit)
            self.assertEqual(new["status"]=="FEASIBLE",possible)
            self.assertEqual(new,joint.resolve_forward(dict(reversed(list(options.items()))),hit))
            self.assertEqual(new["status"],joint.resolve(options,hit)["status"])
            if new["selected"] is not None:
                x=new["selected"]
                self.assertFalse(any(hit(i,x[i],j,x[j]) for i,j in itertools.combinations(options,2)))
    def test_late_conflict_and_budget(self):
        # All equally sized domains. Only last pair is impossible.
        options={i:(0,1) for i in range(24)}
        hit=lambda i,a,j,b:(i,j)==(22,23)
        old=joint.resolve(options,hit)
        new=joint.resolve_forward(options,hit)
        # Forward checking alone may also exhaust this deliberately hard
        # ordering; compare a singleton-constrained late pair as well.
        self.assertEqual(old["status"],"SEARCH_BUDGET")
        self.assertIn(new["status"],("SEARCH_BUDGET","NO_FEASIBLE_DISCRETE_OPTION"))
        options={i:(0,1) for i in range(24)}
        # Last agent loses all alternatives on either choice of agent 0.
        hit=lambda i,a,j,b:(i,j)==(0,23)
        old=joint.resolve(options,hit)
        new=joint.resolve_forward(options,hit)
        self.assertEqual(old["status"],"SEARCH_BUDGET")
        self.assertEqual(new["status"],"NO_FEASIBLE_DISCRETE_OPTION")
        self.assertEqual(new["nodes"],2)
        self.assertIsNone(new["selected"])
        self.assertEqual(joint.resolve_forward({1:(0,),2:(0,)},lambda *a:False,1)["status"],"SEARCH_BUDGET")
        print("JOINT_FORWARD_PRUNING "+json.dumps(dict(old=old,new=new),sort_keys=True),flush=True)
    def test_independent_grid(self):
        for n in (4,24):
            for weather in ("dry","wet"):
                a=ep.evaluate(fixture(n,weather,manual=(2,)),3500,maneuver_policy,solver="forward")
                self.assertEqual(a["status"],"COMPLETE")
                self.assertEqual(a["ticks"],120)
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertTrue(all(c["lateral_mm"]==0 for c in a["last"]["snapshot"]["cars"]))
                self.assertTrue(all(v==0 for v in a["last"]["steps"].values()))
    def test_frozen_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                t0=perf_counter_ns()
                old=ep.evaluate(row)
                t1=perf_counter_ns()
                new=ep.evaluate(row,solver="forward")
                t2=perf_counter_ns()
                self.assertFalse(any(new["metrics"].values()),new)
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                self.assertLessEqual(new["max_nodes"],4096)
                report.append(dict(group=group,index=row["index"],old_status=old["status"],
                     new_status=new["status"],old_ticks=old["ticks"],new_ticks=new["ticks"],
                     old_nodes=old["max_nodes"],new_nodes=new["max_nodes"],pair_checks=new["pair_checks"],
                     old_ns=t1-t0,new_ns=t2-t1,metrics=new["metrics"]))
        self.assertEqual(len(report),8)
        print("JOINT_FORWARD_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
