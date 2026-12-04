"""Persistent, bounded receding-horizon return proposal challenger.

Finite target/hold lattice, not continuous MPC or globally optimal multi-car
planning. Per-episode state, fixed targets while feasible, explicit abort,
and deterministic reservations among planned automatic returns. Current
weather/flag and current proposals only. Actual joint solver remains hard
authority. Predicted motion is not a proof for unknown future inputs.
"""
from dataclasses import dataclass
from functools import lru_cache
from . import simulation_narrow_corridor as narrow, simulation_return_guard as guard
from . import simulation_multiagent_episode as ep, simulation_coupled as coupled
from . import simulation_lateral as lat, simulation_predictive as pred

HOLD_TICKS=40
HOLD_SAMPLE=5
SPEED_DELTA=8000
MAX_PLAN_AGE=160
RECOVERY_TICKS=10
# One extra mm bounds sub-mm remainder uncertainty in the projection.
LONG=guard.LONG_MARGIN*1000+1000
LAT=guard.LAT_MARGIN

@dataclass(frozen=True)
class Intent:
    phase: str
    target: int
    age: int=0
    hold: int=0

def trajectory(car,step,target,weather,hold,width,*,target_step=ep.target_step,envelope=coupled.envelope):
    """Roll out physical ellipse, return path and post-return reserve."""
    x=0;y=car.lateral_mm;v=car.speed_mm_s;dy=step
    points=[(x,y,v,dy)]
    for t in range(hold+guard.MAX_RETURN_TICKS+guard.RESERVE_TICKS):
        if t<hold:
            ndy=0
            if dy:
                return None
        else:
            ndy=target_step(y,dy,0)
        lo,hi=envelope(v,dy,ndy,weather)
        v=max(lo,min(hi,target))
        x+=v*50;y+=ndy;dy=ndy
        if abs(y)>width:
            return None
        points.append((x,y,v,dy))
        if t>=hold and y==0 and dy==0:
            for _ in range(guard.RESERVE_TICKS):
                x+=v*50;points.append((x,0,v,0))
            return tuple(points)
    return None

def clear_projection(snapshot,steps,desired,manual,ident,path,reservations,*,span_cache=None,witness=None):
    """Conservative swept bounds for observed peers plus accepted plans.

    Accepted reservations supplement (do not replace) the observed-motion
    envelope. Deterministic id ordering is not a fairness guarantee.
    """
    own=snapshot.car(ident);period=snapshot.length_mm*1000
    width=snapshot.half_width_mm-1200;end=(len(path)-1)*50
    for peer in snapshot.cars:
        j=peer.id
        if j==ident:
            continue
        x=(peer.progress_mm-own.progress_mm)*1000
        lo=min(peer.speed_mm_s,desired[j][0]);hi=max(peer.speed_mm_s,desired[j][0])
        res=reservations.get(j)
        # Observed-speed bounds cannot exclude a reserved accelerated path.
        # Skip only unreserved peers using this broad phase. For reserved
        # peers, inspect both observed and reserved swept segments in full.
        if res is None and not guard.overlap_periodic(min(x,x+(lo-120000)*end),max(x,x+hi*end),period,LONG):
            continue
        dy=0 if j in manual else steps[j]
        def clamp(y):
            return max(-width,min(width,y))
        def reserved(t):
            if t<len(res):
                return res[t][0],res[t][1]
            px,py,pv,_=res[-1]
            return px+(t-len(res)+1)*pv*50,py
        for t,(a,b) in enumerate(zip(path,path[1:])):
            # Inputs are invariant within one plan() invocation. Do not
            # share this cache across snapshots or reservation sets.
            key=(j,t)
            span=None if span_cache is None else span_cache.get(key)
            if span is None:
                p1=clamp(peer.lateral_mm+dy*t);p2=clamp(peer.lateral_mm+dy*(t+1))
                yl=min(peer.lateral_mm,p1,p2);yh=max(peer.lateral_mm,p1,p2)
                span=(yl,yh,x+lo*t*50,x+lo*(t+1)*50,x+hi*t*50,x+hi*(t+1)*50)
                if span_cache is not None:
                    span_cache[key]=span
            yl,yh,l0,l1,h0,h1=span
            l=min(l0-a[0],l1-b[0]);h=max(h0-a[0],h1-b[0])
            if yl-max(a[1],b[1])<=LAT and yh-min(a[1],b[1])>=-LAT and guard.overlap_periodic(l,h,period,LONG):
                if witness is not None:
                    witness.append((j,t,"OBSERVED"))
                return False
            if res is not None:
                p0,y0=reserved(t);p1,y1=reserved(t+1)
                l,h=sorted((x+p0-a[0],x+p1-b[0]))
                if min(y0,y1)-max(a[1],b[1])<=LAT and max(y0,y1)-min(a[1],b[1])>=-LAT and guard.overlap_periodic(l,h,period,LONG):
                    if witness is not None:
                        witness.append((j,t,"RESERVATION"))
                    return False
    return True

def plan(snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold,*,prepared=True):
    car=snapshot.car(ident)
    # Pure caches bounded by a single planning call; no persistent cache
    # across ticks, weather, cars or independent replay streams.
    target_step=lru_cache(maxsize=2048)(ep.target_step) if prepared else ep.target_step
    envelope=lru_cache(maxsize=4096)(coupled.envelope) if prepared else coupled.envelope
    spans={} if prepared else None
    for hold in range(0,HOLD_TICKS+1,HOLD_SAMPLE) if allow_hold else (0,):
        path=trajectory(car,steps[ident],target,weather,hold,snapshot.half_width_mm-1200,
                        target_step=target_step,envelope=envelope)
        if path is not None and clear_projection(snapshot,steps,desired,manual,ident,path,reservations,span_cache=spans):
            return hold,path
    return None

