"""Stage A1: offline finite joint trajectory library and exact assignment.

The full recorded calendar and manual commands are visible ONLY to this
offline oracle. Enumerate explicit finite motion-primitive schedules,
then search their compatible Cartesian product. This is not exhaustive
over all integer actions, not causal, not a sporting controller, and
not a release gate. A witness is independently replayed with Fraction
sweeps. Exhausted library or budget is INCONCLUSIVE outside that scope.
"""
import argparse
import json
from itertools import combinations, product
from pathlib import Path
from . import racecraft_core as core, racecraft_collision as col
from . import simulation_coupled as coupled, simulation_lateral as lat
from . import simulation_multiagent as multi, simulation_multiagent_episode as ep
from . import simulation_predictive as pred, simulation_agents as agents
from . import simulation_foundation as base, simulation_competition as comp
from . import simulation_events as events, simulation_runner as runner
from . import simulation_temporal_bottleneck as temporal
from . import simulation_cooperative_gap as baseline
from . import registry as reg

MODEL="offline-joint-primitive-library-v1"
SPEED_DELTAS=(-12000,-8000,-4000,0,4000,8000,12000)
RELEASE_TICKS=tuple(range(0,101,10))
DEFAULT_BUDGET=50000

# State: wrapped x, y, speed, lateral step, sub-mm remainder.
def move(state,v,dy,length):
    x,y,_,_,rem=state
    dx,rem=divmod(v*50+rem,1000)
    return ((x+dx)%length,y+dy,v,dy,rem)

def problem(row,width,offsets):
    s=base.normalize(row["scenario"])
    cfg=comp.normalize(row["config"],s)
    reg.require(s["tick_ms"]==50 and 2<=len(s["cars"])<=4,"A1 scope: 2-4 cars at 50 ms")
    ids=tuple(c["car_id"] for c in s["cars"])
    manual=frozenset(c["car_id"] for c in s["cars"] if c["control"]=="manual")
    reg.require(set(offsets)<=set(ids) and all(offsets.get(i,0)==0 for i in manual),"offset roster")
    initial={c["car_id"]:(c["progress_mm"],offsets.get(c["car_id"],0),
                        c["speed_mmps"],0,0) for c in s["cars"]}
    reg.require(all(abs(a[1])<=width-1200 for a in initial.values()),"initial boundary")
    calendar=tuple((w,f) for w,f,_ in events.reference_timeline(s,cfg["calendar"]))
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    return dict(ids=ids,manual=manual,initial=initial,calendar=calendar,commands=commands,
                cars={c["car_id"]:c for c in s["cars"]},length=s["track_length_mm"],
                width=width,ticks=s["ticks"])

