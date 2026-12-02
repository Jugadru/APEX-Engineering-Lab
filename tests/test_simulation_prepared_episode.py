"""Full-frame equivalence against the uncached planner; no timing threshold."""
import json
import unittest
from functools import partial
from time import perf_counter_ns
from unittest.mock import patch
from engineering_lab import simulation_persistent_maneuver as pm
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT
from test_simulation_persistent_maneuver import isolated

class PreparedEpisodeTests(unittest.TestCase):
    def test_full_stream_equivalence(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        cases=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                cases.append((group+"-"+str(row["index"]),row,5000,{},"record"))
        for c in suite.manifest():
            cases.append((c["name"],c["row"],c["width"],c["offsets"],"strict"))
        for weather in ("dry","wet"):
            c=isolated(weather)
            cases.append(("isolated-"+weather,c["row"],5000,c["offsets"],"strict"))
        original=pm.plan
        report=[]
        for name,row,width,offsets,mode in cases:
            digest=reg.digest(row)
            with patch.object(pm,"plan",partial(original,prepared=False)):
                t=perf_counter_ns()
                a=list(pm.stream(row,width,offsets,manual_contact_mode=mode))
                ta=perf_counter_ns()-t
            t=perf_counter_ns()
            b=list(pm.stream(row,width,offsets,manual_contact_mode=mode))
            tb=perf_counter_ns()-t
            self.assertEqual(a,b,name)
            self.assertEqual(reg.digest(row),digest)
            report.append(dict(name=name,frames=len(a),old_ns=ta,new_ns=tb,
                               trace_sha256=reg.digest(a),equal=True))
        self.assertEqual(len(report),22)
        print("PREPARED_EPISODE_EQUIVALENCE "+json.dumps(report,sort_keys=True),flush=True)
