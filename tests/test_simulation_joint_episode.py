"""REV9 multi-tick transactional integration and stopping-envelope gates."""
import json
import unittest
from time import perf_counter_ns
from engineering_lab import racecraft_core as core
from engineering_lab import simulation_multiagent as multi
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT

def fixture(n=4,weather="dry",ticks=120,commands=(),events=(),manual=()):
    s=dict(schema=1,scenario_id="SCN-JOINT-EPISODE",rules="2012-research-v1",
           seed=731,tick_ms=50,ticks=ticks,track_length_mm=1000000,
           initial_weather=weather,cars=[],commands=list(commands))
    for i in range(1,n+1):
        s["cars"].append(dict(car_id=i,team_id="A",progress_mm=(990000+(i-1)*30000)%1000000,
                            speed_mmps=20000,control="manual" if i in manual else "automatic"))
    return dict(scenario=s,config=dict(schema=1,focal_car_id=1,calendar=dict(schema=1,events=list(events))))

def maneuver_policy(snap,steps,weather,flag,i,proposed):
    car=snap.car(i)
    # Current tick only. No future event access. Synthetic reference requests.
    target=(2300 if i%2 else -2300) if snap.tick<60 else 0
    return 20000,ep.target_step(car.lateral_mm,steps[i],target)

class JointEpisodeTests(unittest.TestCase):
    def test_stop_guard_and_target(self):
        self.assertEqual(multi.stopping_distance(100),950)
        snap=core.Snapshot.from_rows(0,1000000,3500,[core.row(1,100000,2200,20000)])
        a=multi.domains(snap,{1:50},{1:(20000,50)},(),"dry","green")
        b=multi.domains(snap,{1:50},{1:(20000,50)},(),"dry","green",True)
        self.assertTrue(a[1]);self.assertFalse(b[1])
        for target in (2300,-2300,0):
            pos=0;step=0
            for _ in range(100):
                step=ep.target_step(pos,step,target);pos+=step
            self.assertEqual((pos,step),(target,0))

    def test_episode_escape_return_and_grid(self):
        report=[]
        for n in (4,24):
            for weather in ("dry","wet"):
                row=fixture(n,weather,manual=(2,))
                t=perf_counter_ns()
                a=ep.evaluate(row,3500,maneuver_policy)
                elapsed=perf_counter_ns()-t
                self.assertEqual(a["status"],"COMPLETE",(n,weather,a["last"]))
                self.assertEqual(a["ticks"],120)
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertTrue(all(c["lateral_mm"]==0 for c in a["last"]["snapshot"]["cars"]))
                self.assertTrue(all(v==0 for v in a["last"]["steps"].values()))
                report.append(dict(cars=n,weather=weather,ticks=a["ticks"],nodes=a["max_nodes"],
                                   elapsed_ns=elapsed,metrics=a["metrics"],digest=a["trace_sha256"]))
        print("JOINT_EPISODE_GRID "+json.dumps(report,sort_keys=True),flush=True)

    def test_manual_commands_and_transactional_failure(self):
        cmd=dict(tick=0,car_id=2,throttle_permille=500,brake_permille=0)
        row=fixture(4,ticks=3,commands=(cmd,),manual=(2,))
        a=ep.evaluate(row)
        self.assertEqual(a["status"],"COMPLETE")
        self.assertFalse(any(a["metrics"].values()),a)
        self.assertEqual(a["last"]["snapshot"]["cars"][1]["speed_mm_s"],20150)
        snap=core.Snapshot.from_rows(0,1000000,5000,[core.row(1,100000,0,25000)])
        a=ep.advance(snap,{1:0},{1:123},{1:(20000,0)},(),"dry","safety_car")
        self.assertEqual(a["status"],"EMPTY_DOMAIN")
        self.assertEqual(a["snapshot"],snap)
        self.assertEqual(a["remainders"],{1:123})
        b=ep.advance(snap,{1:0},{1:123},{1:(25000,0)},(),"dry","green",node_limit=1)
        self.assertEqual(b["status"],"FEASIBLE")
        self.assertEqual(b["snapshot"].tick,1)

    def test_frozen_samples_diagnostic(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                a=ep.evaluate(row)
                self.assertFalse(any(a["metrics"].values()),a)
                self.assertEqual(a["trace_sha256"],a["reference_sha256"])
                report.append(dict(group=group,index=row["index"],status=a["status"],ticks=a["ticks"],
                                   nodes=a["max_nodes"],fixed_pairs=a["last"]["fixed_pairs"],metrics=a["metrics"]))
        self.assertEqual(len(report),8)
        print("JOINT_EPISODE_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
