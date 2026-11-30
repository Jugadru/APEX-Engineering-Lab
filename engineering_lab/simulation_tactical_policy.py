"""Causal tactical proposal challenger for the periodic integer strip.

Uses only current immutable observations and current manual proposals. This
is a constant-velocity warning / following heuristic, not a multi-tick
feasibility certificate, collision-response model or calibrated race driver.
The existing joint solver retains final authority over automatic feasibility.
"""
from math import isqrt
from . import racecraft_collision as col, simulation_agents as agents
from . import simulation_predictive as pred, simulation_multiagent_episode as ep
from . import simulation_lateral as lat

HORIZON_MS=3000
HEADWAY_MS=2500
SOFT_MM=col.LONG+3000
SIDE_BUFFER=200
RETURN_MARGIN=col.LONG+1000

def signed_gap(a,b,length):
    return (b-a+length//2)%length-length//2

def near_projection(gap,relative_speed,margin):
    end=gap*1000+relative_speed*HORIZON_MS
    start=gap*1000
    return min(start,end)<=margin*1000 and max(start,end)>=-margin*1000

def requests(snapshot,steps,weather,flag,proposals,manual):
    """Deterministic simultaneous desired speeds and lateral target steps.

    Front following anticipates relative closing. A manual rear threat can
    trigger an escape to a reachable side. Keep the occupied side while
    longitudinal projections overlap; otherwise seek the centre. Current
    yellow uses a precautionary 20 m/s *desired* speed, never a green cap.
    """
    out={}
    brake=10000 if weather=="dry" else 6000
    max_target=min(lat.TARGET,snapshot.half_width_mm-1200)
    L=snapshot.length_mm
    for car in snapshot.cars:
        i=car.id
        if i in manual:
            out[i]=proposals[i]
            continue
        speed=min(proposals[i][0],pred.CAPS[flag])
        if flag=="yellow":
            speed=min(speed,pred.CAPS["safety_car"])
        nearby=[]
        rear_warning=False
        for peer in snapshot.cars:
            if peer.id==i:
                continue
            gap=signed_gap(car.progress_mm,peer.progress_mm,L)
            if abs(gap)>agents.RADIUS:
                continue
            # Current manual proposal includes the observed command for this
            # tick only. Other agents are projected at current speed.
            pv=proposals[peer.id][0] if peer.id in manual else peer.speed_mm_s
            rel=pv-car.speed_mm_s
            if near_projection(gap,rel,RETURN_MARGIN):
                nearby.append(peer)
                if gap<0 and rel>0 and peer.id in manual:
                    rear_warning=True
            same=abs(peer.lateral_mm-car.lateral_mm)<=col.LAT+SIDE_BUFFER
            if gap>0 and same:
                free=max(0,gap-SOFT_MM)
                closing_allowance=min(isqrt(2*brake*free),free*1000//HEADWAY_MS)
                speed=min(speed,pv+closing_allowance)
        target=0
        if max_target>col.LAT+SIDE_BUFFER and (rear_warning or
                    ((car.lateral_mm or steps[i]) and nearby)):
            direction=1 if car.lateral_mm>0 or (car.lateral_mm==0 and steps[i]>0) else -1
            if car.lateral_mm or steps[i]:
                # Do not switch sides in a continuous observed threat.
                target=direction*max_target
            else:
                # Choose the side furthest from projected nearby rivals.
                # Stable parity is only a deterministic tie break.
                preferred=1 if i%2 else -1
                def rank(y):
                    clearance=min((abs(y-p.lateral_mm) for p in nearby),default=2*max_target)
                    return (clearance,int(y==preferred*max_target))
                target=max((-max_target,max_target),key=rank)
        out[i]=(max(0,speed),ep.target_step(car.lateral_mm,steps[i],target))
    return out

def evaluate(row,width=5000,initial_offsets=None):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
                       solver="sparse",audit="integer",kernel="original",
                       diagnostics=True,fleet_policy=requests)
