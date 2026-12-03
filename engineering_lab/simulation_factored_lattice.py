"""Stage A2.1: unguided factored search over a declared lattice subdomain.

Offline only. No A1 witnesses, reference controller traces, or case-specific
rules are inputs. Fixed future manual commands and calendar are visible
to this diagnostic, never to the eventual causal controller.

Generate bounded lateral schedules and constant speed targets, project each
step into the original A2 unseeded action domain, and use a backward
cap-reachability bound to prevent late braking on the known calendar.
Prune paths that conflict with immutable manual trajectories, then search
the remaining joint assignment exactly. This explores a finite subset of
the unseeded lattice, not all of it. A witness proves existence; exhaustion
outside this subset is inconclusive. No sporting or release promotion.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path
from . import registry as reg
from . import simulation_joint_trajectory_oracle as a1
from . import simulation_time_expanded_oracle as a2
from . import simulation_temporal_bottleneck as temporal
from . import simulation_multiagent_episode as ep
from . import simulation_multiagent as multi
from . import simulation_lateral as lat
from . import simulation_coupled as coupled
from . import simulation_predictive as pred

MODEL="offline-unguided-factored-lattice-v1"
PAIR_BUDGET=50000
DELTAS=(-12000,-8000,-4000,0,4000,8000,12000)
START_TICKS=(0,10,20)
RELEASE_TICKS=tuple(range(10,101,10))

def schedules(ticks):
    yield (0,0,0)
    for side in (-1,1):
        for start in START_TICKS:
            for release in RELEASE_TICKS:
                if start<release<ticks:
                    yield (side,start,release)

def lateral_schedule(p,i,schedule):
    side,start,release=schedule
    _,y,_,dy,_=p["initial"][i]
    width=p["width"]-1200
    steps=[dy]
    for t in range(p["ticks"]):
        target=side*min(lat.TARGET,width) if start<=t<release else 0
        dy=ep.target_step(y,dy,target)
        y+=dy
        stop=y+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        if abs(y)>width or abs(stop)>width:
            return None
        steps.append(dy)
    return tuple(steps) if y==dy==0 else None

def cap_bounds(p,steps):
    """Necessary and sufficient speed upper bounds for fixed lateral steps
    with unrestricted integer longitudinal actions and known calendar.
    For the smaller endpoint/current-speed lattice the bound is necessary
    only; every proposed action is still checked against that lattice.
    """
    upper=[120000]*(p["ticks"]+1)
    for t in range(p["ticks"]-1,-1,-1):
        weather,flag=p["calendar"][t]
        lo,_=coupled.envelope(120000,steps[t],steps[t+1],weather)
        brake=120000-lo
        upper[t]=min(120000,min(pred.CAPS[flag],upper[t+1])+brake)
    return tuple(upper)

def lattice_path(p,i,steps,target):
    upper=cap_bounds(p,steps)
    state=p["initial"][i]
    if state[2]>upper[0]:
        return None
    path=[state]
    for t,(weather,flag) in enumerate(p["calendar"]):
        dy=steps[t+1]
        lo,hi=coupled.envelope(state[2],state[3],dy,weather)
        hi=min(hi,pred.CAPS[flag])
        if lo>hi:
            return None
        # Exactly A2's unguided speed domain, NOT an inserted guide speed.
        speeds={lo,hi,max(lo,min(hi,state[2]))}
        feasible=[v for v in speeds if v<=upper[t+1]]
        if not feasible:
            return None
        goal=min(target,upper[t+1],pred.CAPS[flag])
        v=min(feasible,key=lambda v:(abs(v-goal),abs(v-state[2]),v))
        state=a1.move(state,v,dy,p["length"])
        path.append(state)
    path=tuple(path)
    return path if lattice_member(p,i,path) else None

def lattice_member(p,i,path):
    """Independent domain membership check on every edge."""
    if not a1.validate_path(p,i,path):
        return False
    for t,(a,b) in enumerate(zip(path,path[1:])):
        if (b[2],b[3]) not in a2.actions(p,i,t,a):
            return False
    return True

def targets(p,i):
    initial=p["initial"][i][2]
    # Fixed initial-observation targets only, no baseline or witness profile.
    values={max(0,min(120000,initial+d)) for d in DELTAS}
    values.update(p["initial"][j][2] for j in p["manual"])
    return tuple(sorted(values))

def library(p):
    result={i:(a1.manual_path(p,i),) for i in sorted(p["manual"])}
    counts={i:dict(generated=1,valid_unique=1,manual_rejected=0) for i in result}
    probes=0
    for i in sorted(set(p["ids"])-p["manual"]):
        unique=set();seen=set();generated=0;rejected=0
        for schedule in schedules(p["ticks"]):
            steps=lateral_schedule(p,i,schedule)
            if steps is None:
                continue
            for target in targets(p,i):
                generated+=1
                path=lattice_path(p,i,steps,target)
                if path is None or path in seen:
                    continue
                seen.add(path)
                blocked=False
                for j in sorted(p["manual"]):
                    probes+=1
                    if a1.pair_conflict(p,i,path,j,result[j][0]) is not None:
                        blocked=True
                        break
                if blocked:
                    rejected+=1
                else:
                    unique.add(path)
        result[i]=tuple(sorted(unique,key=lambda path:(
            sum(abs(a[1]) for a in path),
            sum(abs(a[2]-p["initial"][i][2]) for a in path),path)))
        counts[i]=dict(generated=generated,valid_unique=len(unique),
                       manual_rejected=rejected)
    return result,counts,probes

def solve(p,budget=PAIR_BUDGET):
    reg.require(type(budget) is int and 0<budget<=PAIR_BUDGET,"pair budget")
    lib,counts,probes=library(p)
    result=a1.select(p,lib,budget)
    paths=result.pop("paths")
    verified=paths is not None
    if verified:
        reg.require(all(lattice_member(p,i,path) for i,path in paths.items()),
                    "witness outside unguided A2 domain")
    result.update(library=counts,manual_prefilter_checks=probes,
        domain_membership=verified,solver_replay=verified and a2.solver_replay(p,paths),
        witness_sha256=None if not verified else reg.digest(paths),
        scope_status="PASS" if verified else "INCONCLUSIVE",
        promotion="NOT_AUTHORIZED")
    if verified:
        result["witness_paths"]=paths
    return result

def collect(research):
    cases={}
    for name,row,width,offsets,mode in temporal.critical_cases(research):
        digest=reg.digest(row)
        p=a1.problem(row,width,offsets)
        result=solve(p)
        reg.require(reg.digest(row)==digest,"input mutation")
        cases[name]=dict(input_sha256=digest,width=width,ticks=p["ticks"],
            offsets=[[i,y] for i,y in sorted(offsets.items())],**result)
        print("STAGE_A21_CASE "+json.dumps(dict(name=name,**{
            k:v for k,v in cases[name].items() if k!="witness_paths"}),sort_keys=True),flush=True)
    reg.require(set(cases)==set(temporal.CRITICAL),"critical coverage")
    summary=dict(required=3,witnesses=sum(c["independent_verified"] for c in cases.values()),
        domain_verified=sum(c["domain_membership"] for c in cases.values()),
        solver_replay=sum(c["solver_replay"] for c in cases.values()),
        promotion="NOT_AUTHORIZED")
    print("STAGE_A21_GATE "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,model=MODEL,offline_future_inputs=True,
        prior_witness_inputs=False,reference_trace_inputs=False,cases=cases,summary=summary,
        release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def verify_report(report,research):
    reg.require(report["schema"]==1 and report["model"]==MODEL
        and report["offline_future_inputs"] is True
        and report["prior_witness_inputs"] is False
        and report["reference_trace_inputs"] is False
        and report["release_status"]=="BLOCKED"
        and report["promotion"]=="NOT_AUTHORIZED","report scope")
    fixtures={n:(row,width,offsets) for n,row,width,offsets,_ in temporal.critical_cases(research)}
    reg.require(set(report["cases"])==set(fixtures)==set(temporal.CRITICAL),"coverage")
    found=members=replayed=0
    for name,(row,width,offsets) in fixtures.items():
        c=report["cases"][name];p=a1.problem(row,width,offsets)
        reg.require(c["input_sha256"]==reg.digest(row) and c["width"]==width
            and c["ticks"]==p["ticks"] and c["offsets"]==[[i,y] for i,y in sorted(offsets.items())]
            and 0<=c["pair_checks"]<=c["budget"]<=PAIR_BUDGET,"fixture binding")
        if c["status"]=="WITNESS":
            paths={int(i):tuple(tuple(a) for a in path) for i,path in c["witness_paths"].items()}
            reg.require(c["independent_verified"] is True and c["domain_membership"] is True
                and c["scope_status"]=="PASS" and reg.digest(paths)==c["witness_sha256"]
                and a1.verify(p,paths) and all(lattice_member(p,i,path) for i,path in paths.items()),
                "invalid persisted witness")
            replay=a2.solver_replay(p,paths)
            reg.require(replay==c["solver_replay"],"solver replay mismatch")
            found+=1;members+=1;replayed+=int(replay)
        else:
            reg.require(c["status"] in ("LIBRARY_EXHAUSTED","BUDGET_EXHAUSTED")
                and c["scope_status"]=="INCONCLUSIVE" and c["witness_sha256"] is None
                and "witness_paths" not in c and c["independent_verified"] is False
                and c["domain_membership"] is False and c["solver_replay"] is False,
                "unresolved scope")
    result=dict(required=3,witnesses=found,domain_verified=members,
                solver_replay=replayed,promotion="NOT_AUTHORIZED")
    reg.require(report["summary"]==result,"summary binding")
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research",type=Path,default=Path("research"))
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--output",type=Path)
    group.add_argument("--verify",type=Path)
    args=parser.parse_args()
    if args.output is not None:
        reg.publish_once(args.output,collect(args.research))
    else:
        print("STAGE_A21_REPLAY "+json.dumps(verify_report(reg.read_json(args.verify),
            args.research),sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
