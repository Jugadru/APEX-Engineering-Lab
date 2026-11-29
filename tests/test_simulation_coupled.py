import json
import unittest
from pathlib import Path
from engineering_lab import simulation_coupled as c, simulation_lateral as lat
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"

class CoupledTests(unittest.TestCase):
    def test_envelope(self):
        self.assertEqual(c.envelope(20000,0,0,"dry"),(19500,20300))
        self.assertEqual(c.envelope(20000,0,0,"wet"),(19700,20200))
        a,b=c.envelope(20000,0,5,"wet")
        self.assertGreater(a,19700);self.assertLess(b,20200)
    def test_return_and_narrow_track(self):
        m=c.Maneuver()
        for _ in c.PROFILE:m.advance(True,False,"green")
        self.assertEqual((m.offset,m.step,m.phase),(3000,0,"hold"))
        for _ in range(10):m.advance(False,False,"green")
        self.assertEqual(m.offset,3000)
        m.advance(False,True,"yellow");self.assertEqual(m.phase,"hold")
        for _ in c.PROFILE:m.advance(False,True,"green")
        self.assertEqual((m.offset,m.step,m.phase,m.returns),(0,0,"done",1))
        self.assertEqual(m.advance(True,True,"green"),0)
        narrow=c.Maneuver(width=3000);self.assertEqual(narrow.advance(True,True,"green"),0)
    def test_periodic_return_projection(self):
        def row(i,x,v):return (i,x,v,0,0,0,0)
        self.assertFalse(c.return_clear([row(1,999000,20000),row(2,1000,20000)],1,1000000))
        self.assertFalse(c.return_clear([row(1,10000,20000),row(2,40000,5000)],1,1000000))
        self.assertTrue(c.return_clear([row(1,10000,20000),row(2,40000,20000)],1,1000000))
    def test_frozen_ensemble(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for label,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+label+".json"))
            for row in mc.generate(s,cfg):
                x=c.evaluate(row);mirror=c.evaluate(row,-1)
                old=lat.evaluate(row)
                for v in (x,mirror):
                    self.assertEqual(v["trace_sha256"],v["reference_sha256"])
                    self.assertEqual(v["metrics"]["ticks"],s["ticks"])
                    for key in ("replay","invariants","manual","flag","bounds","oracle","non_green_forward_crossings"):
                        self.assertEqual(v["metrics"][key],0,(label,row["index"],key))
                self.assertEqual(x["metrics"],mirror["metrics"])
                self.assertEqual(x["distance_mm"],mirror["distance_mm"])
                self.assertEqual(x["final_offset_mm"],-mirror["final_offset_mm"])
                # Outcomes are retained even when the candidate is inferior.
                report.append(dict(group=label,index=row["index"],baseline=old["metrics"],
                    baseline_distance=old["distance_mm"],candidate=x))
        self.assertEqual(len(report),8)
        print("LATERAL_COUPLED_EXPERIMENT "+json.dumps(report,sort_keys=True),flush=True)
