"""B1.9 offline recovery feasibility from actually visited B1.4 states.

The remaining episode's recorded commands and environment are permitted
ONLY here, never in a controller. Separate necessary lateral reachability
bounds from a finite joint trajectory witness search. Compare focal-only
repair against frozen other paths with coordinated joint repair. A missing
witness is not a proof of infeasibility outside the finite library.
"""
import argparse
import json
from pathlib import Path
from . import registry as reg
from . import simulation_nominal_joint_neutralization as reference
from . import simulation_joint_trajectory_oracle as a1
from . import simulation_time_expanded_oracle as a2
from . import simulation_factored_lattice as factored
from . import simulation_temporal_bottleneck as temporal
from . import simulation_rear_forecast_holdout as holdout
from . import simulation_lateral as lat

MODEL="offline-visited-state-recovery-v1"
PAIR_BUDGET=50000

def displacement_bounds(step,ticks):
    """Necessary relaxed displacement bounds to reach final step zero.

    Every intermediate step is bounded by initial acceleration reach,
    terminal braking reach and maximum lateral speed. The sum of the
    bounds ignores obstacles, track limits and longitudinal dynamics.
    All quantities are exact integers; no numerical tolerance.
    """
    reg.require(type(ticks) is int and ticks>=0,"ticks")
    if abs(step)>lat.STEP or abs(step)>lat.ACCEL*ticks:
        return None
    lo=hi=0
    for k in range(1,ticks+1):
        lo+=max(-lat.STEP,step-lat.ACCEL*k,-lat.ACCEL*(ticks-k))
        hi+=min(lat.STEP,step+lat.ACCEL*k,lat.ACCEL*(ticks-k))
    return lo,hi

def relaxed_possible(y,step,ticks):
    bounds=displacement_bounds(step,ticks)
    return bounds is not None and bounds[0]<=-y<=bounds[1]

def earliest_lower_bound(y,step,max_ticks=160):
    return next((t for t in range(max_ticks+1)
                 if relaxed_possible(y,step,t)),None)

def suffix_problem(p,paths,tick):
    reg.require(0<=tick<=p["ticks"],"suffix start")
    return dict(p,ticks=p["ticks"]-tick,calendar=p["calendar"][tick:],
        initial={i:paths[i][tick] for i in p["ids"]},
        commands={(t-tick,i):c for (t,i),c in p["commands"].items() if t>=tick})

def checkpoints(p):
    n=p["ticks"]
    selected={0,n,max(0,n-1),max(0,n-5),max(0,n-10)}
    selected.update(range(0,n,20))
    for t in range(1,n):
        if p["calendar"][t]!=p["calendar"][t-1]:
            selected.update(k for k in (t-1,t,t+1) if 0<=k<=n)
    return tuple(sorted(selected))

def summarize_search(p,result):
    result=dict(result)
    paths=result.pop("paths")
    result["witness_sha256"]=None if paths is None else reg.digest(paths)
    result["solver_replay"]=False if paths is None else a2.solver_replay(p,paths)
    if paths is not None:
        reg.require(result["solver_replay"],"witness solver replay")
        result["witness_paths"]=paths
        result["settled_tick"]={i:max((t+1 for t,a in enumerate(path)
                      if a[1] or a[3]),default=0)
                      for i,path in paths.items() if i not in p["manual"]}
    return result

def probe(p,refs,tick,focal,decision):
    q=suffix_problem(p,refs,tick)
    autos=tuple(i for i in q["ids"] if i not in q["manual"])
    remaining=q["ticks"]
    bounds={i:dict(offset=q["initial"][i][1],step=q["initial"][i][3],
        lower_bound=earliest_lower_bound(q["initial"][i][1],q["initial"][i][3]),
        relaxed_possible=relaxed_possible(q["initial"][i][1],q["initial"][i][3],remaining))
        for i in autos}
    out=dict(tick=tick,remaining=remaining,initial=q["initial"],bounds=bounds,
        observed_decision=decision,weather_flag=q["calendar"][0] if remaining else None)
    if any(not x["relaxed_possible"] for x in bounds.values()):
        return dict(out,status="NECESSARY_LATERAL_BOUND_FAIL",joint=None,focal_only=None)
    if remaining==0:
        return dict(out,status="ALREADY_SETTLED",joint=None,focal_only=None)
    recorded={i:refs[i][tick:] for i in q["ids"]}
    for i in q["manual"]:
        reg.require(a1.manual_path(q,i)==recorded[i],"manual suffix binding")
    lib,counts,prefilter=factored.library(q)
    # Include verified, centred recorded auto continuations as additional
    # finite candidates. These are explicitly hindsight guides.
    for i in autos:
        path=recorded[i]
        if path[-1][1]==path[-1][3]==0 and a1.validate_path(q,i,path):
            lib[i]=tuple(dict.fromkeys(lib[i]+(path,)))
    joint=summarize_search(q,a1.select(q,lib,PAIR_BUDGET))
    # Fix all non-focal cars to the recorded trajectory. This is
    # stricter than coordinated recovery, not a claim of necessity.
    others=tuple(i for i in autos if i!=focal)
    if any(recorded[i][-1][1] or recorded[i][-1][3] for i in others):
        single=dict(status="OTHER_AUTO_NOT_SETTLED",solver_replay=False)
    else:
        single_lib=dict(lib)
        for i in others:
            reg.require(a1.validate_path(q,i,recorded[i]),"recorded peer path")
            single_lib[i]=(recorded[i],)
        single=summarize_search(q,a1.select(q,single_lib,PAIR_BUDGET))
    return dict(out,status="JOINT_WITNESS" if joint["solver_replay"] else "INCONCLUSIVE",
        library=counts,manual_prefilter_checks=prefilter,joint=joint,focal_only=single)


