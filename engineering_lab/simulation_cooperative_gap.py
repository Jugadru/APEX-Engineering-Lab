"""REV9.2.9.5.1: bounded cooperative longitudinal gap creation.

An opt-in proposal policy, not a joint multi-tick feasibility proof.
A centred automatic helper behind a displaced automatic car may yield
longitudinal space. Use only current observations, one observed tick of
manual commands and the existing return guard. No future calendar data.
The unchanged solver and independent sweep audit retain final authority.
"""
from . import simulation_priority_maneuver as priority
from . import simulation_persistent_maneuver as pm
from . import simulation_multiagent_episode as ep
from . import simulation_return_guard as guard
from . import simulation_tactical_policy as tactical
from . import simulation_coupled as coupled

HELP_RADIUS=35000
REAR_RADIUS=60000
YIELD_DELTA=4000
MAX_REDUCTION=8000
HORIZON_MS=3000

def rear_threat(snapshot,helper,target,steps,manual,base):
    """Reject assistance if any currently same-corridor rear car could
    approach the helper's preventive gap at the requested lower speed."""
    for peer in snapshot.cars:
        if peer.id==helper.id:
            continue
        gap=tactical.signed_gap(helper.progress_mm,peer.progress_mm,snapshot.length_mm)
        if not -REAR_RADIUS<=gap<=0:
            continue
        if abs(peer.lateral_mm-helper.lateral_mm)>pm.LAT and not steps[peer.id]:
            continue
        speed=max(peer.speed_mm_s,base[peer.id][0])
        if gap*1000+max(0,speed-target)*HORIZON_MS>=-pm.LONG:
            return True
    return False

def assist(snapshot,steps,weather,flag,base,manual,order):
    """Return revised desired speeds and explicit assistance evidence.

    A helper is assigned at most once and is never a displaced/returning
    car. Preserve every lateral request and manual proposal. Helper may
    brake within the existing coupled envelope; no synthetic speed jump.
    """
    out=dict(base);evidence=[]
    if flag!="green" or snapshot.half_width_mm-1200<=pm.LAT:
        return out,evidence
    for own in order:
        i=own.id
        if i in manual or not own.lateral_mm:
            continue
        # Do not assist outward-moving escapes. Settled or inward motion
        # can be a return candidate; the normal guard identifies blockers.
        if own.lateral_mm*steps[i]>0:
            continue
        blocked=guard.blocked_peers(snapshot,steps,base,manual,i,base[i][0])
        if not blocked:
            continue
        candidates=[]
        for j in blocked:
            if j in manual or any(a["helper"]==j for a in evidence):
                continue
            peer=snapshot.car(j)
            if peer.lateral_mm or steps[j] or base[j][1]:
                continue
            gap=tactical.signed_gap(own.progress_mm,peer.progress_mm,snapshot.length_mm)
            if not -HELP_RADIUS<=gap<=0:
                continue
            # Request a bounded reduction, only when it actually opens a
            # longitudinal gap relative to the displaced car.
            target=max(0,peer.speed_mm_s-MAX_REDUCTION,
                       min(own.speed_mm_s,base[i][0])-YIELD_DELTA)
            target=min(target,base[j][0])
            lo,hi=coupled.envelope(peer.speed_mm_s,0,0,weather)
            requested=max(lo,min(hi,target))
            if requested>=base[j][0] or requested>=peer.speed_mm_s:
                continue
            if rear_threat(snapshot,peer,target,steps,manual,base):
                continue
            candidates.append((abs(gap),j,target,requested))
        if candidates:
            _,j,target,requested=min(candidates)
            out[j]=(requested,base[j][1])
            evidence.append(dict(focal=i,helper=j,target_speed=target,
                                 baseline_speed=base[j][0],requested_speed=requested))
    return out,evidence

class Controller(priority.Controller):
    def __init__(self):
        super().__init__()
        self.assistance=[]

    def baseline_requests(self,snapshot,steps,weather,flag,proposals,manual):
        base=super().baseline_requests(snapshot,steps,weather,flag,proposals,manual)
        order=self.ordered_cars(snapshot,steps,flag,manual)
        out,self.assistance=assist(snapshot,steps,weather,flag,base,manual,order)
        return out

    def evidence(self):
        # Keep existing per-car evidence, plus assistance keyed by helper.
        records={a["helper"]:a for a in self.assistance}
        result=super().evidence()
        for row in result:
            row["assistance"]=dict(records[row["id"]]) if row["id"] in records else None
        return result

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
