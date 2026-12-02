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

class Controller(gap.Controller):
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

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
