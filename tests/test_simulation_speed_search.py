import json
import random
import unittest
from pathlib import Path
from engineering_lab import simulation_speed_search as search, simulation_coupled as c
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import simulation_lateral as lat, registry as reg
from engineering_lab import racecraft_core as core, racecraft_collision as collision

ROOT=Path(__file__).resolve().parent.parent/"research"

class SpeedSearchTests(unittest.TestCase):
    def test_exhaustive_integer_optimum(self):
        rng=random.Random(20261129);L=1000000
        for _ in range(100):
            x=rng.choice([0,L-100,500000]);y=rng.randint(-3000,3000);z=y+rng.randint(-100,100)
            previous=[(1,x,20000,0,rng.randrange(1000),0,0)]
            for i in range(2,5):
                previous.append((i,(x+rng.randint(-6000,6000))%L,20000,0,0,0,0))
            rows=[tuple(list(a[:3])+[rng.randrange(1000)]+list(a[4:])) for a in previous]
            snap=core.Snapshot.from_rows(0,L,5000,[core.row(a[0],a[1],y if a[0]==1 else 0) for a in previous])
            lo,hi=19950,20050;desired=rng.randint(lo,hi)
            result=search.choose(previous,rows,1,y,z,lo,hi,desired,50,L)
            def key(v):
                hits=c.swept(snap,previous,rows,1,z,v,50,True)
                return len(hits),abs(v-desired),v
            best=min(map(key,range(lo,hi+1)))
            self.assertEqual(result,(best[2],best[0]))
    def test_rear_warning_wrap(self):
        own=(1,100,2000,0,0,0,0)
        self.assertTrue(search.rear_warning([own,(2,990000,5000,0,0,0,0)],1,1000000))
        self.assertFalse(search.rear_warning([own,(2,10100,5000,0,0,0,0)],1,1000000))
    def test_paired_challengers(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for label,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+label+".json"))
            for row in mc.generate(s,cfg):
                baseline=lat.evaluate(row)
                out=dict(group=label,index=row["index"],baseline=baseline["metrics"],
                         baseline_distance=baseline["distance_mm"])
                for variant in ("exact","reserve","precaution"):
                    x=c.evaluate(row,variant=variant)
                    m=x["metrics"]
                    for key in ("replay","invariants","manual","flag","bounds","oracle","search_mismatches","non_green_forward_crossings"):
                        self.assertEqual(m[key],0,(label,row["index"],variant,key))
                    self.assertEqual(x["trace_sha256"],x["reference_sha256"])
                    self.assertEqual(m["ticks"],s["ticks"])
                    out[variant]=x
                report.append(out)
        self.assertEqual(len(report),8)
        print("LATERAL_SPEED_SEARCH_EXPERIMENT "+json.dumps(report,sort_keys=True),flush=True)
