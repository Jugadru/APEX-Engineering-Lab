"""REV9.2.9.5.3: earlier causal return search challenger.

Only green wide-strip displaced automatic vehicles enter fresh_plan;
the inherited controller enforces these preconditions. Search while
moving laterally, rather than waiting to settle beyond the guard margin.
An observed recovery can be reconsidered on the next green tick,
but every accepted plan must pass the same full projection and reserve.
No lookahead to episode end, future weather, or recorded peer motion.
The original controller remains the reference and hard solver unchanged.
"""
from . import simulation_cooperative_gap as gap
from . import simulation_persistent_maneuver as pm
from . import simulation_predictive as pred
from . import simulation_multiagent_episode as ep

DELTAS=(-16000,-12000,-8000,-4000,0,4000,8000,12000,16000)

class RejectedController(gap.Controller):
    def recovery_pending(self,old):
        # Called only inside the inherited green/wide branch, and only
        # once a previous active plan has aborted. Revalidate every try;
        # no reservation survives a failed projection by force.
        return False

    def fresh_plan(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        car=snapshot.car(ident)
        dy=steps[ident]
        if ident in manual or not (car.lateral_mm or dy):
            return None
        targets={max(0,min(pred.CAPS["green"],car.speed_mm_s+d)) for d in DELTAS}
        targets.add(desired[ident][0])
        if old is not None and old.phase=="RECOVERY":
            targets.add(max(0,min(pred.CAPS["green"],old.target)))
        candidates=[]
        for target in sorted(targets):
            found=self.plan_return(snapshot,steps,desired,manual,ident,weather,target,
                                   reservations,dy==0)
            if found is not None:
                hold,path=found
                candidates.append((target,hold,path,1))
        if not candidates:
            return None
        # Earliest centre arrival, then nearest ordinary speed request.
        return min(candidates,key=lambda c:(len(c[2]),abs(c[0]-desired[ident][0]),c[0]))

ISOLATION_TICKS=140

def longitudinally_isolated(snapshot,ident,horizon=ISOLATION_TICKS):
    """Conservative all-peer reachable longitudinal intervals, exact carry bound.

    Per tick the widest longitudinal envelope is [-500,+300] mm/s
    (dry full brake/acceleration). Wet and coupled lateral constraints
    only reduce it. Include all lateral positions, both directions of
    relative closing and periodic wrap; a possible overlap vetoes the
    novel early search, not the original controller.
    """
    own=snapshot.car(ident)
    period=snapshot.length_mm*1000
    margin=pm.LONG
    for peer in snapshot.cars:
        if peer.id==ident:
            continue
        x=(peer.progress_mm-own.progress_mm)*1000
        lo=hi=x
        for t in range(1,horizon+1):
            oldlo,oldhi=lo,hi
            lo+=50*(max(0,peer.speed_mm_s-500*t)-min(120000,own.speed_mm_s+300*t))
            hi+=50*(min(120000,peer.speed_mm_s+300*t)-max(0,own.speed_mm_s-500*t))
            if pm.guard.overlap_periodic(min(oldlo,lo),max(oldhi,hi),period,margin):
                return False
    return True

class Controller(RejectedController):
    """Restricted early-return repair; keep ordinary planning in traffic."""
    def __init__(self):
        super().__init__()
        self.isolated=False
        self.early_active=set()

    def observe_return(self,snapshot,steps,desired,manual,ident,weather,flag,reservations,old):
        car=snapshot.car(ident)
        self.isolated=(flag=="green" and snapshot.half_width_mm-1200>pm.LAT
            and (car.lateral_mm or steps[ident]) and longitudinally_isolated(snapshot,ident))
        if old is None or old.phase not in ("RETURN","CREATE_GAP") or not (car.lateral_mm or steps[ident]) or flag!="green":
            self.early_active.discard(ident)

    def recovery_pending(self,old):
        return False if self.isolated else gap.Controller.recovery_pending(self,old)

    def plan_return(self,snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold):
        if ident in self.early_active and not self.isolated:
            return None
        return gap.Controller.plan_return(self,snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold)

    def abort_request(self,snapshot,steps,desired,manual,ident,weather,reservations):
        self.early_active.discard(ident)
        return super().abort_request(snapshot,steps,desired,manual,ident,weather,reservations)

    def fresh_plan(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        self.early_active.discard(ident)
        original=gap.Controller.fresh_plan(self,snapshot,steps,desired,manual,ident,weather,reservations,old)
        if original is not None or not self.isolated:
            return original
        result=super().fresh_plan(snapshot,steps,desired,manual,ident,weather,reservations,old)
        if result is None or len(result[2])-1>ISOLATION_TICKS:
            return None
        self.early_active.add(ident)
        return result

def rejected_stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    """Preserve the known rejected experiment for reproducible diagnostics."""
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=RejectedController,manual_contact_mode=manual_contact_mode)

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
