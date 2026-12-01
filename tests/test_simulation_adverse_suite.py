"""Adversarial suite: evidence collection is not release certification."""
import json
import unittest
from time import perf_counter_ns
from engineering_lab import simulation_adverse_suite as suite
from engineering_lab import simulation_multiagent_episode as ep
from engineering_lab import simulation_tactical_policy as tactical
from engineering_lab import simulation_return_guard as guard
from engineering_lab import simulation_runner as runner

def observe(case,policy):
    row=case["row"]
    args=dict(width=case["width"],initial_offsets=case["offsets"],solver="sparse",
              audit="integer",diagnostics=True,fleet_policy=policy)
    t=perf_counter_ns()
    result=ep.evaluate(row,**args)
    elapsed=perf_counter_ns()-t
    frames=list(ep.stream(row,**args))
    states=list(runner.frames(row["scenario"]))
    manual={c["car_id"] for c in row["scenario"]["cars"] if c["control"]=="manual"}
    mismatches=0
    directions={c["car_id"]:[] for c in row["scenario"]["cars"] if c["car_id"] not in manual}
    previous=dict(case["offsets"])
    travel={i:0 for i in directions}
    for f in frames:
        if f["status"]!="FEASIBLE":
            continue
        expected={v[0]:v for v in states[f["tick"]][1]}
        for c in f["snapshot"]["cars"]:
            i=c["id"];y=c["lateral_mm"]
            if i in manual:
                v=expected[i]
                mismatches+=int((c["progress_mm"],c["speed_mm_s"],y,f["remainders"][i])!=(v[1],v[2],0,v[4]))
            else:
                travel[i]+=abs(y-previous.get(i,0))
                previous[i]=y
                dy=f["steps"][i]
                if dy:
                    directions[i].append(1 if dy>0 else -1)
    changes=sum(sum(a!=b for a,b in zip(v,v[1:])) for v in directions.values())
    final={c["id"]:c["lateral_mm"] for c in result["last"]["snapshot"]["cars"]}
    return dict(status=result["status"],ticks=result["ticks"],metrics=result["metrics"],
        nodes=result["max_nodes"],pair_checks=result["pair_checks"],elapsed_ns=elapsed,
        reference_equal=result["trace_sha256"]==result["reference_sha256"],
        independent_manual_mismatches=mismatches,lateral_direction_changes=changes,
        lateral_travel_mm=sum(travel.values()),final_offsets=[[i,final[i]] for i in sorted(final)],
        return_complete=all(final[i]==0 and result["last"]["steps"][i]==0 for i in case["return_ids"]),
        failure=result["last"].get("failure"))

class AdverseSuiteTests(unittest.TestCase):
    def test_manifest_contract(self):
        cases=suite.manifest()
        self.assertEqual(len(cases),12)
        self.assertEqual(len({c["name"] for c in cases}),12)
        self.assertEqual([suite.binding(c) for c in cases],[suite.binding(c) for c in suite.manifest()])
        self.assertEqual({len(c["row"]["scenario"]["cars"]) for c in cases},{4,24})
        self.assertEqual({c["width"] for c in cases},{3000,5000})
        self.assertEqual({c["weather"] for c in cases},{"dry","wet"})

    def test_adverse_comparison(self):
        reports=[]
        for c in suite.manifest():
            digest=suite.binding(c)
            old=observe(c,tactical.requests)
            new=observe(c,guard.requests)
            self.assertEqual(suite.binding(c),digest)
            for a in (old,new):
                self.assertTrue(a["reference_equal"],(c["name"],a))
                self.assertEqual(a["independent_manual_mismatches"],0)
                self.assertFalse(any(a["metrics"].values()),(c["name"],a))
                self.assertLessEqual(a["nodes"],4096)
            expected=c["expectation"]
            if expected=="COMPLETE":
                gate=new["status"]=="COMPLETE" and new["ticks"]==suite.TICKS and new["return_complete"]
            elif expected in ("EMPTY_DOMAIN","FIXED_MANUAL_CONTACT"):
                gate=new["status"]==expected and new["ticks"]==0
                if expected=="EMPTY_DOMAIN":
                    gate=gate and any(x["id"]==1 and x["cause"]=="CAP_BELOW_MINIMUM_SPEED"
                                      for x in new["failure"]["empty"])
                else:
                    gate=gate and new["failure"]["fixed_pairs"]==[[2,3]]
            else:
                gate=new["status"]=="COMPLETE" and new["ticks"]==suite.TICKS
            reports.append(dict(name=c["name"],expected=expected,manifest_sha256=digest,
                width=c["width"],cars=len(c["row"]["scenario"]["cars"]),
                old=old,new=new,case_gate="PASS" if gate else "FAIL"))
        print("ADVERSE_SUITE "+json.dumps(reports,sort_keys=True),flush=True)
        # Required positive/negative controls are hard CI assertions.
        # Stress failures remain explicit separate release blockers.
        for r in reports:
            if r["expected"]!="INVESTIGATE":
                self.assertEqual(r["case_gate"],"PASS",r)
        stress=[r for r in reports if r["expected"]=="INVESTIGATE"]
        print("ADVERSE_RELEASE_GATE "+json.dumps(dict(
            status="PASS" if all(r["case_gate"]=="PASS" for r in stress) else "FAIL",
            stress_cases=len(stress),completed=sum(r["case_gate"]=="PASS" for r in stress),
            blockers=[r["name"] for r in stress if r["case_gate"]!="PASS"],
            promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