def first_difference(a,b):
    """Index of first mismatch, including a length mismatch."""
    for k,(x,y) in enumerate(zip(a,b)):
        if x!=y:
            return k
    return min(len(a),len(b)) if len(a)!=len(b) else None


def dense_bounds(p,refs,focal):
    """Offline only: exact per-tick relaxed lower bound and slack.
    
    Positive slack is not a safety certificate. First negative slack
    is a necessary-bound failure on the visited trace, not a claim
    about all counterfactual trajectories.
    """
    autos=tuple(sorted(set(p["ids"])-p["manual"]))
    reg.require(focal in autos,"focal auto")
    timeline=[]
    for tick in range(p["ticks"]+1):
        remaining=p["ticks"]-tick
        cars={}
        for i in autos:
            _,y,_,step,_=refs[i][tick]
            lower=earliest_lower_bound(y,step)
            possible=relaxed_possible(y,step,remaining)
            cars[i]=dict(offset=y,step=step,lower_bound=lower,
                         slack=None if lower is None else remaining-lower,
                         relaxed_possible=possible)
        timeline.append(dict(tick=tick,remaining=remaining,cars=cars))
    first_fail={i:next((r["tick"] for r in timeline
                          if not r["cars"][i]["relaxed_possible"]),None)
                for i in autos}
    first_motion={i:next((r["tick"] for r in timeline
                          if r["cars"][i]["offset"] or r["cars"][i]["step"]),None)
                  for i in autos}
    return dict(timeline=timeline,first_bound_fail=first_fail,
                first_lateral_motion=first_motion,
                first_fleet_bound_fail=next((r["tick"] for r in timeline
                     if any(not x["relaxed_possible"] for x in r["cars"].values())),None))


def nominal_witness_audit(q,paths,recorded):
    """Counterfactual attribution, NOT a causal planner or safety certificate.
    
    Keep the offline automatic witness, but replace the manual trajectories
    by the same repeated current speed increment used by B1.4 and hold
    weather/flag constant. The actual remaining length is used for audit
    alignment only. Report independent causes, not a causal proof.
    """
    from itertools import combinations
    from . import simulation_nominal_joint_planner as nominal
    reg.require(q["ticks"]>0,"nonempty witness")
    reg.require(a1.verify(q,paths),"invalid offline witness")
    n=q["ticks"]
    env=q["calendar"][0]
    forecast=dict(q,calendar=(env,)*n)
    proposals={i:a1.manual_action(q,i,0,q["initial"][i])
               for i in sorted(q["manual"])}
    predicted=nominal.manual_paths(forecast,proposals)
    autos=tuple(sorted(set(q["ids"])-q["manual"]))
    combined={i:paths[i] for i in autos}
    combined.update(predicted)
    manual_divergence={i:first_difference(predicted[i],paths[i])
                       for i in sorted(predicted)}
    auto_invalid={}
    for i in autos:
        path=paths[i]
        auto_invalid[i]=next((t for t in range(n)
            if not a1.validate_path(dict(forecast,ticks=1,calendar=(env,),
                      initial={i:path[t]}),i,path[t:t+2])),None)
    conflicts=[]
    for i,j in combinations(sorted(q["ids"]),2):
        hit=a1.pair_conflict(forecast,i,combined[i],j,combined[j],reference=True)
        if hit is not None:
            conflicts.append(hit)
    conflicts.sort(key=lambda hit:(hit["tick"],hit["pair"],hit["kind"]))
    return dict(scope="OFFLINE_ALIGNED_NOMINAL_COUNTERFACTUAL",
        first_environment_divergence=first_difference(q["calendar"],forecast["calendar"]),
        first_manual_state_divergence=manual_divergence,
        first_auto_invalid_edge=auto_invalid,
        first_nominal_pair_conflict=conflicts[0] if conflicts else None,
        nominal_compatible=not conflicts and all(v is None for v in auto_invalid.values()),
        first_auto_action_change={i:first_difference(
            tuple((s[2],s[3]) for s in paths[i][1:]),
            tuple((s[2],s[3]) for s in recorded[i][1:])) for i in autos})


