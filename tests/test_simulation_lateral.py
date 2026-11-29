import json
import unittest
from pathlib import Path
from engineering_lab import simulation_lateral as lat, simulation_monte_carlo as mc
from engineering_lab import simulation_builder as builder, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"

class LateralExperimentTests(unittest.TestCase):
    def test_maneuver_bounds(self):
        steps=lat.maneuver_steps()
        self.assertEqual(sum(steps),lat.TARGET)
        self.assertEqual(steps[-1],0)
        self.assertTrue(all(0<=v<=lat.STEP for v in steps))
        self.assertTrue(all(abs(a-b)<=lat.ACCEL for a,b in zip((0,)+steps,steps)))
        self.assertGreater(lat.HALF_WIDTH-1200,lat.TARGET)

    def test_frozen_ensembles(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for label,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+label+".json"))
            for row in mc.generate(s,cfg):
                x=lat.compare(row); base=x["center"]; old=mc.sample(row)
                self.assertEqual(base["metrics"]["pair_ticks"],old["scores"]["predictive"]["focal_pair_ticks"])
                self.assertEqual(base["metrics"]["onsets"],old["checks"]["predictive"]["new_focal_contacts"])
                self.assertEqual(base["distance_mm"],old["scores"]["predictive"]["distance_mm"])
                self.assertEqual(base["longitudinal_sha256"],old["traces"]["predictive"])
                for k in ("center","reactive","predictive","mirrored"):
                    m=x[k]["metrics"]
                    self.assertEqual(m["ticks"],s["ticks"])
                    for key in ("oracle_mismatches","bound_violations","legacy_center_mismatches","manual_lateral_violations"):
                        self.assertEqual(m[key],0,(label,row["index"],k,key))
                    self.assertEqual(x[k]["distance_mm"],base["distance_mm"])
                    self.assertEqual(x[k]["longitudinal_sha256"],base["longitudinal_sha256"])
                self.assertEqual(x["predictive"]["metrics"],x["mirrored"]["metrics"])
                self.assertEqual(x["predictive"]["lateral_trace_mm"],[-v for v in x["mirrored"]["lateral_trace_mm"]])
                self.assertEqual(x["predictive"],lat.evaluate(row,"predictive"))
                if label=="dry" and row["index"]==2:
                    self.assertEqual(base["metrics"]["pair_ticks"],29)
                    self.assertEqual(base["first_contact"]["tick"],91)
                report.append(dict(group=label,index=row["index"],**{
                    k:dict(metrics=x[k]["metrics"],start_tick=x[k]["start_tick"],
                           clearance_tick=x[k]["clearance_tick"],first_contact=x[k]["first_contact"])
                    for k in ("center","reactive","predictive")}))
        self.assertEqual(len(report),8)
        print("LATERAL_FROZEN_EXPERIMENT "+json.dumps(report,sort_keys=True),flush=True)
