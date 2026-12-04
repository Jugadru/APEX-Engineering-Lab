"""Transactional multi-tick integer-strip experiment, not sporting integration.

Each request is generated from the current immutable snapshot and current
environment only. Fixed manual commands are replayed from the scenario.
Failure stops the episode at its last committed state; no fabricated progress.
"""
from . import registry as reg, racecraft_core as core, racecraft_collision as col
from . import simulation_multiagent as multi, simulation_coupled as coupled
from . import simulation_lateral as lat, simulation_runner as runner
from . import simulation_foundation as base, simulation_competition as comp
from . import simulation_events as events, simulation_predictive as pred
from itertools import combinations, zip_longest
from . import racecraft_collision_integer as integer_audit

def target_step(offset,old,target):
    """Discrete acceleration-bounded target tracking with stopping distance."""
    reg.require(type(target) is int,"target")
    steps=range(max(-lat.STEP,old-lat.ACCEL),min(lat.STEP,old+lat.ACCEL)+1)
    delta=target-offset
    sign=1 if delta>=0 else -1
    safe=[v for v in steps if 0<=sign*v and
          sign*v+multi.stopping_distance(v)<=abs(delta)]
    if safe:
        return max(safe,key=lambda v:sign*v)
    # Cannot stop on the requested target: brake rather than teleport.
    return min(steps,key=lambda v:(abs(v),abs(delta-v),v))

def advance(snapshot,steps,remainders,desired,manual,weather,flag,reference=False,node_limit=4096,solver="legacy",kernel="original",manual_contact_mode="strict"):
    result=multi.plan(snapshot,steps,remainders,desired,manual,weather,flag,
                      node_limit=node_limit,reference=reference,stop_guard=True,solver=solver,kernel=kernel,
                      manual_contact_mode=manual_contact_mode)
    if result["selected"] is None:
        return dict(status=result["status"],snapshot=snapshot,steps=dict(steps),
                    remainders=dict(remainders),nodes=result["nodes"],fixed_pairs=result["fixed_pairs"],
                    **({"pair_checks":result.get("pair_checks",0)} if solver in ("forward","sparse","forward_filtered") else {}))
    rows=[];next_steps={};next_rem={}
    for car in snapshot.cars:
        speed,dy=result["selected"][car.id]
        dx,rem=divmod(speed*50+remainders[car.id],1000)
        rows.append(core.row(car.id,(car.progress_mm+dx)%snapshot.length_mm,
                             car.lateral_mm+dy,speed))
        next_steps[car.id]=dy
        next_rem[car.id]=rem
    nxt=core.Snapshot.from_rows(snapshot.tick+1,snapshot.length_mm,snapshot.half_width_mm,rows)
    return dict(status="FEASIBLE",snapshot=nxt,steps=next_steps,remainders=next_rem,
                nodes=result["nodes"],fixed_pairs=result["fixed_pairs"],selected=result["selected"],
                **({"pair_checks":result.get("pair_checks",0)} if solver in ("forward","sparse","forward_filtered") else {}))

def center_policy(snapshot,steps,weather,flag,ident,proposed):
    car=snapshot.car(ident)
    return proposed,target_step(car.lateral_mm,steps[ident],0)

