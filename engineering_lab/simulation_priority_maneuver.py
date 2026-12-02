"""REV9.2.9.5: causal maneuver priority challenger.

Prioritize already inward-moving reserved returns, then other persistent
returns, gap creation and waiting displaced cars. The old controller and
all constraints remain unchanged. This is an ordering heuristic, not
a proof of fairness, global optimality or future collision freedom.
"""
from . import simulation_persistent_maneuver as pm
from . import simulation_multiagent_episode as ep

WAIT_LIMIT=10000

class Controller(pm.Controller):
    def __init__(self):
        super().__init__()
        self.waited={}

    def ordered_cars(self,snapshot,steps,flag,manual):
        if flag!="green" or snapshot.half_width_mm-1200<=pm.LAT:
            return snapshot.cars
        def priority(car):
            i=car.id
            if i in manual:
                return (5,0,0,i)
            y=car.lateral_mm;dy=steps[i]
            previous=self.intents.get(i)
            active=previous is not None and previous.age<pm.MAX_PLAN_AGE
            if not (y or dy):
                phase=4
            elif active and previous.phase=="RETURN":
                phase=0 if y*dy<0 else 1
            elif active and previous.phase=="CREATE_GAP":
                phase=2
            else:
                phase=3
            # Waiting age is observed, not predicted. Stable ID is only
            # a final tie-break; do not claim starvation freedom.
            return (phase,-self.waited.get(i,0),abs(y),i)
        return tuple(sorted(snapshot.cars,key=priority))

    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        # Priority uses only history from this episode. Update after the
        # observation has been used, never from a future calendar.
        result=super().__call__(snapshot,steps,weather,flag,proposals,manual)
        self.waited={c.id:min(WAIT_LIMIT,self.waited.get(c.id,0)+1)
                     for c in snapshot.cars if c.id not in manual and
                     (c.lateral_mm or steps[c.id])}
        return result

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
