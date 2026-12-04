"""REV6 experiments; the old 45 acceptance criteria remain unchanged."""
import json
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_coupled as c
from engineering_lab import simulation_reachability as reach
from engineering_lab import simulation_runner as runner
from engineering_lab import simulation_foundation as base
from test_simulation_independent_trajectory import fixture, pair_ticks, ROOT
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg

class ReachGuardTests(unittest.TestCase):
    def test_discrete_closure_independent_loop(self):
        for accel in (4000,6000):
            for closing in (0,1,199,200,201,24999,25000,120000):
                expected=0
                speed=closing
                while speed>0:
                    speed-=accel*50//1000
                    expected+=max(0,speed)*50
                self.assertEqual(reach.max_accel_closure(closing,accel),expected)
    def test_conditional_certificate(self):
        for weather,classification in (("dry","NOT_RULED_OUT"),
                                       ("wet","CONTACT_UNAVOIDABLE_IN_PROJECTION")):
            row=fixture(weather)
            s=base.normalize(row["scenario"])
            rows=runner.initial(s)
            got=reach.rear_certificates(rows,2,s["track_length_mm"],3000,weather)
            self.assertEqual(len(got),1)
            self.assertEqual(got[0]["peer"],1)
            self.assertEqual(got[0]["classification"],classification)
            wide=reach.rear_certificates(rows,2,s["track_length_mm"],5000,weather)
            self.assertEqual(wide[0]["classification"],"NOT_RULED_OUT")
    def test_narrow_and_sudden_diagnostics(self):
        report=[]
        for weather in ("dry","wet"):
            row=fixture(weather)
            old=c.evaluate(row,width=3000,variant="yellow_prepare")
            new=c.evaluate(row,width=3000,variant="reach_guard")
            report.append(dict(weather=weather,baseline=old,candidate=new))
            self.assertEqual(new["trace_sha256"],new["reference_sha256"])
            for key in ("replay","manual","bounds","oracle","invariants","flag",
                        "envelope_conflicts","physical_envelope_violations","search_mismatches"):
                self.assertEqual(new["metrics"][key],0,(weather,key))
            self.assertLessEqual(new["metrics"]["pair_ticks"],old["metrics"]["pair_ticks"])
        self.assertEqual(report[0]["candidate"]["metrics"]["pair_ticks"],0)
        self.assertGreater(report[1]["candidate"]["metrics"]["projected_unreachable_ticks"],0)
        sudden=c.evaluate(fixture("dry",True),variant="reach_guard")
        print("LATERAL_REACH_GUARD "+json.dumps(dict(rows=report,sudden=sudden),sort_keys=True),flush=True)
        self.assertEqual(sudden["metrics"]["physical_envelope_violations"],0)
        self.assertEqual(sudden["metrics"]["replay"],0)
        self.assertGreater(sudden["metrics"]["envelope_conflicts"],0)
        self.assertGreater(sudden["metrics"]["flag"],0)
        self.assertGreaterEqual(sudden["certificates"][0]["speed_after"],sudden["certificates"][0]["low"])

    def test_frozen_reach_guard(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,scenario in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(scenario,cfg):
                t0=perf_counter_ns()
                old=c.evaluate(row,variant="rear_reach")
                t1=perf_counter_ns()
                new=c.evaluate(row,variant="reach_guard")
                t2=perf_counter_ns()
                self.assertEqual(pair_ticks(row,"rear_reach"),pair_ticks(row,"reach_guard"))
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                for key in ("pair_ticks","replay","manual","bounds","oracle","invariants",
                            "flag","envelope_conflicts","physical_envelope_violations",
                            "search_mismatches","non_green_forward_crossings"):
                    self.assertEqual(new["metrics"][key],0,(group,row["index"],key))
                report.append(dict(group=group,index=row["index"],baseline_ns=t1-t0,
                                   candidate_ns=t2-t1,baseline=old,candidate=new))
        self.assertEqual(len(report),8)
        print("LATERAL_REACH_GUARD_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
