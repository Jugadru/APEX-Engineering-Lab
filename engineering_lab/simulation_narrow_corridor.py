"""Narrow corridor anticipation and scoped offline impossibility evidence.

The online controller uses current observations only. The offline certificate
is deliberately separate and is never consulted by the controller.
"""
from . import simulation_return_guard as guard, simulation_tactical_policy as tactical
from . import simulation_multiagent_episode as ep, simulation_agents as agents
from . import simulation_predictive as pred, racecraft_collision as col
from . import simulation_foundation as base, registry as reg

RESPONSE_MS=1000

def requests(snapshot,steps,weather,flag,proposals,manual):
    out=guard.requests(snapshot,steps,weather,flag,proposals,manual)
    # If a centred manual rival cannot be passed laterally anywhere in
    # the permitted strip, balance front/rear clearance instead.
    if flag!="green" or snapshot.half_width_mm-1200>col.LAT:
        return out
    for car in snapshot.cars:
        i=car.id
        if i in manual:
            continue
        fronts=[];rears=[]
        for peer in snapshot.cars:
            if peer.id not in manual or peer.lateral_mm!=0:
                continue
            gap=tactical.signed_gap(car.progress_mm,peer.progress_mm,snapshot.length_mm)
            if 0<gap<=agents.RADIUS:
                fronts.append((gap,peer.id,proposals[peer.id][0]))
            elif -agents.RADIUS<=gap<0:
                rears.append((-gap,peer.id,proposals[peer.id][0]))
        if not fronts or not rears:
            continue
        front,fi,fv=min(fronts)
        rear,ri,rv=min(rears)
        if rv<=fv:
            continue
        # Follow the shrinking corridor midpoint. This is a desired speed,
        # not a hard override: original ellipse and joint solver decide.
        # No fixed green cap, no adjustment to manual commands.
        speed=(fv+rv)//2+(front-rear)*1000//(2*RESPONSE_MS)
        out[i]=(max(0,min(pred.CAPS[flag],speed)),out[i][1])
    return out

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy=requests,manual_contact_mode=manual_contact_mode)

def fixed_corridor_certificate(row,width,focal,front,rear,offsets=None):
    """Offline certificate for constant-speed centred immutable boundaries.

    No future access in requests(). Only applies to the exact declared
    kinematic scenario: no manual commands on boundary cars, integer
    displacement per tick, forward gap < half-period, no lateral bypass.
    Collision-free continuous motion cannot change longitudinal order.
    At integer tick boundaries strict clearance requires LONG+1 mm on
    each side. This is an upper bound, not evidence it can be attained.
    """
    s=base.normalize(row["scenario"]);offsets=offsets or {}
    cars={c["car_id"]:c for c in s["cars"]}
    if (len({focal,front,rear})!=3 or not {focal,front,rear}<=set(cars)
        or not 1200<=width<=1200+col.LAT or s["tick_ms"]!=50):
        return None
    a,b,c=cars[focal],cars[front],cars[rear]
    if (a["control"]!="automatic" or b["control"]!="manual" or c["control"]!="manual"
        or offsets.get(front,0)!=0 or offsets.get(rear,0)!=0
        or abs(offsets.get(focal,0))>width-1200
        or any(cmd["car_id"] in (front,rear) for cmd in s["commands"])):
        return None
    L=s["track_length_mm"]
    gfront=(b["progress_mm"]-a["progress_mm"])%L
    grear=(a["progress_mm"]-c["progress_mm"])%L
    gap=gfront+grear
    if min(gfront,grear)<=col.LONG or 2*gap>=L:
        return None
    if b["speed_mmps"]%20 or c["speed_mmps"]%20:
        return None
    closing=(c["speed_mmps"]-b["speed_mmps"])//20
    if closing<=0:
        return None
    required=2*(col.LONG+1)
    first=(gap-required)//closing+1
    if first>s["ticks"] or gap-first*closing<=0:
        return None
    return dict(scope="FIXED_MANUAL_KINEMATIC_STRIP_ONLY",
        focal=focal,front=front,rear=rear,initial_gap_mm=gap,
        closing_mm_per_tick=closing,required_gap_mm=required,
        first_impossible_boundary_tick=first,max_collision_free_ticks=first-1,
        gap_before_mm=gap-(first-1)*closing,gap_at_impossibility_mm=gap-first*closing,
        max_lateral_offset_mm=width-1200,scenario_sha256=reg.digest(s),
        promotion="NOT_AUTHORIZED")
