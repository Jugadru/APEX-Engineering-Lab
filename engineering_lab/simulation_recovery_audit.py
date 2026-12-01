"""Offline consolidated recovery evidence. Never authorizes a release.

The selected narrow-corridor challenger is evaluated in strict mode.
A diagnostic continuation is optional and never replaces strict status.
A scoped certificate explains a blocker without converting FAIL to PASS.
"""
from . import simulation_narrow_corridor as narrow
from . import simulation_return_guard as guard, simulation_tactical_policy as tactical
from . import simulation_multiagent_episode as ep
from . import racecraft_core as core, simulation_foundation as base
from . import simulation_events as events, registry as reg
from . import simulation_runner as runner, racecraft_collision as col

def terminal_return(row,result):
    """Current-state projections at the terminal snapshot; no future inputs.

    Assumes no additional manual pedal commands; not proof that an earlier
    or alternative return was impossible. Explicitly records held offsets.
    """
    s=base.normalize(row["scenario"])
    payload=result["last"]["snapshot"]
    snap=core.Snapshot.from_rows(payload["tick"],payload["length_mm"],
                                payload["half_width_mm"],payload["cars"])
    manual=frozenset(c["car_id"] for c in s["cars"] if c["control"]=="manual")
    weather=s["initial_weather"];flag="green"
    for t,(w,f,_) in enumerate(events.reference_timeline(s,row["config"]["calendar"])):
        if t>min(snap.tick,s["ticks"]-1):
            break
        weather,flag=w,f
    steps=result["last"]["steps"]
    proposals={}
    for c in snap.cars:
        a,b=runner.pedals({"control":"manual" if c.id in manual else "automatic"},None,weather)
        dv=(6000*a-10000*b)*50//1000000
        proposals[c.id]=(max(0,min(120000,c.speed_mm_s+dv)),0)
    desired=tactical.requests(snap,steps,weather,flag,proposals,manual)
    final=narrow.requests(snap,steps,weather,flag,proposals,manual)
    out=[]
    for c in snap.cars:
        i=c.id
        if i in manual or (c.lateral_mm==0 and steps[i]==0):
            continue
        path=guard.return_path(c.lateral_mm,steps[i])
        blocked=guard.blocked_peers(snap,steps,desired,manual,i,desired[i][0])
        center=ep.target_step(c.lateral_mm,steps[i],0)
        out.append(dict(id=i,offset_mm=c.lateral_mm,step_mm=steps[i],
            center_request=center,tactical_request=desired[i][1],guarded_request=final[i][1],
            projection_blockers=None if blocked is None else list(blocked),
            return_ticks=None if path is None else len(path)-1-guard.RESERVE_TICKS,
            peers=[dict(id=q.id,gap_mm=tactical.signed_gap(c.progress_mm,q.progress_mm,snap.length_mm),
                        lateral_mm=q.lateral_mm,speed_mmps=q.speed_mm_s)
                   for q in snap.cars if q.id!=i],
            scope="TERMINAL_CONSTANT_SPEED_PROJECTION_NOT_RETURN_PROOF"))
    return out

def manual_contact_evidence(row,width,result):
    """Verify fixed manual pair at the failed tick independently of planner."""
    if result["status"]!="FIXED_MANUAL_CONTACT":
        return []
    s=base.normalize(row["scenario"]);tick=result["ticks"]
    ids={c["car_id"] for c in s["cars"] if c["control"]=="manual"}
    prev=runner.initial(s)
    for t,rows in runner.reference(s):
        if t==tick+1:
            old={r[0]:r for r in prev if r[0] in ids}
            new={r[0]:r for r in rows if r[0] in ids}
            snap=core.Snapshot.from_rows(tick,s["track_length_mm"],width,
                [core.row(i,r[1],0,r[2]) for i,r in old.items()])
            hits=[]
            for i,j in result["last"]["fixed_pairs"]:
                if i not in ids or j not in ids:
                    continue
                a=col.endpoint(old[i][1]+new[i][3]-old[i][3],0)
                b=col.endpoint(old[j][1]+new[j][3]-old[j][3],0)
                hit=col.oracle(snap,i,j,a,b)
                if hit["contact"]:
                    hits.append(dict(pair=[i,j],tick=tick,first_fraction=hit["first_fraction"],
                        scope="IMMUTABLE_MANUAL_KINEMATIC_MOTION"))
            return hits
        prev=rows
    return []

def inspect(row,width=5000,offsets=None,certificate=None,diagnostic=False):
    before=reg.digest(row)
    strict=narrow.evaluate(row,width,offsets)
    required=row["scenario"]["ticks"]
    manual=manual_contact_evidence(row,width,strict)
    geometric=bool(certificate and certificate["scenario_sha256"]==reg.digest(base.normalize(row["scenario"]))
        and certificate["max_lateral_offset_mm"]==width-1200
        and strict["ticks"]==certificate["max_collision_free_ticks"]
        and strict["status"]=="NO_FEASIBLE_DISCRETE_OPTION")
    if strict["status"]=="COMPLETE" and strict["ticks"]==required and not any(strict["metrics"].values()):
        classification="COMPLETE"
    elif manual and len(manual)==len(strict["last"]["fixed_pairs"]):
        classification="FIXED_MANUAL_CONTACT_VERIFIED"
    elif geometric:
        classification="FIXED_CORRIDOR_BOUND_ATTAINED"
    elif strict["status"]=="EMPTY_DOMAIN":
        classification="DOMAIN_FAILURE"
    else:
        classification="UNRESOLVED"
    replay=None
    if diagnostic:
        d=narrow.evaluate(row,width,offsets,manual_contact_mode="record")
        replay=dict(status=d["status"],ticks=d["ticks"],metrics=d["metrics"],
                    reference_equal=d["trace_sha256"]==d["reference_sha256"])
    return dict(scenario_sha256=before,unchanged=reg.digest(row)==before,
        status=strict["status"],ticks=strict["ticks"],required_ticks=required,
        strict_gate="PASS" if classification=="COMPLETE" else "FAIL",
        classification=classification,manual_evidence=manual,certificate=certificate,
        metrics=strict["metrics"],reference_equal=strict["trace_sha256"]==strict["reference_sha256"],
        max_nodes=strict["max_nodes"],return_evidence=terminal_return(row,strict),
        failure=strict["last"].get("failure"),diagnostic=replay,promotion="NOT_AUTHORIZED")