def stream(row,width=5000,policy=center_policy,reference=False,initial_offsets=None,node_limit=4096,solver="legacy",audit="fraction",kernel="original",diagnostics=False,fleet_policy=None,manual_contact_mode="strict",fleet_policy_factory=None):
    reg.require(manual_contact_mode in ("strict","record"),"manual contact mode")
    reg.require(fleet_policy is None or callable(fleet_policy),"fleet policy")
    reg.require(fleet_policy_factory is None or (fleet_policy is None and callable(fleet_policy_factory)),"fleet policy factory")
    if fleet_policy_factory is not None:
        fleet_policy=fleet_policy_factory()
        reg.require(callable(fleet_policy),"episode policy instance")
    reg.require(type(diagnostics) is bool,"diagnostics flag")
    reg.require(audit in ("fraction","integer"),"joint audit")
    s=base.normalize(row["scenario"]);cfg=comp.normalize(row["config"],s)
    reg.require(s["tick_ms"]==50,"50 ms episode")
    offsets=initial_offsets or {}
    ids={c["car_id"] for c in s["cars"]}
    reg.require(set(offsets)<=ids,"offset roster")
    manual={c["car_id"] for c in s["cars"] if c["control"]=="manual"}
    reg.require(all(offsets.get(i,0)==0 for i in manual),"manual initial lateral")
    snap=core.Snapshot.from_rows(0,s["track_length_mm"],width,
        [core.row(c["car_id"],c["progress_mm"],offsets.get(c["car_id"],0),c["speed_mmps"]) for c in s["cars"]])
    steps={i:0 for i in sorted(ids)};rem=dict(steps)
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    timeline=(events.reference_timeline if reference else events.timeline)(s,cfg["calendar"])
    for tick in range(s["ticks"]):
        weather,flag,_=next(timeline)
        desired={}
        for c in s["cars"]:
            i=c["car_id"];car=snap.car(i)
            a,b=runner.pedals(c,commands.get((tick,i)),weather)
            num=(6000*a-10000*b)*50
            dv=(abs(num)//1000000)*(1 if num>=0 else -1)
            proposed=max(0,min(120000,car.speed_mm_s+dv))
            desired[i]=(proposed,0) if i in manual or fleet_policy is not None else policy(snap,dict(steps),weather,flag,i,proposed)
        if fleet_policy is not None:
            if hasattr(fleet_policy,"observe_remainders"):
                fleet_policy.observe_remainders(snap.tick,dict(rem))
            requests=fleet_policy(snap,dict(steps),weather,flag,dict(desired),frozenset(manual))
            reg.require(set(requests)==ids and all(requests[i]==desired[i] for i in manual),"fleet policy manual authority")
            desired=requests
        out=advance(snap,steps,rem,desired,manual,weather,flag,reference,node_limit,solver,kernel,manual_contact_mode)
        # Independent sweep check on every committed pair, including wrap.
        violations=0;contacts=0;manual_errors=0;physical=0;boundary=0;flags=0
        hit_pairs=[];manual_hits=0;other_hits=0;classification_errors=0
        if out["status"]=="FEASIBLE":
            endpoints={}
            for car in snap.cars:
                i=car.id;v,dy=out["selected"][i]
                dx=(v*50+rem[i])//1000
                endpoints[i]=col.endpoint(car.progress_mm+dx,car.lateral_mm+dy)
                nc=out["snapshot"].car(i)
                violations+=int(nc.progress_mm!=(car.progress_mm+dx)%snap.length_mm or
                     nc.lateral_mm!=car.lateral_mm+dy or nc.speed_mm_s!=v or
                     out["remainders"][i]!=(v*50+rem[i])%1000 or out["steps"][i]!=dy)
                if i in manual:
                    manual_errors+=int((v,dy)!=desired[i])
                else:
                    lo,hi=coupled.envelope(car.speed_mm_s,steps[i],dy,weather)
                    physical+=int(not lo<=v<=hi or abs(dy)>lat.STEP or abs(dy-steps[i])>lat.ACCEL)
                    stop=nc.lateral_mm+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
                    boundary+=int(abs(nc.lateral_mm)>width-1200 or abs(stop)>width-1200)
                    flags+=int(v>pred.CAPS[flag])
            # Candidate validates each endpoint once; reference always retains
            # the full, original Fraction boundary-event oracle for every pair.
            fast_audit=audit=="integer" and not reference
            if fast_audit:
                hits=integer_audit.contacts(snap,endpoints)
                contacts=len(hits)
                if manual_contact_mode=="record":
                    hit_pairs=[(a,b) for a,b,_ in hits]
            for a,b in combinations(sorted(ids),2):
                if not fast_audit:
                    hit=col.oracle(snap,a,b,endpoints[a],endpoints[b])["contact"]
                    contacts+=int(hit)
                    if hit and manual_contact_mode=="record":
                        hit_pairs.append((a,b))
                if flag!="green":
                    for i,j in ((a,b),(b,a)):
                        gap=(snap.car(j).progress_mm-snap.car(i).progress_mm)%snap.length_mm
                        if i not in manual and 0<gap<=150000:
                            flags+=int(endpoints[i]["progress_mm"]-snap.car(i).progress_mm>=
                                 gap+endpoints[j]["progress_mm"]-snap.car(j).progress_mm)
        detail={}
        if fleet_policy_factory is not None and hasattr(fleet_policy,"evidence"):
            detail["maneuver_requests"]=fleet_policy.evidence()
        if manual_contact_mode=="record":
            fixed_hits=[(a,b) for a,b in hit_pairs if a in manual and b in manual]
            manual_hits=len(fixed_hits);other_hits=contacts-manual_hits
            if out["status"]=="FEASIBLE":
                classification_errors=int(fixed_hits!=out["fixed_pairs"])
            detail["contact_pairs"]=[list(pair) for pair in hit_pairs]
            detail["contact_scope"]="KINEMATIC_REPLAY_NO_IMPACT_RESPONSE"
        if diagnostics and out["status"]!="FEASIBLE":
            from . import simulation_joint_diagnostics as diag
            detail["failure"]=diag.inspect(snap,steps,rem,desired,manual,weather,flag,out)
        yield dict(tick=tick,status=out["status"],nodes=out["nodes"],fixed_pairs=out["fixed_pairs"],
                   **detail,
                   snapshot=out["snapshot"].payload(),steps=out["steps"],remainders=out["remainders"],
                   **({"pair_checks":out.get("pair_checks",0)} if solver in ("forward","sparse","forward_filtered") else {}),
                   metrics=dict(invariants=violations,contacts=contacts,manual=manual_errors,
                                physical=physical,boundary=boundary,flags=flags,
                                **({"fixed_manual_contacts":manual_hits,"other_contacts":other_hits,
                                    "classification_errors":classification_errors} if manual_contact_mode=="record" else {})))
        if out["status"]!="FEASIBLE":
            break
        snap=out["snapshot"];steps=out["steps"];rem=out["remainders"]

def evaluate(row,width=5000,policy=center_policy,initial_offsets=None,node_limit=4096,solver="legacy",audit="fraction",kernel="original",diagnostics=False,fleet_policy=None,manual_contact_mode="strict",fleet_policy_factory=None):
    trace=[];ref_trace=[];last=None
    count=dict(invariants=0,contacts=0,manual=0,physical=0,boundary=0,flags=0,replay=0)
    if manual_contact_mode=="record":
        count.update(fixed_manual_contacts=0,other_contacts=0,classification_errors=0)
    completed=0;max_nodes=0;pair_checks=0
    for a,b in zip_longest(stream(row,width,policy,False,initial_offsets,node_limit,solver,audit,kernel,diagnostics,fleet_policy,manual_contact_mode,fleet_policy_factory),
                            stream(row,width,policy,True,initial_offsets,node_limit,solver,audit,kernel,diagnostics,fleet_policy,manual_contact_mode,fleet_policy_factory)):
        count["replay"]+=int(a!=b)
        if b is not None:ref_trace.append(reg.digest(b))
        if a is None:continue
        trace.append(reg.digest(a));last=a
        completed+=int(a["status"]=="FEASIBLE")
        max_nodes=max(max_nodes,a["nodes"])
        pair_checks+=a.get("pair_checks",0)
        for k,v in a["metrics"].items():count[k]+=v
    status="COMPLETE" if completed==row["scenario"]["ticks"] else last["status"]
    if manual_contact_mode=="record" and status=="COMPLETE":
        if count["other_contacts"] or count["classification_errors"]:
            status="COMPLETE_WITH_UNRESOLVED_CONTACTS"
        elif count["fixed_manual_contacts"]:
            status="COMPLETE_WITH_FIXED_MANUAL_CONTACTS"
    return dict(status=status,
                ticks=completed,metrics=count,max_nodes=max_nodes,last=last,
                trace_sha256=reg.digest(trace),reference_sha256=reg.digest(ref_trace),
                promotion="NOT_AUTHORIZED",
                **({"pair_checks":pair_checks} if solver in ("forward","sparse","forward_filtered") else {}))
