"""REV7: preserve all earlier tests, add feasible intermediate-width strips."""
import json
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_coupled as c
from engineering_lab import simulation_lateral_lattice as lattice
from engineering_lab import simulation_lateral as lat, racecraft_collision as collision
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import fixture, pair_ticks, ROOT

class AdaptiveLatticeTests(unittest.TestCase):
    def test_profile_bounds_and_symmetry(self):
        self.assertEqual(lattice.profile(3000),())
        self.assertEqual(lattice.profile(3300),())
        self.assertEqual(lattice.profile(4200),lat.maneuver_steps())
        for width in range(3301,4200):
            p=lattice.profile(width)
            if not p:
                continue
            self.assertGreater(sum(p),collision.LAT)
            self.assertLessEqual(sum(p),width-1200)
            self.assertEqual(p[-1],0)
            self.assertLessEqual(max(p),lat.STEP)
            self.assertTrue(all(abs(a-b)<=lat.ACCEL for a,b in zip((0,)+p,p)))
            self.assertEqual(p[:-1],tuple(reversed(p[:-1])))
        self.assertGreater(sum(lattice.profile(3500)),collision.LAT)

    def test_intermediate_width_return_and_mirror(self):
        report=[]
        for weather in ("dry","wet"):
            for width in (3500,3800,4100):
                row=fixture(weather)
                old=c.evaluate(row,width=width,variant="reach_guard")
                t0=perf_counter_ns()
                new=c.evaluate(row,width=width,variant="adaptive_lattice")
                elapsed=perf_counter_ns()-t0
                mirror=c.evaluate(row,width=width,side=-1,variant="adaptive_lattice")
                for result in (new,mirror):
                    self.assertEqual(result["trace_sha256"],result["reference_sha256"])
                    for k in ("pair_ticks","global_pair_ticks","replay","manual","bounds","oracle",
                              "invariants","flag","envelope_conflicts","physical_envelope_violations",
                              "search_mismatches","non_green_forward_crossings"):
                        self.assertEqual(result["metrics"][k],0,(weather,width,k))
                    self.assertEqual(result["returns"],1,(weather,width))
                    self.assertEqual(result["final_offset_mm"],0)
                self.assertEqual(new["metrics"],mirror["metrics"])
                self.assertEqual(new["distance_mm"],mirror["distance_mm"])
                report.append(dict(weather=weather,width=width,profile_mm=sum(lattice.profile(width)),
                                   candidate_ns=elapsed,baseline=old,candidate=new))
        print("LATERAL_ADAPTIVE_LATTICE "+json.dumps(report,sort_keys=True),flush=True)

    def test_frozen_pair_identity_and_narrow_guard(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,scenario in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(scenario,cfg):
                t0=perf_counter_ns()
                old=c.evaluate(row,variant="reach_guard")
                t1=perf_counter_ns()
                new=c.evaluate(row,variant="adaptive_lattice")
                t2=perf_counter_ns()
                self.assertEqual(pair_ticks(row,"reach_guard"),pair_ticks(row,"adaptive_lattice"))
                self.assertEqual(new["metrics"],old["metrics"])
                self.assertEqual(new["distance_mm"],old["distance_mm"])
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                report.append(dict(group=group,index=row["index"],baseline_ns=t1-t0,
                                   candidate_ns=t2-t1,baseline=old,candidate=new))
        self.assertEqual(len(report),8)
        for weather in ("dry","wet"):
            row=fixture(weather)
            old=c.evaluate(row,width=3000,variant="reach_guard")
            new=c.evaluate(row,width=3000,variant="adaptive_lattice")
            self.assertEqual(new["metrics"],old["metrics"])
        print("LATERAL_ADAPTIVE_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
