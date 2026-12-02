"""Offline per-car early-return interventions, never a deployed ID policy.

Preserve the baseline and fixed dv150-nominal candidate. Compare all
subsets of eligible automatic cars in the six two-auto sandwich and
transition cases. Eligibility is fixed before each episode; no future
state, case name or result is supplied to a driving decision. Identity
selection is an experimental intervention, not an acceptable production
policy. Report cross-car effects, not just summed offsets.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path
from . import simulation_cooperative_gap as baseline
from . import simulation_rear_forecast_sensitivity as sweep
from . import simulation_rear_forecast_holdout as holdout
from . import simulation_multiagent_episode as ep
from . import registry as reg

class Intervention(sweep.ForecastController):
    def __init__(self,allowed):
        super().__init__(holdout.DV,holdout.CAP)
        self.allowed=frozenset(allowed)

    def early_eligible(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        return ident in self.allowed

def subsets(ids):
    ids=tuple(sorted(ids))
    return [part for n in range(len(ids)+1) for part in combinations(ids,n)]

def cases(research):
    for c in sweep.cases(research):
        if c[0].startswith("sandwich-wrap-"):
            yield c
    for c in holdout.holdout_cases():
        if "two-auto-transition" in c["name"]:
            yield c["name"],c["row"],c["width"],c["offsets"],"strict"

def physical(frame):
    return {k:frame[k] for k in ("tick","status","snapshot","steps","remainders","metrics")}

def car_state(frame,i):
    return (next(c for c in frame["snapshot"]["cars"] if c["id"]==i),
            frame["steps"][i],frame["remainders"][i])

def first_difference(a,b,i):
    return next((x["tick"] for x,y in zip(a,b) if car_state(x,i)!=car_state(y,i)),None)

def stream(row,width,offsets,mode,allowed,reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",audit="integer",
        kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=lambda:Intervention(allowed),manual_contact_mode=mode)

def evaluate(row,width,offsets,mode,allowed):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",audit="integer",
        kernel="original",diagnostics=True,fleet_policy_factory=lambda:Intervention(allowed),
        manual_contact_mode=mode)

def summarize(frames,base,ids):
    result=[]
    for i in ids:
        requests=[(f["tick"],next(a for a in f["maneuver_requests"] if a["id"]==i))
                  for f in frames]
        active=[t for t,a in requests if a["early_shield_active"]]
        first=active[0] if active else None
        last=car_state(frames[-1],i)
        result.append(dict(id=i,first_early_active=first,early_active_ticks=len(active),
            first_physical_difference=first_difference(frames,base,i),
            final_offset_mm=last[0]["lateral_mm"],final_step=last[1]))
    return result

def inspect(name,row,width,offsets,mode):
    digest=reg.digest(row)
    ids=tuple(sorted(c["car_id"] for c in row["scenario"]["cars"] if c["control"]=="automatic"))
    reg.require(len(ids)==2,"two automatic intervention scope")
    a=baseline.evaluate(row,width,offsets,manual_contact_mode=mode)
    base=list(baseline.stream(row,width,offsets,manual_contact_mode=mode))
    reg.require(a["trace_sha256"]==a["reference_sha256"],"baseline replay")
    all_candidate=sweep.evaluate(row,width,offsets,mode,holdout.DV,holdout.CAP)
    reports=[]
    for allowed in subsets(ids):
        b=evaluate(row,width,offsets,mode,allowed)
        frames=list(stream(row,width,offsets,mode,allowed))
        if not allowed:
            reg.require([physical(f) for f in frames]==[physical(f) for f in base],
                        "no early intervention changed baseline physics")
        if allowed==ids:
            reg.require(b==all_candidate,"full intervention differs from fixed candidate")
        comparison=sweep.comparison(name,row,digest,a,b)
        gate=holdout.individual_gate([comparison])
        drivers=summarize(frames,base,ids)
        # Identify the physical difference in a car whose novel early
        # plans were disabled. Ordinary plans remain available to it.
        spillover=[d for d in drivers if d["id"] not in allowed and
                   d["first_physical_difference"] is not None]
        reg.require(all(d["first_early_active"] is None for d in drivers if d["id"] not in allowed),
                    "intervention leaked")
        reports.append(dict(allowed=list(allowed),comparison=comparison,
                            gate=gate,drivers=drivers,spillover=spillover))
    return dict(name=name,input_sha256=digest,variants=reports,promotion="NOT_AUTHORIZED")

def collect(research):
    rows=[]
    for c in cases(research):
        result=inspect(*c)
        rows.append(result)
        print("RETURN_INTERVENTION "+json.dumps(result,sort_keys=True),flush=True)
    reg.require(len(rows)==6 and len({r["name"] for r in rows})==6,"intervention coverage")
    summary={r["name"]:[dict(allowed=v["allowed"],ticks=v["comparison"]["new_ticks"],
          held=v["comparison"]["new_held"],individual=v["gate"]["individual_nonregression"],
          improvement=v["gate"]["individual_improvement"],drivers=v["drivers"],
          spillover=v["spillover"]) for v in r["variants"]] for r in rows}
    print("RETURN_INTERVENTION_SUMMARY "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,scope="OFFLINE_CAUSAL_ELIGIBILITY_INTERVENTION",
                cases=rows,summary=summary,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research",type=Path,default=Path("research"))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    reg.publish_once(args.output,collect(args.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
