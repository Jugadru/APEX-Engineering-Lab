"""Experimental rear-threat shield for early return, REV9.2.9.5.3 repair.

A nominal return must pass the original full projection. An additional
manual-rear contingency check protects NEW early plans. It considers
a bounded accelerating manual rival and a conservative ego progress
forecast through the return, reserve and a fresh lateral escape.
This is a sufficient veto in a specified forecast, not a robust
reachability proof for arbitrary future inputs. No future flags or
commands, no changed sporting cap, no changed physical solver.
Original settled planning and cooldown remain the fallback.
"""
from . import simulation_cooperative_gap as baseline
from . import simulation_early_return as early
from . import simulation_persistent_maneuver as pm
from . import simulation_multiagent_episode as ep
from . import simulation_tactical_policy as tactical
from . import simulation_lateral as lat
from . import simulation_predictive as pred

# Full manual throttle adds at most 300 mm/s per 50 ms tick in runner.
MANUAL_DV=300
# This is a hypothetical progress bound for the shield, NOT a green cap.
CONTINGENCY_SPEED=pred.CAPS["safety_car"]

def escape_ticks(width):
    """Time to reach preventive lateral clearance from the centre."""
    y=dy=0
    target=min(lat.TARGET,width)
    if target<=pm.LAT:
        return None
    for t in range(1,pm.guard.MAX_RETURN_TICKS+1):
        dy=ep.target_step(y,dy,target)
        y+=dy
        if y>pm.LAT:
            return t
    return None

def rear_veto(snapshot,desired,manual,ident,path,*,manual_dv=MANUAL_DV,ego_cap=CONTINGENCY_SPEED):
    """Return the first rear contingency conflict (or None).

    All rear manual rivals are inspected, including periodic wrap.
    Their upper progress uses full throttle from observed/current
    requested speed; ego progress uses min(path speed, contingency
    speed) and can therefore be lower than nominal. Continue for an
    additional escape interval after the existing post-return reserve.
    This is deliberately conservative; the ordinary policy is retained
    when new early eligibility is vetoed.
    """
    if type(manual_dv) is not int or not 0<=manual_dv<=MANUAL_DV:
        raise ValueError("manual acceleration forecast")
    if ego_cap not in (None,CONTINGENCY_SPEED):
        raise ValueError("ego progress forecast")
    own=snapshot.car(ident)
    extra=escape_ticks(snapshot.half_width_mm-1200)
    if extra is None:
        return dict(reason="NO_ESCAPE_CORRIDOR")
    horizon=len(path)-1+extra
    ego=[0]
    for t in range(1,horizon+1):
        v=path[min(t,len(path)-1)][2]
        ego.append(ego[-1]+(v if ego_cap is None else min(v,ego_cap))*50)
    for peer in snapshot.cars:
        j=peer.id
        if j==ident or j not in manual:
            continue
        gap=tactical.signed_gap(own.progress_mm,peer.progress_mm,snapshot.length_mm)
        if gap>0:
            continue
        x=gap*1000
        v=max(peer.speed_mm_s,desired[j][0])
        for t in range(1,horizon+1):
            v=min(pred.CAPS["green"],v+manual_dv)
            x+=v*50
            if x-ego[t]>=-pm.LONG:
                return dict(reason="REAR_CONTINGENCY",peer=j,segment=t-1,
                            gap_mm=gap,escape_ticks=extra)
    return None

class Controller(baseline.Controller):
    def __init__(self):
        super().__init__()
        self.early_active=set()
        self.vetoes={}

    def observe_return(self,snapshot,steps,desired,manual,ident,weather,flag,reservations,old):
        self.vetoes.pop(ident,None)
        c=snapshot.car(ident)
        if (flag!="green" or not (c.lateral_mm or steps[ident]) or old is None
                or old.phase not in ("RETURN","CREATE_GAP") or old.age>=pm.MAX_PLAN_AGE):
            self.early_active.discard(ident)

    def contingency_veto(self,snapshot,desired,manual,ident,path):
        """Default forecast unchanged; offline sensitivity subclasses may vary it."""
        return rear_veto(snapshot,desired,manual,ident,path)

    def plan_return(self,snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold):
        result=super().plan_return(snapshot,steps,desired,manual,ident,weather,target,reservations,allow_hold)
        if result is not None and ident in self.early_active:
            veto=self.contingency_veto(snapshot,desired,manual,ident,result[1])
            if veto is not None:
                self.vetoes[ident]=veto
                return None
        return result

    def abort_request(self,snapshot,steps,desired,manual,ident,weather,reservations):
        if ident in self.early_active:
            self.early_active.discard(ident)
            if ident in self.vetoes:
                c=snapshot.car(ident)
                side=1 if c.lateral_mm>0 or (c.lateral_mm==0 and steps[ident]>0) else -1
                target=side*min(lat.TARGET,snapshot.half_width_mm-1200)
                return desired[ident][0],ep.target_step(c.lateral_mm,steps[ident],target)
        return super().abort_request(snapshot,steps,desired,manual,ident,weather,reservations)

    def early_eligible(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        """Default unchanged; offline interventions may disable new early plans."""
        return True

    def fresh_plan(self,snapshot,steps,desired,manual,ident,weather,reservations,old):
        # Prefer an existing ordinary plan to keep validated behavior.
        original=super().fresh_plan(snapshot,steps,desired,manual,ident,weather,reservations,old)
        if original is not None:
            return original
        if not self.early_eligible(snapshot,steps,desired,manual,ident,weather,reservations,old):
            return None
        c=snapshot.car(ident);dy=steps[ident]
        if ident in manual or not (c.lateral_mm or dy):
            return None
        targets={max(0,min(pred.CAPS["green"],c.speed_mm_s+d)) for d in early.DELTAS}
        targets.add(desired[ident][0])
        candidates=[]
        for target in sorted(targets):
            result=pm.plan(snapshot,steps,desired,manual,ident,weather,target,reservations,dy==0)
            if result is None:
                continue
            hold,path=result
            veto=self.contingency_veto(snapshot,desired,manual,ident,path)
            if veto is not None:
                self.vetoes[ident]=veto
                continue
            candidates.append((target,hold,path,1))
        if not candidates:
            return None
        self.early_active.add(ident)
        self.vetoes.pop(ident,None)
        return min(candidates,key=lambda a:(len(a[2]),abs(a[0]-desired[ident][0]),a[0]))

    def evidence(self):
        result=super().evidence()
        for a in result:
            a["early_shield_active"]=a["id"] in self.early_active
            a["rear_veto"]=self.vetoes.get(a["id"])
        return result

def stream(row,width=5000,initial_offsets=None,reference=False,manual_contact_mode="strict"):
    return ep.stream(row,width,reference=reference,initial_offsets=initial_offsets,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)

def evaluate(row,width=5000,initial_offsets=None,manual_contact_mode="strict"):
    return ep.evaluate(row,width,initial_offsets=initial_offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=manual_contact_mode)