class Controller:
    def __init__(self):
        self.intents={}
        self._evidence=[]
        self.last_tick=-1

    def evidence(self):
        return [dict(x) for x in self._evidence]

    def ordered_cars(self,snapshot,steps,flag,manual):
        """Original deterministic priority, preserved by default."""
        return snapshot.cars

    def baseline_requests(self,snapshot,steps,weather,flag,proposals,manual):
        """Original request policy; challengers may supply cooperative proposals."""
        return narrow.requests(snapshot,steps,weather,flag,proposals,manual)

    def observe_return(self,snapshot,steps,desired,manual,ident,weather,flag,reservations,old):
        """Optional observational hook. Default has no effect."""
        pass

    def plan_return(self,snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold):
        """Keep original planner callable for cached/uncached differential tests."""
        return plan(snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold)

    def abort_request(self,snapshot,steps,desired,manual,ident,weather,reservations):
        """Original bounded lateral braking on invalidated active plan."""
        dy=steps[ident]
        stop=dy-min(lat.ACCEL,abs(dy))*(1 if dy>=0 else -1)
        return (desired[ident][0],stop)

    def recovery_pending(self,old):
        return old is not None and old.phase=="RECOVERY" and old.age<RECOVERY_TICKS

    def fresh_plan(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        """Original fresh-plan eligibility and search, unchanged by default."""
        car=snapshot.car(ident)
        if steps[ident]!=0 or abs(car.lateral_mm)<=LAT:
            return None
        blocked=guard.blocked_peers(snapshot,steps,desired,manual,ident,desired[ident][0])
        if not (blocked or desired[ident][1]==0):
            return None
        targets=tuple(dict.fromkeys((desired[ident][0],max(0,car.speed_mm_s-SPEED_DELTA),
                                     min(pred.CAPS["green"],car.speed_mm_s+SPEED_DELTA))))
        candidates=[]
        for target in targets:
            found=self.plan_return(snapshot,steps,desired,manual,ident,weather,target,reservations,True)
            if found is not None:
                hold,path=found
                candidates.append((target,hold,path,1))
        return min(candidates,key=lambda c:(c[1],abs(c[0]-desired[ident][0]),c[0])) if candidates else None

    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        # A fresh factory instance is mandatory for each replay stream.
        if snapshot.tick!=self.last_tick+1:
            raise ValueError("nonsequential maneuver policy")
        self.last_tick=snapshot.tick
        desired=self.baseline_requests(snapshot,steps,weather,flag,proposals,manual)
        out=dict(desired);reservations={};self._evidence=[]
        for car in self.ordered_cars(snapshot,steps,flag,manual):
            i=car.id
            if i in manual:
                continue
            y=car.lateral_mm;dy=steps[i];old=self.intents.get(i)
            self.observe_return(snapshot,steps,desired,manual,i,weather,flag,reservations,old)
            if flag!="green" or snapshot.half_width_mm-1200<=LAT:
                # Preserve established flag/narrow behavior; no plan may
                # override a new race-control constraint.
                new=Intent("RECOVERY" if y or dy else "NORMAL",desired[i][0])
            elif y==0 and dy==0:
                new=Intent("ESCAPE" if desired[i][1] else "NORMAL",desired[i][0])
            else:
                settled=dy==0 and abs(y)>LAT
                active=old is not None and old.phase in ("CREATE_GAP","RETURN")
                new=None
                chosen=None
                if active and old.age<MAX_PLAN_AGE:
                    # Retain absolute target even when baseline changes.
                    # A fresh full projection is needed on every tick.
                    found=self.plan_return(snapshot,steps,desired,manual,i,weather,old.target,
                               reservations,settled and old.phase=="CREATE_GAP")
                    if found is not None:
                        hold,path=found
                        chosen=(old.target,hold,path,old.age+1)
                    else:
                        # Abort on new threats; decelerate lateral motion.
                        out[i]=self.abort_request(snapshot,steps,desired,manual,i,weather,reservations)
                        new=Intent("RECOVERY",desired[i][0],1)
                elif active:
                    new=Intent("RECOVERY",desired[i][0],1)
                elif self.recovery_pending(old):
                    new=Intent("RECOVERY",desired[i][0],old.age+1)
                else:
                    chosen=self.fresh_plan(snapshot,steps,desired,manual,i,weather,reservations,old)
                if chosen is not None:
                    target,hold,path,age=chosen
                    # First action of the chosen trajectory, already within
                    # ellipse. Revalidate against all cars in joint solver.
                    out[i]=(path[1][2],path[1][3])
                    reservations[i]=path
                    new=Intent("CREATE_GAP" if hold else "RETURN",target,age,hold)
                if new is None:
                    center=ep.target_step(y,dy,0)
                    new=Intent("RETURN" if desired[i][1]==center and center!=0 else
                               "HOLD" if dy==0 and desired[i][1]==0 else "ESCAPE",desired[i][0])
                    # Ordinary baseline returns are not latched as an active
                    # plan until they have an explicit reservation.
                    if new.phase=="RETURN":
                        new=Intent("NORMAL",desired[i][0])
            self.intents[i]=new
            self._evidence.append(dict(id=i,phase=new.phase,target_speed=new.target,
                                       age=new.age,predicted_hold=new.hold,request=list(out[i]),
                                       reserved=i in reservations))
        return out

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
