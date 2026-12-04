"""B1.2 offline diagnostic: why a nominal plan cannot be renewed.

Observational interception of B1.1 build_plan, preserving its returned
actions and state. Counterfactual probes use only each captured nominal
problem, not the future actual episode. They are offline diagnoses, never
requests to the live controller. A missing witness is inconclusive
outside the finite library. No changes to B1.1 behavior or strict gate.
"""
import argparse
import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
from itertools import combinations
from . import registry as reg
from . import simulation_nominal_joint_planner as b
from . import simulation_temporal_bottleneck as temporal
from . import simulation_joint_trajectory_oracle as geometry
from . import racecraft_core as core
from . import simulation_runner as runner

EXTENDED=140
MODEL="nominal-suffix-counterfactual-v1"

def compact(p,paths,detail):
    result=dict(detail,found=paths is not None,
        horizon=p["ticks"],path_sha256=None,first=None,terminal=None)
    if paths is not None:
        result.update(path_sha256=reg.digest(paths),
            first={i:list(a[1][2:4]) for i,a in paths.items()},
            terminal={i:list(a[-1]) for i,a in paths.items()},
            costs={i:b.path_cost(a) for i,a in paths.items() if i not in p["manual"]})
    return result

def continuation_problem(p,paths,proposals):
    """Rebuild a nominal problem from the terminal joint state.

    Repeat the *original observed* manual speed increment (not a
    future actual command or a saturated final increment).
    """
    weather,flag=p["calendar"][0]
    initial={i:tuple(path[-1]) for i,path in paths.items()}
    q={}
    for i,a in initial.items():
        if i in p["manual"]:
            dv=proposals[i][0]-p["initial"][i][2]
        else:
            throttle,brake=runner.pedals({"control":"automatic"},None,weather)
            n=(6000*throttle-10000*brake)*50
            dv=(abs(n)//1000000)*(1 if n>=0 else -1)
        q[i]=(max(0,min(120000,a[2]+dv)),0)
    return dict(p,initial=initial),q

def terminal_probe(p,paths,proposals):
    tail,q=continuation_problem(p,paths,proposals)
    nextpaths,detail=b.build_plan(tail,q,None)
    # Constant-speed auto continuation is a separate risk probe,
    # not an impossibility certificate. Manual model retains observed dv.
    fixed=b.manual_paths(tail,q)
    coast=dict(fixed)
    for i,a in tail["initial"].items():
        if i in fixed:
            continue
        states=[a]
        for _ in range(tail["ticks"]):
            states.append(geometry.move(states[-1],a[2],0,tail["length"]))
        coast[i]=tuple(states)
    conflicts=[]
    for i,j in combinations(tail["ids"],2):
        hit=geometry.pair_conflict(tail,i,coast[i],j,coast[j],reference=True)
        if hit:
            conflicts.append(hit)
    return dict(continuation=compact(tail,nextpaths,detail),
        coast_first_conflict=min(conflicts,key=lambda x:(x["tick"],x["pair"])) if conflicts else None)

def probe(p,proposals,refpaths,paths,detail):
    # Remove only the nominal lateral cost filter. This is a diagnostic
    # relaxation, never a proposed acceptance criterion.
    unrestricted,ud=b.build_plan(p,proposals,None)
    wide=dict(p,ticks=EXTENDED,calendar=(p["calendar"][0],)*EXTENDED)
    longer,ld=b.build_plan(wide,proposals,None)
    return dict(original=compact(p,paths,detail),
        without_nominal_cost_filter=compact(p,unrestricted,ud),
        extended_without_cost_filter=compact(wide,longer,ld),
        reference_forecast_complete=refpaths is not None,
        original_terminal_probe=terminal_probe(p,paths,proposals) if paths is not None else None,
        extended_terminal_probe=terminal_probe(wide,longer,proposals) if longer is not None else None)

def probe_indices(records):
    if not records:
        return ()
    # First and last attempts, every accepted plan, earliest failed
    # attempt after each accepted plan; retain at most six probes.
    accepted=[i for i,r in enumerate(records) if r["paths"] is not None]
    first_failure=next((i for i,r in enumerate(records)
        if i>(accepted[0] if accepted else -1) and r["paths"] is None),None)
    chosen={0,len(records)-1}
    if first_failure is not None:
        chosen.add(first_failure)
    chosen.update(accepted[:3])
    return tuple(sorted(chosen))

def inspect(name,row,width,offsets,mode):
    digest=reg.digest(row)
    original=b.build_plan;records=[]
    def observe(p,proposals,refpaths):
        paths,detail=original(p,proposals,refpaths)
        records.append(dict(p=deepcopy(p),proposals=dict(proposals),
            refpaths=refpaths,paths=paths,detail=dict(detail)))
        return paths,detail
    with patch.object(b,"build_plan",side_effect=observe):
        frames=list(b.stream(row,width,offsets,mode))
    plain=list(b.stream(row,width,offsets,mode))
    reg.require(frames==plain and reg.digest(row)==digest,"observer changed replay")
    calls=[]
    for f in frames:
        d=next((m["nominal_joint"] for m in f["maneuver_requests"]
            if m.get("nominal_joint") is not None),None)
        if d is not None and "reference_forecast_ticks" in d:
            calls.append(f["tick"])
    reg.require(len(calls)==len(records),"attempt/tick binding")
    attempts=[]
    for tick,r in zip(calls,records):
        p=r["p"]
        attempts.append(dict(tick=tick,initial=p["initial"],
            proposals=r["proposals"],environment=p["calendar"][0],
            **compact(p,r["paths"],r["detail"])))
    probes=[]
    for i in probe_indices(records):
        r=records[i]
        probes.append(dict(tick=calls[i],**probe(**r)))
    final=frames[-1]
    result=dict(name=name,input_sha256=digest,observer_equal=True,
        trace_sha256=reg.digest([reg.digest(f) for f in frames]),
        committed_ticks=sum(f["status"]=="FEASIBLE" for f in frames),
        status=final["status"],failure=final.get("failure"),
        attempts=attempts,probes=probes)
    print("B12_DIAGNOSTIC_CASE "+json.dumps(dict(name=name,
        committed_ticks=result["committed_ticks"],status=result["status"],
        attempts=[dict(tick=a["tick"],found=a["found"],reason=a["reason"])
                  for a in attempts],
        probes=[dict(tick=x["tick"],original=x["original"]["found"],
            unfiltered=x["without_nominal_cost_filter"]["found"],
            extended=x["extended_without_cost_filter"]["found"],
            terminal=x["original_terminal_probe"]) for x in probes]),
        sort_keys=True),flush=True)
    return result

def collect(research):
    cases={name:inspect(name,row,width,offsets,mode)
        for name,row,width,offsets,mode in temporal.critical_cases(research)}
    reg.require(set(cases)==set(temporal.CRITICAL),"coverage")
    return dict(schema=1,model=MODEL,cases=cases,
        release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    reg.publish_once(a.output,collect(a.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
