"""REV9.2.9.1: bounded longitudinal opening search before lateral return.

Experimental causal proposals; no scenario identity, calendar or terminal
tick. Forecast peers at current/requested speed bounds and observed lateral
step bounds. The actual joint solver still decides each tick. This is not
a multi-agent reachability proof or guarantee of future driver behavior.
"""
from . import simulation_narrow_corridor as narrow
from . import simulation_return_guard as guard
from . import simulation_coupled as coupled
from . import simulation_lateral as lat
from . import simulation_predictive as pred
from . import simulation_multiagent_episode as ep
from . import racecraft_collision as col

HOLD_TICKS=40
SAMPLE_TICKS=5
SPEED_DELTA=8000

def opening(snapshot,steps,desired,manual,ident,weather):
    """Return earliest predicted opening for three bounded speed targets.

    Only stationary, already separated offsets are eligible. Forecast
    longitudinal displacement in thousandths of mm (no rounding error).
    Lateral range conservatively covers the observed linear step and its
    stationary alternative, not arbitrary future steering. Extra warning
    margins are the same as the return guard. Peer motion uncertainty
    outside this model is not certified.
    """
    car=snapshot.car(ident)
    if ident in manual or steps[ident]!=0 or abs(car.lateral_mm)<=guard.LAT_MARGIN:
        return None
    path=guard.return_path(car.lateral_mm,0)
    if path is None:
        return None
    width=snapshot.half_width_mm-1200
    if any(abs(y)>width for y in path):
        return None
    L=snapshot.length_mm*1000
    margin=guard.LONG_MARGIN*1000
    horizon=HOLD_TICKS+len(path)-1
    base_speed=desired[ident][0]
    targets=tuple(dict.fromkeys((base_speed,min(pred.CAPS["green"],car.speed_mm_s+SPEED_DELTA),
                                 max(0,car.speed_mm_s-SPEED_DELTA))))
    peers=[]
    for peer in snapshot.cars:
        if peer.id==ident:
            continue
        x=(peer.progress_mm-car.progress_mm)*1000
        lo=min(peer.speed_mm_s,desired[peer.id][0])
        hi=max(peer.speed_mm_s,desired[peer.id][0])
        # Broad conservative range using global maximum longitudinal speed.
        end=horizon*50
        if not guard.overlap_periodic(min(x,x+(lo-120000)*end),
                                      max(x,x+hi*end),L,margin):
            continue
        dy=0 if peer.id in manual else steps[peer.id]
        def clamp(y):
            return max(-width,min(width,y))
        spans=[]
        for t in range(horizon):
            p0=peer.lateral_mm
            p1=clamp(p0+dy*t);p2=clamp(p0+dy*(t+1))
            spans.append((x+lo*t*50,x+hi*(t+1)*50,
                          x+hi*t*50,x+lo*(t+1)*50,min(p0,p1,p2),max(p0,p1,p2)))
        peers.append(spans)

    def clear(t,xa,xb,ya,yb):
        # Swept relative interval endpoints, retaining the entire rectangle.
        for spans in peers:
            lo0,hi1,hi0,lo1,yl,yh=spans[t]
            if yh-min(ya,yb)<-guard.LAT_MARGIN or yl-max(ya,yb)>guard.LAT_MARGIN:
                continue
            low=min(lo0-xa,lo1-xb)
            high=max(hi0-xa,hi1-xb)
            if guard.overlap_periodic(low,high,L,margin):
                return False
        return True

    def forecast(target):
        speed=car.speed_mm_s;x=0;first=None
        for t in range(HOLD_TICKS):
            lo,hi=coupled.envelope(speed,0,0,weather)
            speed=max(lo,min(hi,target))
            if first is None:
                first=speed
            nx=x+speed*50
            if not clear(t,x,nx,car.lateral_mm,car.lateral_mm):
                break
            x=nx
            hold=t+1
            if hold%SAMPLE_TICKS:
                continue
            if all(clear(hold+k,x+k*speed*50,x+(k+1)*speed*50,ya,yb)
                   for k,(ya,yb) in enumerate(zip(path,path[1:]))):
                return dict(hold_ticks=hold,target_speed=target,first_speed=first)
        return None

    baseline=forecast(base_speed)
    options=[a for target in targets[1:] if (a:=forecast(target)) is not None]
    if not options:
        return None
    best=min(options,key=lambda a:(a["hold_ticks"],abs(a["first_speed"]-base_speed),
                                   abs(a["target_speed"]-car.speed_mm_s),a["target_speed"]))
    if baseline is not None and best["hold_ticks"]>=baseline["hold_ticks"]:
        return None
    return dict(best,baseline_hold_ticks=None if baseline is None else baseline["hold_ticks"],
                scope="BOUNDED_OBSERVED_MOTION_PROJECTION")

def requests(snapshot,steps,weather,flag,proposals,manual):
    desired=narrow.requests(snapshot,steps,weather,flag,proposals,manual)
    if flag!="green":
        return desired
    out=dict(desired)
    for car in snapshot.cars:
        i=car.id
        if i in manual or desired[i][1]!=0 or steps[i]!=0 or abs(car.lateral_mm)<=guard.LAT_MARGIN:
            continue
        blocked=guard.blocked_peers(snapshot,steps,desired,manual,i,desired[i][0])
        if not blocked:
            continue
        plan=opening(snapshot,steps,desired,manual,i,weather)
        if plan is not None:
            out[i]=(plan["first_speed"],0)
    return out

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy=requests,manual_contact_mode=manual_contact_mode)
