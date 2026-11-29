"""Independent strip fixtures and pair-level audit; no sporting promotion."""
import json
import unittest
from pathlib import Path
from engineering_lab import simulation_coupled as c, simulation_speed_search as search
from engineering_lab import simulation_monte_carlo as mc, simulation_builder as builder
from engineering_lab import simulation_competition as comp, simulation_events as events
from engineering_lab import simulation_agents as agents, simulation_predictive as pred
from engineering_lab import simulation_foundation as base, registry as reg

ROOT=Path(__file__).resolve().parent.parent/"research"

def fixture(weather="dry",sudden=False):
    length=1000000
    s=dict(schema=1,scenario_id="SCN-INDEPENDENT-REAR",rules="2012-research-v1",
           seed=731,tick_ms=50,ticks=240,track_length_mm=length,
           initial_weather=weather,cars=[],commands=[])
    for ident,pos,v,control in ((1,935000,45000,"manual"),(2,995000,20000,"automatic"),
                                 (3,245000,45000,"manual"),(4,645000,45000,"manual")):
        s["cars"].append(dict(car_id=ident,team_id="A" if ident<3 else "B",
                              progress_mm=pos,speed_mmps=v,control=control))
    ev=[dict(tick=20,kind="flag",value="safety_car")] if sudden else []
    return dict(scenario=s,config=dict(schema=1,focal_car_id=2,calendar=dict(schema=1,events=ev)))

def pair_ticks(row,variant=None):
    s=base.normalize(row["scenario"]);cfg=comp.normalize(row["config"],s)
    focal=cfg["focal_car_id"]
    if variant is None:
        frames=agents.frames(s,events.timeline(s,cfg["calendar"]),
                             (focal,*comp.POLICIES["conservative"]),pred.candidate)
    else:
        frames=c.stream(s,cfg,variant=variant)
    result=set()
    for tick,rows,decisions,hits,state,d in frames:
        if variant is not None:
            hits=[pair for pair in hits if focal not in pair]+d["contacts"]
        result.update((tick-1,*sorted(pair)) for pair in hits)
    return result

class IndependentTrajectoryTests(unittest.TestCase):
    def test_pair_identity_and_frozen_regression(self):
        dry=reg.read_json(ROOT/"simulation-foundation.json")
        wet,_=builder.build(reg.read_json(ROOT/"simulation-builder.json"))
        evidence=[]
        for group,s in (("dry",dry),("wet",wet)):
            cfg=reg.read_json(ROOT/("simulation-monte-carlo-"+group+".json"))
            for row in mc.generate(s,cfg):
                old=pair_ticks(row)
                exact=pair_ticks(row,"yellow_prepare")
                new=pair_ticks(row,"rear_reach")
                self.assertEqual(exact,new)
                self.assertFalse(new-old,(group,row["index"],sorted(new-old)))
                controls={v["car_id"]:v["control"] for v in row["scenario"]["cars"]}
                pairs=sorted({(a,b) for _,a,b in new})
                evidence.append(dict(group=group,index=row["index"],cars=len(controls),
                    original=len(old),candidate=len(new),pairs=[
                        dict(ids=[a,b],controls=[controls[a],controls[b]],
                             count=sum((x,y)==(a,b) for _,x,y in new),
                             first=min(t for t,x,y in new if (x,y)==(a,b)),
                             last=max(t for t,x,y in new if (x,y)==(a,b)),
                             classification="FIXED_MANUAL_AUTHORITY" if controls[a]==controls[b]=="manual"
                             else "UNRESOLVED_NONFOCAL") for a,b in pairs]))
        print("LATERAL_PAIR_IDENTITY "+json.dumps(evidence,sort_keys=True),flush=True)
        self.assertEqual(len(evidence),8)

    def test_independent_strip_cases(self):
        report=[]
        for weather,width in (("dry",5000),("wet",7000),("dry",3000),("wet",3000)):
            row=fixture(weather)
            old=c.evaluate(row,width=width,variant="yellow_prepare")
            new=c.evaluate(row,width=width,variant="rear_reach")
            for result in (old,new):
                self.assertEqual(result["trace_sha256"],result["reference_sha256"])
                for key in ("replay","invariants","manual","flag","bounds","oracle",
                            "search_mismatches","non_green_forward_crossings","envelope_conflicts"):
                    self.assertEqual(result["metrics"][key],0,(weather,width,key))
            report.append(dict(weather=weather,half_width=width,baseline=old,candidate=new))
        # Retain the diagnostic for an unannounced cap, not a safety claim.
        sudden=c.evaluate(fixture("dry",True),variant="rear_reach")
        print("LATERAL_INDEPENDENT_STRIPS "+json.dumps(dict(rows=report,sudden=sudden),sort_keys=True),flush=True)
        for x in report[:2]:
            n=x["candidate"]
            self.assertEqual(n["metrics"]["pair_ticks"],0,x)
            self.assertEqual(n["metrics"]["global_pair_ticks"],0,x)
            self.assertEqual(n["returns"],1,x)
            self.assertEqual(n["final_offset_mm"],0,x)
        narrow=report[2]
        self.assertEqual(narrow["candidate"]["metrics"]["pair_ticks"],0,narrow)
        self.assertEqual(narrow["candidate"]["starts"],0,narrow)
        self.assertGreater(narrow["baseline"]["metrics"]["pair_ticks"],0,narrow)
        # Wet narrow case is a diagnostic under fixed peer motion. Do not
        # require a physically impossible zero-contact result.
        self.assertEqual(report[3]["candidate"]["starts"],0)
        self.assertGreater(sudden["metrics"]["envelope_conflicts"],0)

    def test_rear_target_front_conflict_and_wrap(self):
        rows=[(1,935000,45000,0,0,0,0),(2,995000,20000,0,0,0,0),
              (3,15000,10000,0,0,0,0)]
        v=search.rear_reach_target(rows,2,1000000)
        self.assertEqual(v,10000+(20000-5301)*1000//2500)
        self.assertLess(v,20000)
