"""REV8 joint-choice oracle tests. Not a sporting simulation release gate."""
import itertools
import json
import random
import unittest
from time import perf_counter_ns
from engineering_lab import racecraft_core as core, simulation_joint_search as joint
from engineering_lab import simulation_multiagent as multi

class JointChoiceTests(unittest.TestCase):
    def test_exhaustive_and_permutation(self):
        rng=random.Random(731)
        for _ in range(500):
            options={i:tuple(range(rng.randint(1,4))) for i in range(rng.randint(2,5))}
            blocked={(i,a,j,b) for i in options for j in options if i<j
                     for a in options[i] for b in options[j] if rng.randrange(4)==0}
            hit=lambda i,a,j,b:(i,a,j,b) in blocked
            expected=any(not any(hit(i,x[i],j,x[j]) for i,j in itertools.combinations(options,2))
                         for x in itertools.product(*options.values()))
            got=joint.resolve(options,hit)
            self.assertEqual(got["status"]=="FEASIBLE",expected)
            self.assertEqual(got,joint.resolve(dict(reversed(list(options.items()))),hit))
            if got["selected"] is not None:
                x=got["selected"]
                self.assertFalse(any(hit(i,x[i],j,x[j]) for i,j in itertools.combinations(options,2)))

    def test_bounded_and_infeasible(self):
        self.assertEqual(joint.resolve({0:(0,),1:(0,)},lambda *a:True)["status"],"NO_FEASIBLE_DISCRETE_OPTION")
        self.assertEqual(joint.resolve({0:(0,),1:(0,)},lambda *a:False,1)["status"],"SEARCH_BUDGET")

    def run_case(self,rows,desired,manual=(),weather="dry",flag="green",width=5000):
        snap=core.Snapshot.from_rows(0,1000000,width,rows)
        zeros={r["id"]:0 for r in rows}
        t=perf_counter_ns()
        got=multi.plan(snap,zeros,zeros,desired,manual,weather,flag)
        elapsed=perf_counter_ns()-t
        ref=multi.plan(snap,zeros,zeros,desired,manual,weather,flag,reference=True)
        self.assertEqual(got,ref)
        perm=core.Snapshot.from_rows(0,1000000,width,list(reversed(rows)))
        self.assertEqual(got,multi.plan(perm,zeros,zeros,desired,manual,weather,flag))
        if got["selected"] is not None:
            for i in manual:
                self.assertEqual(got["selected"][i],desired[i])
        return got,elapsed

    def test_joint_lateral_wrap_and_manual(self):
        # Across the line: both requested shifts individually clear a static
        # peer but simultaneous shifts would touch (2110 -> 2100 mm).
        rows=[core.row(1,999500,-1055,20000),core.row(2,500,1055,20000),
              core.row(3,300000,0,20000),core.row(4,600000,0,20000)]
        desired={1:(20000,5),2:(20000,-5),3:(20000,0),4:(20000,0)}
        report=[]
        for weather in ("dry","wet"):
            got,ns=self.run_case(rows,desired,(3,4),weather)
            self.assertEqual(got["status"],"FEASIBLE")
            self.assertNotEqual(got["selected"],desired)
            self.assertGreater(2110+got["selected"][2][1]-got["selected"][1][1],2100)
            report.append(dict(weather=weather,nodes=got["nodes"],elapsed_ns=ns,selected=got["selected"]))
        print("JOINT_LATERAL_WRAP "+json.dumps(report,sort_keys=True),flush=True)

    def test_manual_pair_and_sudden_flag(self):
        rows=[core.row(1,100000,0,25000),core.row(2,105301,0,20000)]
        got,_=self.run_case(rows,{1:(25000,0),2:(20000,0)},(1,2))
        self.assertEqual(got["status"],"FIXED_MANUAL_CONTACT")
        self.assertEqual(got["fixed_pairs"],[(1,2)])
        got,_=self.run_case([core.row(1,100000,0,25000)],{1:(20000,0)},flag="safety_car")
        self.assertEqual(got["status"],"EMPTY_DOMAIN")
        self.assertIsNone(got["selected"])

    def test_grid_24(self):
        rows=[core.row(i,i*30000,(-1)**i*1000,20000) for i in range(24)]
        desired={i:(20000,0) for i in range(24)}
        for weather in ("dry","wet"):
            got,ns=self.run_case(rows,desired,tuple(range(0,24,3)),weather)
            self.assertEqual(got["status"],"FEASIBLE")
            self.assertEqual(got["selected"],desired)
            self.assertEqual(got["nodes"],24)
            print("JOINT_GRID_24 "+json.dumps(dict(weather=weather,nodes=got["nodes"],elapsed_ns=ns)),flush=True)
