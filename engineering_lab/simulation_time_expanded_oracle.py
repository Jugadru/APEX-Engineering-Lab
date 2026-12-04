"""Stage A2: bounded time-expanded joint lattice, strictly offline.

State includes wrapped progress, lateral displacement, speed, lateral
step and exact sub-mm carry for each car. Fixed actual manual inputs
and calendar are permitted ONLY in this oracle. Search is exact within
the declared finite action domain if exhausted without budget stop.
A1 guides are optional ordering hints AND extra admissible actions;
guided results are not independent discoveries. Never a live policy.
"""
import argparse
import json
from itertools import product
from pathlib import Path
from . import registry as reg
from . import racecraft_core as core
from . import simulation_joint_trajectory_oracle as a1
from . import simulation_joint_trajectory_verify as a1verify
from . import simulation_temporal_bottleneck as temporal
from . import simulation_multiagent_episode as ep
from . import simulation_multiagent as multi
from . import simulation_coupled as coupled
from . import simulation_lateral as lat
from . import simulation_predictive as pred

MODEL="offline-time-expanded-joint-lattice-v1"
BUDGET=20000
UNSEEDED_BUDGET=3000

def actions(p,i,t,state,guide=None,full_integer=False):
    if i in p["manual"]:
        return (a1.manual_action(p,i,t,state),)
    _,y,v,old,_=state
    weather,flag=p["calendar"][t];width=p["width"]-1200
    remaining=p["ticks"]-t-1
    choices=set()
    for dy in range(max(-lat.STEP,old-lat.ACCEL),min(lat.STEP,old+lat.ACCEL)+1):
        ny=y+dy
        stop=ny+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        if abs(ny)>width or abs(stop)>width:
            continue
        # Necessary terminal conditions only, not a sufficiency claim.
        if abs(ny)>remaining*lat.STEP or abs(dy)>remaining*lat.ACCEL:
            continue
        lo,hi=coupled.envelope(v,old,dy,weather)
        hi=min(hi,pred.CAPS[flag])
        if lo>hi:
            continue
        speeds=range(lo,hi+1) if full_integer else (lo,hi,max(lo,min(hi,v)))
        choices.update((speed,dy) for speed in speeds)
        if guide is not None and guide[1]==dy and lo<=guide[0]<=hi:
            choices.add(guide)
    target=ep.target_step(y,old,0)
    return tuple(sorted(choices,key=lambda a:(a!=guide if guide is not None else False,
                         abs(a[1]-target),abs(a[0]-v),a)))

def conflict(p,t,i,a,b,j,c,d,reference=False):
    # A1 pair checker works with a local one-segment calendar.
    local=dict(p,calendar=(p["calendar"][t],))
    return a1.pair_conflict(local,i,(a,b),j,(c,d),reference)

def search(p,budget=BUDGET,guide=None,full_integer=False):
    reg.require(type(budget) is int and 0<budget<=BUDGET,"budget")
    reg.require(2<=len(p["ids"])<=4 and 1<=p["ticks"]<=120,"lattice scope")
    reg.require(not full_integer or p["ticks"]<=2,"full integer tiny scope")
    if guide is not None:
        reg.require(a1.verify(p,guide),"unverified ordering guide")
    ids=tuple(sorted(p["ids"]));start=tuple(p["initial"][i] for i in ids)
    dead=set();expanded=0;checks=0;attempts=0;exhausted=False
    # Budget charges EVERY attempted partial action, including rejected
    # pairs; no unbounded enumeration hidden inside a joint product.
    def visit(t,state):
        nonlocal expanded,checks,attempts,exhausted
        if t==p["ticks"]:
            return (state,) if all(not state[k][1] and not state[k][3]
                    for k,i in enumerate(ids) if i not in p["manual"]) else None
        key=(t,state)
        if key in dead:
            return None
        expanded+=1
        domains=[]
        for k,i in enumerate(ids):
            g=None if guide is None else (guide[i][t+1][2],guide[i][t+1][3])
            domains.append(actions(p,i,t,state[k],g,full_integer))
        order=sorted(range(len(ids)),key=lambda k:(len(domains[k]),ids[k]))
        selected={}
        def joint(depth):
            nonlocal attempts,checks,exhausted
            if depth==len(order):
                nxt=tuple(selected[k] for k in range(len(ids)))
                suffix=visit(t+1,nxt)
                return None if suffix is None else (state,)+suffix
            k=order[depth];i=ids[k]
            for v,dy in domains[k]:
                if attempts>=budget:
                    exhausted=True
                    return None
                attempts+=1
                nxt=a1.move(state[k],v,dy,p["length"])
                ok=True
                for j,peer in selected.items():
                    checks+=1
                    if conflict(p,t,i,state[k],nxt,ids[j],state[j],peer):
                        ok=False;break
                if ok:
                    selected[k]=nxt
                    result=joint(depth+1)
                    del selected[k]
                    if result is not None:
                        return result
                if exhausted:
                    return None
            return None
        result=joint(0)
        if result is None and not exhausted:
            dead.add(key)
        return result
    sequence=visit(0,start)
    paths=None if sequence is None else {i:tuple(s[k] for s in sequence) for k,i in enumerate(ids)}
    if paths is not None:
        reg.require(a1.verify(p,paths),"independent lattice witness rejected")
    return dict(status="WITNESS" if paths is not None else
                "BUDGET_EXHAUSTED" if exhausted else "LATTICE_EXHAUSTED",
                domain="FULL_INTEGER_TINY" if full_integer else "ENDPOINT_CURRENT_SPEED_PLUS_OPTIONAL_GUIDE",
                guided=guide is not None,attempts=attempts,expanded=expanded,
                pair_checks=checks,dead_states=len(dead),budget=budget,
                paths=paths,independent_verified=paths is not None)

