"""B1.6 research only: counterfactual continuation after nominal selection.

Observe B1.5 without modifying its output or evidence. At each accepted
early-settle plan, reconstruct the B1.4 local alternative from the SAME
observation and cloned ordinary policy. Test both with independently
varied manual accelerations, applying identical known current commands.
No actual future event or command is fed to the probes. Follow a suffix
only while its predicted state and manual request match; otherwise
continue with the ordinary feedback policy. This is a conditional
rollout study, NOT robust MPC, reachability proof or a live filter.
"""
import argparse
import json
from copy import deepcopy
from itertools import product
from pathlib import Path
from . import registry as reg
from . import simulation_nominal_joint_early_settle as early
from . import simulation_nominal_joint_neutralization as old
from . import simulation_nominal_joint_planner as b
from . import simulation_multiagent_episode as ep
from . import simulation_runner as runner
from . import simulation_temporal_bottleneck as temporal
from . import simulation_rear_forecast_holdout as holdout

MODEL="offline-contingency-branch-audit-v1"
HORIZON=40
MANUAL_DV=(-500,0,300)

def hypotheses(snapshot,proposals,manual):
    ids=tuple(sorted(manual))
    domains=[tuple(sorted(set(MANUAL_DV+(proposals[i][0]-snapshot.car(i).speed_mm_s,))))
             for i in ids]
    reg.require(len(ids)<=3,"branch scope")
    return tuple(dict(zip(ids,d)) for d in product(*domains))

def costs(snapshot,steps,exposure,manual):
    return {c.id:(abs(c.lateral_mm),abs(c.lateral_mm+
        (1 if steps[c.id]>=0 else -1)*b.multi.stopping_distance(steps[c.id])),
        exposure[c.id]) for c in snapshot.cars if c.id not in manual}

