"""REV9.2.7: causal return-corridor guard, experimental straight strip.

Checks the entire acceleration-bounded centre-return proposal and a short
post-return reserve. Projected speeds span current and currently requested
speed, held constant; peer lateral positions span current and extrapolated
step (bounded by track). Conservative swept rectangle bounds for this
projection only, not a reachability proof for arbitrary future commands.
No future event/calendar access, no modification to manual actions.
"""
from . import simulation_tactical_policy as tactical
from . import simulation_multiagent_episode as ep
from . import simulation_multiagent as multi
from . import simulation_lateral as lat
from . import racecraft_collision as col

MAX_RETURN_TICKS=120
RESERVE_TICKS=20
LONG_MARGIN=col.LONG+1000
LAT_MARGIN=col.LAT+200

def return_path(offset,step):
    """Positions at each tick boundary, including a one-second reserve."""
    path=[offset]
    for _ in range(MAX_RETURN_TICKS):
        if offset==0 and step==0:
            return tuple(path+[0]*RESERVE_TICKS)
        step=ep.target_step(offset,step,0)
        offset+=step
        path.append(offset)
    return None

def overlap_periodic(lo,hi,period,margin):
    return -((-(lo-margin))//period)<=(hi+margin)//period

def blocked_peers(snapshot,steps,proposals,manual,ident,desired_speed):
    own=snapshot.car(ident)
    path=return_path(own.lateral_mm,steps[ident])
    if path is None:
        return None
    width=snapshot.half_width_mm-1200
    if any(abs(y)>width for y in path):
        return None
    period=snapshot.length_mm*1000
    own_lo=min(own.speed_mm_s,desired_speed)
    own_hi=max(own.speed_mm_s,desired_speed)
    hits=[]
    for peer in snapshot.cars:
        if peer.id==ident:
            continue
        pv=proposals[peer.id][0]
        p_lo=min(peer.speed_mm_s,pv)
        p_hi=max(peer.speed_mm_s,pv)
        rel_lo=p_lo-own_hi;rel_hi=p_hi-own_lo
        x=(peer.progress_mm-own.progress_mm)*1000
        end_ms=(len(path)-1)*50
        if not overlap_periodic(min(x,x+rel_lo*end_ms),max(x,x+rel_hi*end_ms),
                                period,LONG_MARGIN*1000):
            continue
        dy=0 if peer.id in manual else steps[peer.id]
        def peer_y(tick):
            return max(-width,min(width,peer.lateral_mm+dy*tick))
        for t in range(len(path)-1):
            # Bounds on the simultaneous segment. Relative longitudinal
            # coordinates are in thousandths of mm (integer, exact).
            ms=t*50;next_ms=ms+50
            lo=min(x+rel_lo*ms,x+rel_lo*next_ms)
            hi=max(x+rel_hi*ms,x+rel_hi*next_ms)
            if not overlap_periodic(lo,hi,period,LONG_MARGIN*1000):
                continue
            p0=peer.lateral_mm;p1=peer_y(t);p2=peer_y(t+1)
            yl=min(p0,p1,p2)-max(path[t],path[t+1])
            yh=max(p0,p1,p2)-min(path[t],path[t+1])
            if yl<=LAT_MARGIN and yh>=-LAT_MARGIN:
                hits.append(peer.id)
                break
    return tuple(sorted(hits))

def requests(snapshot,steps,weather,flag,proposals,manual):
    base=tactical.requests(snapshot,steps,weather,flag,proposals,manual)
    out=dict(base)
    for car in snapshot.cars:
        i=car.id
        if i in manual or not (car.lateral_mm or steps[i]):
            continue
        speed,dy=base[i]
        centre=ep.target_step(car.lateral_mm,steps[i],0)
        # Preserve tactical escape requests; inspect centre-bound requests.
        if dy!=centre:
            continue
        blocked=blocked_peers(snapshot,steps,base,manual,i,speed)
        if blocked is None or blocked:
            # Brake lateral velocity within the existing step-change limit.
            # This may not stop a too-late return; the joint collision solver
            # still enforces all hard constraints and reports infeasibility.
            old=steps[i]
            stop=old-min(lat.ACCEL,abs(old))*(1 if old>=0 else -1)
            out[i]=(speed,stop)
    return out

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
                       solver="sparse",audit="integer",kernel="original",
                       diagnostics=True,fleet_policy=requests,
                       manual_contact_mode=manual_contact_mode)
