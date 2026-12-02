"""Offline temporal diagnosis of frozen cooperative-gap trajectories.

Observational hooks do not alter requests. Search a finite constant-target
lattice on actual visited states; no future data enters the controller.
The fixed-peer replay is a counterfactual against recorded peer motions,
not a joint rollout, proof of online knowledge or universal impossibility.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from . import simulation_cooperative_gap as gap
from . import simulation_persistent_maneuver as pm
from . import simulation_multiagent_episode as ep
from . import simulation_return_guard as guard
from . import simulation_coupled as coupled
from . import simulation_multiagent as multi
from . import simulation_lateral as lat
from . import simulation_predictive as pred
from . import simulation_events as events
from . import simulation_foundation as base
from . import simulation_competition as comp
from . import simulation_monte_carlo as mc, simulation_builder as builder
from . import simulation_adverse_suite as suite, registry as reg
from . import racecraft_core as core, racecraft_collision as col

DELTAS=(-16000,-12000,-8000,-4000,0,4000,8000,12000,16000)
CRITICAL={"dry-2":(2,),"sandwich-wrap-dry":(1,4),"sandwich-wrap-wet":(1,4)}

class Observer(gap.Controller):
    def __init__(self,ids):
        super().__init__()
        self.ids=frozenset(ids)
        self.observations={}

    def observe_return(self,snapshot,steps,desired,manual,ident,weather,flag,reservations,old):
        if ident in self.ids:
            self.observations[(snapshot.tick,ident)]=dict(snapshot=snapshot,
                steps=dict(steps),desired=dict(desired),manual=manual,weather=weather,
                flag=flag,reservations=dict(reservations),old=old,attempts=[])

    def plan_return(self,snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold):
        result=super().plan_return(snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold)
        obs=self.observations.get((snapshot.tick,ident))
        if obs is not None:
            obs["attempts"].append(dict(target=target,allow_hold=allow_hold,
                accepted_hold=None if result is None else result[0]))
        return result

def rollout_lattice(obs,ident):
    s=obs["snapshot"];car=s.car(ident);step=obs["steps"][ident]
    targets={max(0,min(pred.CAPS["green"],car.speed_mm_s+d)) for d in DELTAS}
    targets.add(obs["desired"][ident][0])
    if obs["old"] is not None:
        targets.add(obs["old"].target)
    holds=range(0,pm.HOLD_TICKS+1,pm.HOLD_SAMPLE) if step==0 else (0,)
    for hold in holds:
        for target in sorted(targets):
            path=pm.trajectory(car,step,target,obs["weather"],hold,s.half_width_mm-1200)
            yield target,hold,path

def fixed_peer_check(obs,ident,path,frames,calendar):
    """Exact physical and pair sweep check against frozen future peer traces.

    Check only green ticks, actual recorded weather, integer remainders,
    boundary stopping guard and all peer pairs involving the deviating car.
    The centre must be reached inside the recorded horizon. Check available
    reserve up to the end; report whether the full reserve was witnessed.
    """
    tick=obs["snapshot"].tick
    center=len(path)-1-guard.RESERVE_TICKS
    if tick+center>len(frames):
        return "CENTRE_AFTER_HORIZON"
    n=min(len(path)-1,len(frames)-tick)
    if any(calendar[t][1]!="green" or frames[t]["status"]!="FEASIBLE"
           for t in range(tick,tick+n)):
        return "FLAG_OR_FAILED_FRAME"
    initial=obs["snapshot"];car=initial.car(ident)
    x=car.progress_mm;y=car.lateral_mm;v=car.speed_mm_s;dy=obs["steps"][ident]
    rem=frames[tick-1]["remainders"][ident] if tick else 0
    L=initial.length_mm;w=initial.half_width_mm
    for k in range(n):
        t=tick+k;_,ny,nv,ndy=path[k+1]
        weather=calendar[t][0]
        if abs(ndy-dy)>lat.ACCEL or abs(ndy)>lat.STEP:
            return "LATERAL_ACCEL"
        lo,hi=coupled.envelope(v,dy,ndy,weather)
        stop=ny+(1 if ndy>=0 else -1)*multi.stopping_distance(ndy)
        if not lo<=nv<=hi or ny!=y+ndy or abs(ny)>w-1200 or abs(stop)>w-1200:
            return "PHYSICAL_OR_BOUNDARY"
        dx,rem=divmod(nv*50+rem,1000)
        prior=initial.cars if k==0 else core.Snapshot.from_rows(t,L,w,frames[t-1]["snapshot"]["cars"]).cars
        following={q["id"]:q for q in frames[t]["snapshot"]["cars"]}
        rows=[core.row(ident,x,y,v)]+[core.row(q.id,q.progress_mm,q.lateral_mm,q.speed_mm_s)
                                      for q in prior if q.id!=ident]
        s=core.Snapshot.from_rows(t,L,w,rows)
        a=col.endpoint(x+dx,ny)
        for q in s.cars:
            if q.id==ident:
                continue
            new=following[q.id]
            qdx=(new["progress_mm"]-q.progress_mm)%L
            b=col.endpoint(q.progress_mm+qdx,new["lateral_mm"])
            if col.oracle(s,ident,q.id,a,b)["contact"]:
                return "RECORDED_PEER_CONTACT"
        x=(x+dx)%L;y=ny;v=nv;dy=ndy
    return "FULL_RESERVE" if n==len(path)-1 else "CENTRE_ONLY"

def scan(obs,ident,frames,calendar):
    s=obs["snapshot"];tick=s.tick;car=s.car(ident)
    blocks=guard.blocked_peers(s,obs["steps"],obs["desired"],obs["manual"],ident,
                              obs["desired"][ident][0])
    row=dict(tick=tick,weather=obs["weather"],flag=obs["flag"],offset_mm=car.lateral_mm,
        lateral_step=obs["steps"][ident],speed_mmps=car.speed_mm_s,
        previous_phase=None if obs["old"] is None else obs["old"].phase,
        baseline=list(obs["desired"][ident]),reserved_peers=sorted(obs["reservations"]),
        blockers=None if blocks is None else list(blocks),
        manual_blockers=None if blocks is None else [i for i in blocks if i in obs["manual"]],
        attempts=obs["attempts"],candidates=0,invalid_paths=0,projected_clear=0,
        projected_in_time=0,first_projected=None,first_projected_in_time=None,
        fixed_peer_witness=None,projection_rejections={},fixed_peer_rejections={})
    if obs["flag"]!="green":
        row["scope"]="NON_GREEN_NOT_SEARCHED"
        return row
    if s.half_width_mm-1200<=pm.LAT:
        row["scope"]="NARROW_NOT_SEARCHED"
        return row
    row["scope"]="FINITE_GREEN_LATTICE"
    rejects=Counter();oracle_rejects=Counter()
    for target,hold,path in rollout_lattice(obs,ident):
        row["candidates"]+=1
        if path is None:
            row["invalid_paths"]+=1
            continue
        center=len(path)-1-guard.RESERVE_TICKS
        choice=dict(target=target,hold=hold,centre_tick=tick+center)
        witness=[]
        clear=pm.clear_projection(s,obs["steps"],obs["desired"],obs["manual"],ident,
                                  path,obs["reservations"],witness=witness)
        if clear:
            row["projected_clear"]+=1
            if row["first_projected"] is None:
                row["first_projected"]=choice
            if tick+center<=len(frames):
                row["projected_in_time"]+=1
                if row["first_projected_in_time"] is None:
                    row["first_projected_in_time"]=choice
        else:
            peer,segment,kind=witness[0]
            rejects[str(peer)+":"+kind]+=1
        # Search at most until the first exact fixed-peer witness; this
        # is an existence query, not a count of every valid alternative.
        if row["fixed_peer_witness"] is None:
            outcome=fixed_peer_check(obs,ident,path,frames,calendar)
            if outcome in ("FULL_RESERVE","CENTRE_ONLY"):
                row["fixed_peer_witness"]=dict(choice,scope=outcome,
                    projection_clear=clear,first_projection_conflict=None if clear else list(witness[0]))
            else:
                oracle_rejects[outcome]+=1
    row["projection_rejections"]=dict(sorted(rejects.items()))
    row["fixed_peer_rejections"]=dict(sorted(oracle_rejects.items()))
    return row

def inspect(row,width,offsets,ids,mode="strict"):
    digest=reg.digest(row)
    observer=Observer(ids)
    frames=list(ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",diagnostics=True,fleet_policy_factory=lambda:observer,
        manual_contact_mode=mode))
    original=list(gap.stream(row,width,offsets,manual_contact_mode=mode))
    reg.require(frames==original and reg.digest(row)==digest,"observer changed trace or input")
    s=base.normalize(row["scenario"]);cfg=comp.normalize(row["config"],s)
    calendar=list(events.reference_timeline(s,cfg["calendar"]))
    reports=[]
    for ident in ids:
        history=[]
        for frame in frames:
            tick=frame["tick"];obs=observer.observations[(tick,ident)]
            c=obs["snapshot"].car(ident)
            if not (c.lateral_mm or obs["steps"][ident]):
                continue
            item=scan(obs,ident,frames,calendar)
            request=next(a for a in frame["maneuver_requests"] if a["id"]==ident)
            selected=next(a for a in frame["snapshot"]["cars"] if a["id"]==ident)
            action=[selected["speed_mm_s"],frame["steps"][ident]]
            item.update(phase=request["phase"],request=request["request"],selected=action,
                reserved=request["reserved"],solver_override=action!=request["request"],
                next_offset_mm=selected["lateral_mm"])
            history.append(item)
        last=next(c for c in frames[-1]["snapshot"]["cars"] if c["id"]==ident)
        def first(predicate):
            return next((h["tick"] for h in history if predicate(h)),None)
        summary=dict(id=ident,displaced_ticks=len(history),final_mm=last["lateral_mm"],
            final_step=frames[-1]["steps"][ident],
            phases=dict(Counter(h["phase"] for h in history)),
            first_displaced=first(lambda h:True),
            first_inward=first(lambda h:abs(h["next_offset_mm"])<abs(h["offset_mm"])),
            first_planner_attempt=first(lambda h:bool(h["attempts"])),
            first_reserved=first(lambda h:h["reserved"]),
            first_projected_in_time=first(lambda h:h["projected_in_time"]>0),
            first_fixed_peer_witness=first(lambda h:h["fixed_peer_witness"] is not None),
            first_fixed_peer_rejected_by_projection=first(lambda h:h["fixed_peer_witness"] is not None
                and not h["fixed_peer_witness"]["projection_clear"]),
            solver_overrides=sum(h["solver_override"] for h in history),
            projected_windows=sum(h["projected_in_time"]>0 for h in history),
            witness_windows=sum(h["fixed_peer_witness"] is not None for h in history))
        reports.append(dict(summary=summary,history=history))
    return dict(input_sha256=digest,trace_sha256=reg.digest(frames),trace_unchanged=True,
        ticks=len(frames),vehicles=reports,promotion="NOT_AUTHORIZED")

def critical_cases(research):
    dry=reg.read_json(research/"simulation-foundation.json")
    cfg=reg.read_json(research/"simulation-monte-carlo-dry.json")
    for row in mc.generate(dry,cfg):
        name="dry-"+str(row["index"])
        if name in CRITICAL:
            yield name,row,5000,{},"record"
    for c in suite.manifest():
        if c["name"] in CRITICAL:
            yield c["name"],c["row"],c["width"],c["offsets"],"strict"

def collect(research):
    cases={}
    for name,row,width,offsets,mode in critical_cases(research):
        cases[name]=inspect(row,width,offsets,CRITICAL[name],mode)
    reg.require(set(cases)==set(CRITICAL),"critical coverage")
    return dict(schema=1,scope="FINITE_LATTICE_FIXED_PEER_COUNTERFACTUAL",
        cases=cases,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def summary(report):
    return {name:[v["summary"] for v in case["vehicles"]]
            for name,case in report["cases"].items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report=collect(args.research)
    reg.publish_once(args.output,report)
    print("TEMPORAL_BOTTLENECK "+json.dumps(summary(report),sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