def rollout(snapshot,steps,rem,weather,flag,manual,proposals,ordinary,first,paths,hypothesis,
            horizon=HORIZON):
    """Nominal suffix then ordinary fallback. First input is observed,
    later manual inputs are hypothetical. This is not a contingency
    optimizer; failed fallback may still have another feasible policy.
    """
    policy=deepcopy(ordinary)
    snap=snapshot;dy=dict(steps);carry=dict(rem)
    exposure={c.id:0 for c in snap.cars if c.id not in manual}
    active=paths is not None;lost=None;used=0
    throttle,brake=runner.pedals({"control":"automatic"},None,weather)
    num=(6000*throttle-10000*brake)*50
    auto_dv=(abs(num)//1000000)*(1 if num>=0 else -1)
    for k in range(horizon):
        q=dict(proposals) if k==0 else {c.id:(
            max(0,min(120000,c.speed_mm_s+(hypothesis[c.id] if c.id in manual else auto_dv))),0)
            for c in snap.cars}
        request=dict(first) if k==0 else policy(snap,dict(dy),weather,flag,q,manual)
        if active:
            current=b.observed(snap,dy,carry)
            if all(k+1<len(path) and current[i]==path[k] for i,path in paths.items()) and all(
                    q[i]==paths[i][k+1][2:4] for i in manual):
                request={i:path[k+1][2:4] for i,path in paths.items()}
                used+=1
            else:
                active=False;lost=k
        reg.require(all(request[i]==q[i] for i in manual),"manual authority")
        out=ep.advance(snap,dy,carry,request,manual,weather,flag,
            solver="sparse",kernel="original",manual_contact_mode="strict")
        if out["status"]!="FEASIBLE":
            return dict(status=out["status"],ticks=k,used_suffix=used,
                lost_suffix=lost,fixed_pairs=out["fixed_pairs"],costs=costs(snap,dy,exposure,manual))
        snap=out["snapshot"];dy=out["steps"];carry=out["remainders"]
        for i in exposure:
            exposure[i]+=abs(snap.car(i).lateral_mm)
    return dict(status="COMPLETE",ticks=horizon,used_suffix=used,lost_suffix=lost,
        fixed_pairs=[],costs=costs(snap,dy,exposure,manual))

def compare(reference,candidate):
    a,b=reference,candidate
    if a["status"]!="COMPLETE" or b["status"]!="COMPLETE":
        return "BOTH_INCOMPLETE" if a["status"]!="COMPLETE" and b["status"]!="COMPLETE" else (
            "CANDIDATE_INCOMPLETE" if b["status"]!="COMPLETE" else "REFERENCE_INCOMPLETE")
    worse=any(x>y for i in a["costs"] for x,y in zip(b["costs"][i],a["costs"][i]))
    better=any(x<y for i in a["costs"] for x,y in zip(b["costs"][i],a["costs"][i]))
    return "CANDIDATE_COST_REGRESSION" if worse else "CANDIDATE_IMPROVEMENT" if better else "EQUAL_COST"

class Observer(early.Controller):
    def __init__(self):
        super().__init__()
        self.captures=[]
        self.choice=None

    def choose_paths(self,p,proposals,refpaths):
        paths,detail=super().choose_paths(p,proposals,refpaths)
        if detail.get("early_settle_accepted"):
            base,base_detail=old.Controller().choose_paths(p,proposals,refpaths)
            self.choice=(p,paths,base,refpaths,base_detail)
        return paths,detail

    def attempt_plan(self,snapshot,steps,weather,flag,proposals,manual,ordinary,renewing,invalidated):
        self.choice=None
        paths,detail=super().attempt_plan(snapshot,steps,weather,flag,proposals,manual,ordinary,
                                         renewing,invalidated)
        if self.choice is not None:
            p,candidate,base,refpaths,base_detail=self.choice
            if base is None and (renewing or invalidated) and refpaths is not None and (
                    old.Controller().reference_acceptable(p,refpaths,proposals)):
                base=refpaths
            self.captures.append(dict(snapshot=snapshot,steps=dict(steps),rem=dict(self.rem),
                weather=weather,flag=flag,manual=frozenset(manual),proposals=dict(proposals),
                ordinary=deepcopy(self.ordinary),first=dict(ordinary),candidate=candidate,
                reference=base,base_reason=base_detail["reason"],horizon=p["ticks"]))
        self.choice=None
        return paths,detail

def examine(c):
    kwargs={k:c[k] for k in ("snapshot","steps","rem","weather","flag","manual","proposals","ordinary","first")}
    branches=[]
    for h in hypotheses(c["snapshot"],c["proposals"],c["manual"]):
        a=rollout(**kwargs,paths=c["reference"],hypothesis=h)
        d=rollout(**kwargs,paths=c["candidate"],hypothesis=h)
        branches.append(dict(hypothesis=h,reference=a,candidate=d,comparison=compare(a,d)))
    tally={}
    for branch in branches:
        key=branch["comparison"];tally[key]=tally.get(key,0)+1
    return dict(tick=c["snapshot"].tick,weather=c["weather"],flag=c["flag"],
        nominal_horizon=c["horizon"],reference_reason=c["base_reason"],
        reference_kind="SUFFIX" if c["reference"] is not None else "ORDINARY_FEEDBACK",
        initial=b.observed(c["snapshot"],c["steps"],c["rem"]),
        proposals=c["proposals"],candidate_sha256=reg.digest(c["candidate"]),
        reference_sha256=None if c["reference"] is None else reg.digest(c["reference"]),
        tally=tally,branches=branches)

def inspect(name,row,width,offsets,mode):
    digest=reg.digest(row);observer=Observer()
    frames=list(ep.stream(row,width,initial_offsets=offsets,solver="sparse",audit="integer",
        kernel="original",diagnostics=True,fleet_policy_factory=lambda:observer,manual_contact_mode=mode))
    plain=list(early.stream(row,width,offsets,mode))
    reg.require(frames==plain and reg.digest(row)==digest,"observer altered replay")
    baseline=list(old.stream(row,width,offsets,mode))
    first=next((x["tick"] for x,y in zip(frames,baseline)
        if any(x[k]!=y[k] for k in ("snapshot","steps","remainders","status"))),None)
    evidence=[examine(c) for c in observer.captures]
    result=dict(name=name,input_sha256=digest,observer_equal=True,
        first_physical_divergence=first,committed_ticks=sum(f["status"]=="FEASIBLE" for f in frames),
        trace_sha256=reg.digest([reg.digest(f) for f in frames]),accepted_plans=evidence)
    print("B16_CONTINGENCY_CASE "+json.dumps(dict(name=name,divergence=first,
        committed_ticks=result["committed_ticks"],plans=[{k:x[k] for k in
            ("tick","weather","flag","reference_kind","tally")} for x in evidence]),
        sort_keys=True),flush=True)
    return result

def collect(research):
    fixtures=list(temporal.critical_cases(research))
    fixtures.extend((c["name"],c["row"],c["width"],c["offsets"],"strict")
        for c in holdout.holdout_cases() if "-wet-" in c["name"]
        and ("rear-surge" in c["name"] or "two-auto-transition" in c["name"]))
    reg.require(len(fixtures)==7 and len({x[0] for x in fixtures})==7,"diagnostic coverage")
    cases={name:inspect(name,row,width,offsets,mode) for name,row,width,offsets,mode in fixtures}
    totals={}
    for c in cases.values():
        for plan in c["accepted_plans"]:
            for k,v in plan["tally"].items():
                totals[k]=totals.get(k,0)+v
    summary=dict(cases=len(cases),plans=sum(len(c["accepted_plans"]) for c in cases.values()),
        branches=sum(totals.values()),outcomes=totals,promotion="NOT_AUTHORIZED")
    print("B16_CONTINGENCY_GATE "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,model=MODEL,scope="OFFLINE_DIAGNOSTIC_ONLY",cases=cases,
        summary=summary,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    reg.publish_once(a.output,collect(a.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