def manual_action(p,i,t,state):
    weather,_=p["calendar"][t]
    a,b=runner.pedals(p["cars"][i],p["commands"].get((t,i)),weather)
    n=(6000*a-10000*b)*50
    dv=(abs(n)//1000000)*(1 if n>=0 else -1)
    return max(0,min(120000,state[2]+dv)),0

def manual_path(p,i):
    path=[p["initial"][i]]
    for t in range(p["ticks"]):
        path.append(move(path[-1],*manual_action(p,i,t,path[-1]),p["length"]))
    return tuple(path)

def auto_path(p,i,side,release,delta,speed_profile):
    """Explicit schedule: target a reachable side, then centre, bounded speed.

    Reference speed series or constant initial speed is an offline
    longitudinal target, not an imposed velocity. No actual cap changes.
    This library is intentionally finite; schedules with intermediate
    side switches or independent tick actions are not exhaustive.
    """
    path=[p["initial"][i]]
    width=p["width"]-1200
    for t,(weather,flag) in enumerate(p["calendar"]):
        old=path[-1]
        target=side*min(lat.TARGET,width) if t<release else 0
        dy=ep.target_step(old[1],old[3],target)
        lo,hi=coupled.envelope(old[2],old[3],dy,weather)
        hi=min(hi,pred.CAPS[flag])
        if lo>hi:
            return None
        v=max(lo,min(hi,max(0,min(120000,speed_profile[t]+delta))))
        nxt=move(old,v,dy,p["length"])
        stop=nxt[1]+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        if abs(nxt[1])>width or abs(stop)>width:
            return None
        path.append(nxt)
    return tuple(path) if path[-1][1]==path[-1][3]==0 else None

def validate_path(p,i,path):
    if len(path)!=p["ticks"]+1 or path[0]!=p["initial"][i]:
        return False
    for t,(a,b) in enumerate(zip(path,path[1:])):
        weather,flag=p["calendar"][t];v,dy=b[2],b[3]
        if b!=move(a,v,dy,p["length"]):
            return False
        if i in p["manual"]:
            if (v,dy)!=manual_action(p,i,t,a):
                return False
        else:
            if abs(dy)>lat.STEP or abs(dy-a[3])>lat.ACCEL:
                return False
            lo,hi=coupled.envelope(a[2],a[3],dy,weather)
            stop=b[1]+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
            if not lo<=v<=min(hi,pred.CAPS[flag]) or abs(stop)>p["width"]-1200:
                return False
        if abs(b[1])>p["width"]-1200:
            return False
    return True

def endpoint(a,b):
    # Use exact unwrapped endpoint including integer carry across start line.
    return col.endpoint(a[0]+(b[2]*50+a[4])//1000,b[1])

def pair_conflict(p,i,path,j,other,reference=False):
    """Pairwise hard constraints; independently verify every chosen segment.

    Optimized branch uses conservative periodic broad phase and exact
    contact interval. Reference branch uses boundary-event Fraction
    oracle without broad phase. Non-green no-forward-crossing is exact.
    """
    L=p["length"]
    for t,(a,b,c,d) in enumerate(zip(path,path[1:],other,other[1:])):
        _,flag=p["calendar"][t]
        ea,eb=endpoint(a,b),endpoint(c,d)
        da=ea["progress_mm"]-a[0];db=eb["progress_mm"]-c[0]
        x=c[0]-a[0];dx=db-da
        y=c[1]-a[1];dy=(d[1]-c[1])-(b[1]-a[1])
        near=(min(y,y+dy)<=col.LAT and max(y,y+dy)>=-col.LAT
              and -((-(min(x,x+dx)-col.LONG))//L)<=(max(x,x+dx)+col.LONG)//L)
        if reference or near:
            s=core.Snapshot.from_rows(t,L,p["width"],
                [core.row(i,a[0],a[1],a[2]),core.row(j,c[0],c[1],c[2])])
            check=col.oracle if reference else col.contact
            if check(s,i,j,ea,eb)["contact"]:
                return dict(tick=t,pair=[i,j],kind="CONTACT")
        if flag!="green":
            for u,v,gap,du,dv in ((i,j,x%L,da,db),(j,i,(-x)%L,db,da)):
                if u not in p["manual"] and 0<gap<=agents.RADIUS and du>=gap+dv:
                    return dict(tick=t,pair=[i,j],kind="NON_GREEN_CROSSING")
    return None

def verify(p,paths):
    if set(paths)!=set(p["ids"]):
        return False
    if not all(validate_path(p,i,paths[i]) for i in p["ids"]):
        return False
    if any(paths[i][-1][1] or paths[i][-1][3] for i in p["ids"] if i not in p["manual"]):
        return False
    return all(pair_conflict(p,i,paths[i],j,paths[j],reference=True) is None
               for i,j in combinations(p["ids"],2))

def select(p,library,budget=DEFAULT_BUDGET,method="backtrack"):
    """Exact existence search within the supplied library, bounded pair probes.

    Manual singletons included. Deterministic MRV by static domain size.
    Each tested compatibility cached only for this call. No global cache.
    Brute-force comparison is available for genuinely tiny libraries.
    """
    reg.require(set(library)==set(p["ids"]) and type(budget) is int and budget>0,"search input")
    reg.require(method in ("backtrack","product"),"method")
    ids=tuple(sorted(p["ids"],key=lambda i:(len(library[i]),i)))
    cache={};nodes=0;checks=0;exhausted=False
    def compatible(i,k,j,l):
        nonlocal checks,exhausted
        key=(i,k,j,l) if i<j else (j,l,i,k)
        if key not in cache:
            if checks>=budget:
                exhausted=True
                return False
            checks+=1
            cache[key]=pair_conflict(p,i,library[i][k],j,library[j][l]) is None
        return cache[key]
    def walk(part,depth):
        nonlocal nodes
        if depth==len(ids):
            return dict(part)
        i=ids[depth]
        for k in range(len(library[i])):
            nodes+=1
            if all(compatible(i,k,j,l) for j,l in part.items()):
                part[i]=k
                result=walk(part,depth+1)
                del part[i]
                if result is not None:
                    return result
            if exhausted:
                return None
        return None
    chosen=None
    if method=="backtrack":
        chosen=walk({},0)
    else:
        for ks in product(*(range(len(library[i])) for i in ids)):
            nodes+=1
            part=dict(zip(ids,ks))
            if all(compatible(i,part[i],j,part[j]) for i,j in combinations(ids,2)):
                chosen=part
                break
            if exhausted:
                break
    paths=None if chosen is None else {i:library[i][k] for i,k in sorted(chosen.items())}
    if paths is not None:
        reg.require(verify(p,paths),"independent witness validation failed")
    return dict(status="WITNESS" if paths is not None else
                "BUDGET_EXHAUSTED" if exhausted else "LIBRARY_EXHAUSTED",
                nodes=nodes,pair_checks=checks,budget=budget,paths=paths,
                independent_verified=paths is not None)

def reference_paths(p,frames):
    if len(frames)!=p["ticks"] or any(f["status"]!="FEASIBLE" for f in frames):
        return {}
    paths={i:[p["initial"][i]] for i in p["ids"]}
    for f in frames:
        for c in f["snapshot"]["cars"]:
            i=c["id"]
            paths[i].append((c["progress_mm"],c["lateral_mm"],c["speed_mm_s"],
                             f["steps"][i],f["remainders"][i]))
    return {i:tuple(v) for i,v in paths.items()}

def build_library(p,refs):
    library={};stats={}
    for i in p["ids"]:
        if i in p["manual"]:
            path=manual_path(p,i)
            reg.require(validate_path(p,i,path),"manual path")
            if i in refs:
                reg.require(path==refs[i],"manual reference mismatch")
            library[i]=(path,);stats[i]=dict(generated=1,valid_unique=1)
            continue
        paths=set();generated=0
        if i in refs and refs[i][-1][1]==refs[i][-1][3]==0:
            reg.require(validate_path(p,i,refs[i]),"reference physical path")
            paths.add(refs[i])
        profiles={tuple([p["initial"][i][2]]*p["ticks"])}
        if i in refs:
            profiles.add(tuple(a[2] for a in refs[i][1:]))
        for profile in sorted(profiles):
            for delta in SPEED_DELTAS:
                for side,release in [(0,0)]+[(sign,t) for sign in (-1,1)
                            for t in RELEASE_TICKS if 0<t<p["ticks"]]:
                    generated+=1
                    path=auto_path(p,i,side,release,delta,profile)
                    if path is not None:
                        paths.add(path)
        # Low cumulative displacement, then low speed deviation from initial.
        # Ranking affects first witness only, not the finite search domain.
        library[i]=tuple(sorted(paths,key=lambda a:(sum(abs(x[1]) for x in a),
                        sum(abs(x[2]-p["initial"][i][2]) for x in a),a)))
        stats[i]=dict(generated=generated,valid_unique=len(paths))
    return library,stats

def inspect(name,row,width,offsets,mode,budget):
    digest=reg.digest(row)
    p=problem(row,width,offsets)
    frames=list(baseline.stream(row,width,offsets,manual_contact_mode=mode))
    refs=reference_paths(p,frames)
    library,stats=build_library(p,refs)
    result=select(p,library,budget)
    paths=result.pop("paths")
    if paths is not None:
        result["witness_sha256"]=reg.digest(paths)
        result["witness_paths"]=paths
    else:
        result["witness_sha256"]=None
    reg.require(reg.digest(row)==digest,"input mutation")
    return dict(name=name,input_sha256=digest,width=width,
        offsets=[[i,y] for i,y in sorted(offsets.items())],ticks=p["ticks"],
        library=stats,**result,scope_status="PASS" if paths is not None else "INCONCLUSIVE",
        promotion="NOT_AUTHORIZED")

def collect(research,budget):
    cases={}
    for name,row,width,offsets,mode in temporal.critical_cases(research):
        result=inspect(name,row,width,offsets,mode,budget)
        cases[name]=result
        print("STAGE_A_CASE "+json.dumps({k:v for k,v in result.items()
              if k!="witness_paths"},sort_keys=True),flush=True)
    reg.require(set(cases)==set(temporal.CRITICAL),"critical coverage")
    report=dict(schema=1,model=MODEL,offline_future_inputs=True,
        cases=cases,stage_a_status="INCONCLUSIVE" if any(c["status"]!="WITNESS" for c in cases.values())
            else "WITNESSES_FOUND_PENDING_REVIEW",
        release_status="BLOCKED",promotion="NOT_AUTHORIZED")
    print("STAGE_A_GATE "+json.dumps(dict(status=report["stage_a_status"],
        cases={n:c["status"] for n,c in cases.items()},verified=sum(c["independent_verified"] for c in cases.values()),
        promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research",type=Path,default=Path("research"))
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--budget",type=int,default=DEFAULT_BUDGET)
    args=parser.parse_args()
    reg.require(0<args.budget<=DEFAULT_BUDGET,"bounded pair search budget")
    reg.publish_once(args.output,collect(args.research,args.budget))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
