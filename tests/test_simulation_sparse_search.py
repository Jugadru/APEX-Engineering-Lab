"""REV9.3 sparse graph correctness and end-to-end timing diagnostics."""
import itertools
import json
import random
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_joint_search as joint, simulation_multiagent as multi
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import racecraft_core as core, racecraft_collision as col
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_joint_episode import fixture, maneuver_policy

class SparseSearchTests(unittest.TestCase):
    def test_exhaustive_and_component_budget(self):
        rng=random.Random(934)
        for _ in range(500):
            options={i:tuple(range(rng.randint(1,4))) for i in range(rng.randint(2,6))}
            edges=[(i,k) for i,k in itertools.combinations(options,2) if rng.randrange(3)==0]
            blocked={(i,a,k,b) for i,k in edges for a in options[i] for b in options[k] if rng.randrange(3)==0}
            hit=lambda *args:args in blocked
            possible=any(not any(hit(i,x[i],k,x[k]) for i,k in edges)
                         for x in itertools.product(*options.values()))
            new=joint.resolve_sparse(options,hit,edges)
            self.assertEqual(new["status"]=="FEASIBLE",possible)
            self.assertEqual(new,joint.resolve_sparse(dict(reversed(list(options.items()))),hit,list(reversed(edges))))
            if new["selected"] is not None:
                x=new["selected"]
                self.assertFalse(any(hit(i,x[i],k,x[k]) for i,k in edges))
        options={i:(0,1) for i in range(24)}
        new=joint.resolve_sparse(options,lambda *a:True,[(22,23)])
        self.assertEqual(new["status"],"NO_FEASIBLE_DISCRETE_OPTION")
        self.assertEqual(new["nodes"],2)
        self.assertEqual(joint.resolve_sparse(options,lambda *a:False,[],23)["status"],"SEARCH_BUDGET")
        self.assertIsNone(joint.resolve_sparse(options,lambda *a:False,[],23)["selected"])

    def test_broadphase_no_false_negatives(self):
        rng=random.Random(8192)
        L=1000000
        checked=0
        for _ in range(200):
            x=rng.randrange(L)
            rows=[core.row(1,x,rng.randrange(-3500,3501),rng.randrange(0,120001)),
                  core.row(2,(x+rng.randrange(-18000,18001))%L,rng.randrange(-3500,3501),rng.randrange(0,120001))]
            snap=core.Snapshot.from_rows(0,L,5000,rows)
            rem={i:rng.randrange(1000) for i in (1,2)}
            choices={i:tuple((rng.randrange(0,120001),rng.randrange(-100,101)) for _ in range(4)) for i in (1,2)}
            for flag in ("green","yellow","safety_car"):
                for manual in ((),(1,)):
                    edges=multi.interaction_edges(snap,choices,rem,manual,flag)
                    if edges:
                        continue
                    for a,b in itertools.product(choices[1],choices[2]):
                        ca,cb=snap.cars
                        da=(a[0]*50+rem[1])//1000;db=(b[0]*50+rem[2])//1000
                        ea=col.endpoint(ca.progress_mm+da,ca.lateral_mm+a[1])
                        eb=col.endpoint(cb.progress_mm+db,cb.lateral_mm+b[1])
                        self.assertFalse(col.oracle(snap,1,2,ea,eb)["contact"])
                        if flag!="green":
                            for i,j,di,dj in ((1,2,da,db),(2,1,db,da)):
                                gap=(snap.car(j).progress_mm-snap.car(i).progress_mm)%L
                                self.assertFalse(i not in manual and 0<gap<=150000 and di>=gap+dj)
                        checked+=1
        self.assertGreater(checked,0)
        print("JOINT_SPARSE_ORACLE "+json.dumps(dict(omitted_option_pairs_checked=checked)),flush=True)

    def test_independent_grid(self):
        report=[]
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                t=perf_counter_ns()
                a=ep.evaluate(row,3500,maneuver_policy,solver="sparse")
                elapsed=perf_counter_ns()-t
                self.assertEqual(a["status"],"COMPLETE")
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertTrue(all(c["lateral_mm"]==0 for c in a["last"]["snapshot"]["cars"]))
                self.assertTrue(all(v==0 for v in a["last"]["steps"].values()))
                report.append(dict(cars=n,weather=weather,ticks=a["ticks"],nodes=a["max_nodes"],
                                   pair_checks=a["pair_checks"],elapsed_ns=elapsed))
        print("JOINT_SPARSE_GRID "+json.dumps(report,sort_keys=True),flush=True)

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
                new=ep.evaluate(row,solver="sparse")
                t2=perf_counter_ns()
                self.assertFalse(any(new["metrics"].values()),new)
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                self.assertLessEqual(new["max_nodes"],4096)
                report.append(dict(group=group,index=row["index"],old_status=old["status"],
                     new_status=new["status"],old_ticks=old["ticks"],new_ticks=new["ticks"],
                     old_nodes=old["max_nodes"],new_nodes=new["max_nodes"],pair_checks=new["pair_checks"],
                     old_ns=t1-t0,new_ns=t2-t1,metrics=new["metrics"]))
        self.assertEqual(len(report),8)
        print("JOINT_SPARSE_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