def inspect(name,row,width,offsets,mode,focal):
    digest=reg.digest(row)
    p=a1.problem(row,width,offsets)
    frames=list(reference.stream(row,width,offsets,mode))
    reg.require(len(frames)==p["ticks"] and all(f["status"]=="FEASIBLE" for f in frames),
                "expected complete reference")
    replay=list(reference.stream(row,width,offsets,mode,reference=True))
    reg.require(frames==replay and reg.digest(row)==digest,"reference binding")
    refs=a1.reference_paths(p,frames)
    reg.require(set(refs)==set(p["ids"]),"recorded paths")
    observations=[]
    for t in checkpoints(p):
        decision=None
        if t<len(frames):
            decision=next((m["nominal_joint"] for m in frames[t]["maneuver_requests"]
                if m.get("nominal_joint") is not None),None)
        observations.append(probe(p,refs,t,focal,decision))
    dense=dense_bounds(p,refs,focal)
    counterfactuals=[]
    for observation in observations:
        tick=observation["tick"]
        for kind in ("joint","focal_only"):
            result=observation[kind]
            if result and result.get("solver_replay"):
                q=suffix_problem(p,refs,tick)
                recorded={i:refs[i][tick:] for i in p["ids"]}
                evidence=nominal_witness_audit(q,result["witness_paths"],recorded)
                counterfactuals.append(dict(tick=tick,kind=kind,**evidence))
    print("B191_DENSE "+json.dumps(dict(name=name,
        first_bound_fail=dense["first_bound_fail"],
        first_lateral_motion=dense["first_lateral_motion"],
        first_fleet_bound_fail=dense["first_fleet_bound_fail"],
        counterfactuals=counterfactuals),sort_keys=True),flush=True)
    compact=[]
    for x in observations:
        compact.append(dict(tick=x["tick"],remaining=x["remaining"],
            status=x["status"],focal_bound=x["bounds"][focal],
            joint=None if x["joint"] is None else x["joint"]["status"],
            focal_only=None if x["focal_only"] is None else x["focal_only"]["status"],
            decision=None if x["observed_decision"] is None else x["observed_decision"]["reason"]))
    print("B19_VISITED_CASE "+json.dumps(dict(name=name,focal=focal,
        checkpoints=compact),sort_keys=True),flush=True)
    return dict(name=name,focal=focal,input_sha256=digest,reference_replay=True,
        reference_trace_sha256=reg.digest([reg.digest(f) for f in frames]),
        observations=observations,dense=dense,nominal_counterfactuals=counterfactuals)

def collect(research):
    fixtures=[(name,row,width,offsets,mode,2)
              for name,row,width,offsets,mode in temporal.critical_cases(research)
              if name=="dry-2"]
    fixtures.extend((c["name"],c["row"],c["width"],c["offsets"],"strict",1)
        for c in holdout.holdout_cases() if c["name"].startswith("holdout-two-auto-transition-wet-"))
    reg.require(len(fixtures)==3 and len({x[0] for x in fixtures})==3,"coverage")
    cases={f[0]:inspect(*f) for f in fixtures}
    summary={}
    for name,c in cases.items():
        obs=c["observations"]
        summary[name]=dict(checkpoints=len(obs),
            joint_witness_ticks=[x["tick"] for x in obs if x["joint"] and x["joint"]["solver_replay"]],
            focal_witness_ticks=[x["tick"] for x in obs if x["focal_only"] and x["focal_only"]["solver_replay"]],
            necessary_bound_fail_ticks=[x["tick"] for x in obs if x["status"]=="NECESSARY_LATERAL_BOUND_FAIL"],
            inconclusive_ticks=[x["tick"] for x in obs if x["status"]=="INCONCLUSIVE"])
    print("B19_VISITED_SUMMARY "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,model=MODEL,scope="OFFLINE_HINDSIGHT_ONLY",cases=cases,
        summary=summary,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    reg.publish_once(a.output,collect(a.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
