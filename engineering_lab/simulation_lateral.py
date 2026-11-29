"""Experimental lateral overlay on frozen longitudinal predictive traces.

No sporting promotion: only the focal car moves laterally, all longitudinal
states and other cars remain fixed, no steering, yaw, friction circle, real
track width, re-entry or impact response. Exact swept rectangles in a strip.
"""
from . import racecraft_collision as collision, racecraft_core as core
from . import racecraft_space as space, registry as reg
from . import simulation_agents as agents, simulation_runner as runner
from . import simulation_events as events, simulation_predictive as pred
from . import simulation_robustness as robust, simulation_competition as comp
from . import simulation_foundation as base

HALF_WIDTH=5000
TARGET=3000
STEP=100
ACCEL=5
DT=50
MODES=("center","reactive","predictive")

def maneuver_steps():
    # Fixed symmetric discrete velocity profile: 3 m, <=2 m/s, <=2 m/s²
    # in tick-average velocity (not continuous-time acceleration).
    return tuple(range(ACCEL,STEP+1,ACCEL))+(STEP,)*10+tuple(range(STEP-ACCEL,-1,-ACCEL))

def evaluate(row,mode="center",side=1):
    reg.require(mode in MODES and type(side) is int and side in (-1,1),"lateral policy")
    s=base.normalize(row["scenario"]); cfg=comp.normalize(row["config"],s)
    reg.require(s["tick_ms"]==DT,"experimental 50 ms tick only")
    focal=cfg["focal_car_id"]; length=s["track_length_mm"]
    policy=(focal,*comp.POLICIES["conservative"])
    previous=runner.initial(s); offset=0; velocity=0; start=None; trigger=None
    steps=maneuver_steps(); index=0; trace=[]; lateral_trace=[]; legacy_trace=[]
    metrics=dict(pair_ticks=0,global_pair_ticks=0,onsets=0,global_onsets=0,
                 oracle_mismatches=0,bound_violations=0,legacy_center_mismatches=0,
                 ticks=0,manual_lateral_violations=0)
    prev_hits=set(); first_contact=None; first_clear=None; last=previous
    # At tick zero all centres are on the original corridor.
    prev_hits={tuple(p) for p in agents.contacts(previous,previous,length)}
    for tick,rows,decisions,hits,state,d in agents.frames(
            s,events.timeline(s,cfg["calendar"]),policy,pred.candidate):
        legacy_trace.append(reg.digest((tick,rows,decisions,hits,state,d)))
        geom=robust.geometry(s,previous,rows,focal)
        squeeze=geom["manual_sandwich"]
        warning=(squeeze is not None and squeeze["constant_speed_ttc_ms"] is not None
                 and squeeze["constant_speed_ttc_ms"]<=robust.WARNING_MS)
        if start is None and ((mode=="reactive" and d["infeasible"]) or
                             (mode=="predictive" and (warning or d["infeasible"]))):
            start=tick-1; trigger=dict(flag=state[1],weather=state[0],
                                       warning=warning,infeasible=d["infeasible"])
        old_offset=offset
        step=steps[index]*side if start is not None and index<len(steps) else 0
        if start is not None and index<len(steps):index+=1
        offset+=step
        metrics["bound_violations"]+=int(abs(step)>STEP or abs(step-velocity)>ACCEL
             or abs(offset)>HALF_WIDTH-space.WIDTH_MM//2-space.BUFFER_MM or abs(offset)>TARGET)
        velocity=step
        if first_clear is None and abs(offset)>collision.LAT:first_clear=tick-1
        snap=core.Snapshot.from_rows(tick-1,length,HALF_WIDTH,
            [core.row(r[0],r[1],old_offset if r[0]==focal else 0,r[2]) for r in previous])
        endpoints={a[0]:collision.endpoint(a[1]+b[3]-a[3],offset if a[0]==focal else 0)
                   for a,b in zip(previous,rows)}
        metrics["manual_lateral_violations"]+=sum(int(endpoints[c["car_id"]]["lateral_mm"]!=0)
                for c in s["cars"] if c["control"]=="manual")
        current={tuple(p) for p in hits if focal not in p}
        focal_contacts=[]
        for a in previous:
            other=a[0]
            if other==focal:continue
            got=collision.contact(snap,focal,other,endpoints[focal],endpoints[other])
            ref=collision.oracle(snap,focal,other,endpoints[focal],endpoints[other])
            metrics["oracle_mismatches"]+=int(got!=ref)
            if got["contact"]:
                pair=tuple(sorted((focal,other))); current.add(pair)
                focal_contacts.append(dict(pair=list(pair),fraction=got["first_fraction"]))
        if mode=="center":metrics["legacy_center_mismatches"]+=int(current!={tuple(p) for p in hits})
        focal_hits={p for p in current if focal in p}
        metrics["pair_ticks"]+=len(focal_hits);metrics["global_pair_ticks"]+=len(current)
        metrics["onsets"]+=len(focal_hits-prev_hits);metrics["global_onsets"]+=len(current-prev_hits)
        if first_contact is None and focal_hits:first_contact=dict(tick=tick-1,contacts=focal_contacts)
        # Endpoint occupancy, not previous swept occupancy, defines next tick initial contacts.
        prev_hits={tuple(p) for p in agents.contacts(rows,rows,length) if focal not in p}
        if abs(offset)<=collision.LAT:
            prev_hits.update(tuple(p) for p in agents.contacts(rows,rows,length) if focal in p)
        metrics["ticks"]+=1; lateral_trace.append(offset)
        trace.append(reg.digest([tick,offset,step,sorted(current),focal_contacts]))
        previous=rows;last=rows
    return dict(mode=mode,side=side,metrics=metrics,start_tick=start,trigger=trigger,
        clearance_tick=first_clear,first_contact=first_contact,final_offset_mm=offset,
        distance_mm=next(r[3] for r in last if r[0]==focal),
        longitudinal_sha256=reg.digest(legacy_trace),trace_sha256=reg.digest(trace),
        lateral_trace_mm=lateral_trace)

def compare(row):
    center=evaluate(row)
    reactive=evaluate(row,"reactive")
    predictive=evaluate(row,"predictive")
    mirrored=evaluate(row,"predictive",-1)
    return dict(index=row["index"],center=center,reactive=reactive,predictive=predictive,
                mirrored=mirrored,promotion="NOT_AUTHORIZED")
