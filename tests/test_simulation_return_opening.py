"""Opening search: causal bounded proposal and non-regression comparisons."""
import json
import unittest
from engineering_lab import racecraft_core as core, simulation_coupled as coupled
from engineering_lab import simulation_return_guard as guard
from engineering_lab import simulation_narrow_corridor as narrow
from engineering_lab import simulation_return_opening as opening
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import registry as reg
from test_simulation_independent_trajectory import ROOT

class ReturnOpeningTests(unittest.TestCase):
    def test_stationary_side_gap_search(self):
        for weather in ("dry","wet"):
            for sign in (-1,1):
                for pos in (100000,0):
                    s=core.Snapshot.from_rows(0,1000000,5000,
                        [core.row(1,pos,sign*3000,20000),core.row(2,pos,0,20000)])
                    proposals={1:(20150,0),2:(20000,0)}
                    steps={1:0,2:0};manual=frozenset((2,))
                    d=narrow.requests(s,steps,weather,"green",proposals,manual)
                    self.assertEqual(d[1][1],0)
                    self.assertEqual(guard.blocked_peers(s,steps,d,manual,1,d[1][0]),(2,))
                    a=opening.opening(s,steps,d,manual,1,weather)
                    self.assertIsNotNone(a)
                    self.assertLessEqual(a["hold_ticks"],opening.HOLD_TICKS)
                    lo,hi=coupled.envelope(20000,0,0,weather)
                    self.assertTrue(lo<=a["first_speed"]<=hi)
                    actual=opening.requests(s,steps,weather,"green",proposals,manual)
                    self.assertEqual(actual[1],(a["first_speed"],0))
                    self.assertEqual(actual[2],proposals[2])
                    self.assertEqual(opening.requests(s,steps,weather,"yellow",proposals,manual),
                                     narrow.requests(s,steps,weather,"yellow",proposals,manual))

    def test_independent_opening_episode(self):
        report=[]
        for weather in ("dry","wet"):
            c=suite.case("opening-"+weather,weather,4,5000,
                {1:(100000,20000),2:(100000,20000),3:(800000,20000),4:(1300000,20000)},
                manual=(2,),offsets={1:3000},return_ids=(1,))
            a=opening.evaluate(c["row"],c["width"],c["offsets"])
            self.assertEqual(a["status"],"COMPLETE",a["last"])
            self.assertFalse(any(a["metrics"].values()))
            self.assertEqual(a["trace_sha256"],a["reference_sha256"])
            y=a["last"]["snapshot"]["cars"][0]["lateral_mm"]
            report.append(dict(weather=weather,final_offset=y,final_step=a["last"]["steps"][1],ticks=a["ticks"]))
        print("RETURN_OPENING_INDEPENDENT "+json.dumps(report,sort_keys=True),flush=True)

    def test_frozen_comparison(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        report=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                h=reg.digest(row)
                old=narrow.evaluate(row,manual_contact_mode="record")
                new=opening.evaluate(row,manual_contact_mode="record")
                self.assertEqual(reg.digest(row),h)
                self.assertEqual(new["trace_sha256"],new["reference_sha256"])
                self.assertFalse(any(v for k,v in new["metrics"].items()
                                    if k not in ("contacts","fixed_manual_contacts")))
                def held(a):
                    return [[c["id"],c["lateral_mm"],a["last"]["steps"][c["id"]]]
                            for c in a["last"]["snapshot"]["cars"]
                            if c["lateral_mm"] or a["last"]["steps"][c["id"]]]
                report.append(dict(group=group,index=row["index"],old_ticks=old["ticks"],new_ticks=new["ticks"],
                    old_status=old["status"],new_status=new["status"],old_held=held(old),new_held=held(new),
                    old_contacts=old["metrics"]["contacts"],new_contacts=new["metrics"]["contacts"],
                    metrics=new["metrics"],failure=new["last"].get("failure")))
        self.assertEqual(len(report),8)
        print("RETURN_OPENING_FROZEN "+json.dumps(report,sort_keys=True),flush=True)
        # Preserve all original diagnostic outcomes, including contact counts.
        for a in report:
            self.assertEqual(a["new_ticks"],a["old_ticks"],a)
            self.assertEqual(a["new_contacts"],a["old_contacts"],a)
            self.assertEqual(a["new_status"],a["old_status"],a)

    def test_adverse_comparison(self):
        report=[]
        for c in suite.manifest():
            h=suite.binding(c)
            a=opening.evaluate(c["row"],c["width"],c["offsets"])
            self.assertEqual(suite.binding(c),h)
            self.assertEqual(a["trace_sha256"],a["reference_sha256"])
            self.assertFalse(any(a["metrics"].values()),a)
            report.append(dict(name=c["name"],status=a["status"],ticks=a["ticks"],
                expected=c["expectation"],held=[[v["id"],v["lateral_mm"],a["last"]["steps"][v["id"]]]
                for v in a["last"]["snapshot"]["cars"] if v["lateral_mm"] or a["last"]["steps"][v["id"]]],
                failure=a["last"].get("failure"),nodes=a["max_nodes"]))
        self.assertEqual(len(report),12)
        print("RETURN_OPENING_ADVERSE "+json.dumps(report,sort_keys=True),flush=True)
        for a in report:
            if a["expected"] in ("EMPTY_DOMAIN","FIXED_MANUAL_CONTACT"):
                self.assertEqual(a["status"],a["expected"],a)
                self.assertEqual(a["ticks"],0,a)
            elif a["name"].startswith("narrow-closing-"):
                self.assertEqual(a["ticks"],109,a)
                self.assertEqual(a["status"],"NO_FEASIBLE_DISCRETE_OPTION",a)
            else:
                self.assertEqual(a["ticks"],120,a)
                self.assertEqual(a["status"],"COMPLETE",a)
                if a["name"].startswith("clear-return-"):
                    self.assertEqual(a["held"],[],a)
