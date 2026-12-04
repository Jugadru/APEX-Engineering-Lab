"""REV4 challenger: observed-yellow preparation; not a sporting release."""
import json
import time
import unittest
from pathlib import Path
from engineering_lab import simulation_coupled as c, simulation_lateral as lat
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"

class YellowPreparationTests(unittest.TestCase):
    def test_frozen_challenger(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        failures=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                baseline=lat.evaluate(row)
                t=time.perf_counter_ns()
                exact=c.evaluate(row,variant="exact")
                exact_ns=time.perf_counter_ns()-t
                t=time.perf_counter_ns()
                candidate=c.evaluate(row,variant="yellow_prepare")
                candidate_ns=time.perf_counter_ns()-t
                m=candidate["metrics"]
                for key in ("replay","invariants","manual","flag","bounds","oracle",
                            "search_mismatches","non_green_forward_crossings","envelope_conflicts","pair_ticks"):
                    if m[key]!=0:
                        failures.append([group,row["index"],key,m[key]])
                if m["global_pair_ticks"]>baseline["metrics"]["global_pair_ticks"]:
                    failures.append([group,row["index"],"global_contact_regression",m["global_pair_ticks"]])
                if m["ticks"]!=s["ticks"] or candidate["trace_sha256"]!=candidate["reference_sha256"]:
                    failures.append([group,row["index"],"trace"])
                report.append(dict(group=group,index=row["index"],exact=exact,candidate=candidate,
                                   exact_ns=exact_ns,candidate_ns=candidate_ns,
                                   baseline_global=baseline["metrics"]["global_pair_ticks"]))
        print("LATERAL_YELLOW_PREPARE_EXPERIMENT "+json.dumps(dict(rows=report,failures=failures),sort_keys=True),flush=True)
        self.assertEqual(len(report),8)
        self.assertEqual(failures,[])