def solver_replay(p,paths):
    """Verify exact execution via original one-tick solver, not just geometry."""
    if not a1.verify(p,paths):
        return False
    ids=p["ids"]
    for reference in (False,True):
        snap=core.Snapshot.from_rows(0,p["length"],p["width"],
            [core.row(i,*paths[i][0][:3]) for i in ids])
        steps={i:paths[i][0][3] for i in ids}
        rem={i:paths[i][0][4] for i in ids}
        for t,(weather,flag) in enumerate(p["calendar"]):
            desired={i:(paths[i][t+1][2],paths[i][t+1][3]) for i in ids}
            out=ep.advance(snap,steps,rem,desired,p["manual"],weather,flag,
                reference=reference,solver="sparse",kernel="original",manual_contact_mode="strict")
            if out["status"]!="FEASIBLE" or out["selected"]!=desired:
                return False
            snap=out["snapshot"];steps=out["steps"];rem=out["remainders"]
            for i in ids:
                c=snap.car(i)
                if (c.progress_mm,c.lateral_mm,c.speed_mm_s,steps[i],rem[i])!=paths[i][t+1]:
                    return False
    return True

def pack(p,result):
    out=dict(result)
    paths=out.pop("paths")
    out["witness_sha256"]=None if paths is None else reg.digest(paths)
    out["solver_replay"]=False if paths is None else solver_replay(p,paths)
    if paths is not None:
        out["witness_paths"]=paths
    return out

def collect(research,prior):
    checked=a1verify.verify_report(prior,research)
    reg.require(checked["verified"]==3,"A1 witness prerequisite")
    cases={}
    for name,row,width,offsets,mode in temporal.critical_cases(research):
        digest=reg.digest(row);p=a1.problem(row,width,offsets)
        guide={int(i):tuple(tuple(s) for s in seq)
               for i,seq in prior["cases"][name]["witness_paths"].items()}
        unseeded=pack(p,search(p,UNSEEDED_BUDGET))
        guided=pack(p,search(p,BUDGET,guide))
        reg.require(reg.digest(row)==digest,"input mutation")
        cases[name]=dict(input_sha256=digest,unseeded=unseeded,guided=guided)
        print("STAGE_A2_CASE "+json.dumps(dict(name=name,**{k:{a:b for a,b in v.items()
            if a!="witness_paths"} for k,v in cases[name].items() if k!="input_sha256"}),sort_keys=True),flush=True)
    reg.require(set(cases)==set(temporal.CRITICAL),"critical coverage")
    summary=dict(guided_verified=sum(c["guided"]["independent_verified"] for c in cases.values()),
        guided_solver_replay=sum(c["guided"]["solver_replay"] for c in cases.values()),
        unseeded_verified=sum(c["unseeded"]["independent_verified"] for c in cases.values()),
        unseeded_solver_replay=sum(c["unseeded"]["solver_replay"] for c in cases.values()),
        required=3,promotion="NOT_AUTHORIZED")
    print("STAGE_A2_GATE "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,model=MODEL,a1_report_sha256=reg.digest(prior),cases=cases,summary=summary,
                release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--a1-report",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    reg.publish_once(a.output,collect(a.research,reg.read_json(a.a1_report)))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
