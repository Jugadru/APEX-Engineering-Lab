"""Joint receding-horizon return proposal experiment, REV9.2.9.5.3.

A novel early request competes against the ordinary controller on a
cloned current joint state. Predict actual automatic responses using
the ordinary feedback policy and unchanged coupled joint solver.
Two explicit manual hypotheses (hold current requested speed; full
throttle after current tick), fixed observed weather/flag, 40 steps.
Only the selected first request is issued. No episode horizon, future
calendar, frozen trace, or driver-ID intervention enters decisions.

This is a bounded conditional rollout, NOT robust MPC or a guarantee.
No experimental intent is persisted: the ordinary state machine
remains authoritative, and every novel first action is reconsidered.
"""
from copy import deepcopy
from . import simulation_cooperative_gap as baseline
from . import simulation_rear_forecast_sensitivity as sweep
from . import simulation_multiagent_episode as ep
from . import simulation_multiagent as multi
from . import simulation_runner as runner
from . import simulation_predictive as pred
from . import simulation_persistent_maneuver as pm
from . import registry as reg

HORIZON=40
HYPOTHESES=("constant","full_throttle")

def proposal_controller(policy):
    """Clone just the ordinary policy state before making this tick's decision."""
    c=sweep.ForecastController(150,None)
    c.intents=dict(policy.intents)
    c.waited=dict(policy.waited)
    c.last_tick=policy.last_tick
    return c

def automatic_ids(snapshot,manual):
    return tuple(c.id for c in snapshot.cars if c.id not in manual)

def costs(snapshot,steps,ids):
    result={}
    for i in ids:
        y=snapshot.car(i).lateral_mm;dy=steps[i]
        stop=y+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        result[i]=(abs(y),abs(stop))
    return result

def future_proposals(snapshot,manual,weather,hypothesis):
    result={}
    a,b=runner.pedals({"control":"automatic"},None,weather)
    auto_dv=(6000*a-10000*b)*50//1000000
    for c in snapshot.cars:
        dv=(300 if hypothesis=="full_throttle" else 0) if c.id in manual else auto_dv
        result[c.id]=(max(0,min(pred.CAPS["green"],c.speed_mm_s+dv)),0)
    return result

def rollout(snapshot,steps,remainders,weather,flag,manual,first,ordinary,hypothesis):
    """A joint forecast with exact current remainder and physical solver.

    The already-advanced ordinary policy state is cloned independently
    for each branch. No hypothetical state is committed to the episode.
    """
    policy=deepcopy(ordinary)
    ids=automatic_ids(snapshot,manual)
    exposure={i:0 for i in ids}
    s=snapshot;dy=dict(steps);rem=dict(remainders)
    for k in range(HORIZON):
        requests=first if k==0 else policy(s,dict(dy),weather,flag,
                    future_proposals(s,manual,weather,hypothesis),manual)
        out=ep.advance(s,dy,rem,requests,manual,weather,flag,
                       solver="sparse",kernel="original",manual_contact_mode="strict")
        if out["status"]!="FEASIBLE":
            return dict(status=out["status"],ticks=k,costs={})
        s=out["snapshot"];dy=out["steps"];rem=out["remainders"]
        for i in ids:
            exposure[i]+=abs(s.car(i).lateral_mm)
    terminal=costs(s,dy,ids)
    return dict(status="COMPLETE",ticks=HORIZON,
        costs={i:(exposure[i],terminal[i][0],terminal[i][1]) for i in ids})

def compare_forecasts(ordinary,novel):
    """Require all three lateral costs to be nonworse for every automatic."""
    if ordinary["status"]!="COMPLETE" or novel["status"]!="COMPLETE":
        return dict(admissible=False,improved=False,reason="INCOMPLETE_FORECAST",worse=[])
    if set(ordinary["costs"])!=set(novel["costs"]):
        raise ValueError("forecast roster")
    worse=[];better=[]
    for i in sorted(ordinary["costs"]):
        a=ordinary["costs"][i];b=novel["costs"][i]
        if any(y>x for x,y in zip(a,b)):
            worse.append(i)
        if any(y<x for x,y in zip(a,b)):
            better.append(i)
    return dict(admissible=not worse,improved=bool(better) and not worse,
                reason="PEER_COST" if worse else "COMPARABLE",worse=worse,better=better)

class Controller:
    def __init__(self):
        self.ordinary=baseline.Controller()
        self.rem=None
        self.rem_tick=-1
        self.records=[]

    def observe_remainders(self,tick,remainders):
        self.rem_tick=tick
        self.rem=dict(remainders)

    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        reg.require(self.rem_tick==snapshot.tick and set(self.rem)==set(steps),
                    "joint forecast requires current remainders")
        candidate=proposal_controller(self.ordinary)
        ordinary=self.ordinary(snapshot,steps,weather,flag,proposals,manual)
        self.records=self.ordinary.evidence()
        decision=dict(status="BASELINE",reason="NO_NOVEL_ACTION",forecasts=[])
        chosen=ordinary
        if flag=="green" and snapshot.half_width_mm-1200> pm.LAT:
            novel=candidate(snapshot,steps,weather,flag,proposals,manual)
            novel_ids=sorted(a["id"] for a in candidate.evidence()
                             if a["early_shield_active"] and novel[a["id"]]!=ordinary[a["id"]])
            if novel_ids and novel!=ordinary:
                decision=dict(status="REJECTED",reason="FORECAST_GATE",novel_ids=novel_ids,forecasts=[])
                for hypothesis in HYPOTHESES:
                    a=rollout(snapshot,steps,self.rem,weather,flag,manual,ordinary,self.ordinary,hypothesis)
                    b=rollout(snapshot,steps,self.rem,weather,flag,manual,novel,self.ordinary,hypothesis)
                    check=compare_forecasts(a,b)
                    decision["forecasts"].append(dict(hypothesis=hypothesis,ordinary=a,novel=b,gate=check))
                    if not check["admissible"]:
                        break
                checks=[x["gate"] for x in decision["forecasts"]]
                if len(checks)==len(HYPOTHESES) and all(x["admissible"] for x in checks) and any(x["improved"] for x in checks):
                    chosen=novel
                    decision["status"]="ACCEPTED"
                    decision["reason"]="PARETO_FORECAST"
        for record in self.records:
            i=record["id"]
            if chosen[i]!=ordinary[i]:
                record.update(request=list(chosen[i]),phase="JOINT_PROPOSAL",reserved=False,
                              age=0,predicted_hold=0,target_speed=chosen[i][0])
            record["joint_decision"]=decision if i==self.records[0]["id"] else None
        return chosen

    def evidence(self):
        return deepcopy(self.records)

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
