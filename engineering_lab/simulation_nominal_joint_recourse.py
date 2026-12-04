"""B1.7: bounded conditional recourse for early-settle proposals.

Preserve B1.4 as the local alternative. A B1.5 replacement must survive
all declared independent manual hypotheses in the same 40-tick window.
For a bad branch, try a branch-specific joint continuation after the
common first action. Require actual solver reproduction and independent
terminal trajectory verification. Retain certified alternative suffixes;
use only on exact observed state, manual request and environment match.

This is finite conditional scenario screening, NOT a robust MPC proof.
Both-incomplete branches remain unresolved and reject novel proposals.
No actual future commands, calendar, episode length or fixture ID enter
the controller. Original strict episode and acceptance rules unchanged.
"""
from . import registry as reg
from . import simulation_contingency_branch_audit as audit
from . import simulation_nominal_joint_early_settle as early
from . import simulation_nominal_joint_neutralization as old
from . import simulation_nominal_joint_prefix as prefix
from . import simulation_nominal_joint_planner as b
from . import simulation_multiagent_episode as ep
from . import simulation_runner as runner

MODEL="causal-conditional-recourse-v1"
BRANCH_LIMIT=16
REPAIR_LIMIT=2
REPAIR_HORIZON=80
GOOD=frozenset(("EQUAL_COST","CANDIDATE_IMPROVEMENT","REFERENCE_INCOMPLETE"))

def admissible_comparison(comparison):
    # A candidate completing a branch that the reference cannot is
    # evidence of feasible progress, not a comparable cost improvement.
    return comparison in GOOD

def action_at(paths,index):
    return {i:path[index+1][2:4] for i,path in paths.items()}

def matching(paths,index,snapshot,steps,rem,proposals,manual):
    if index<0 or set(paths)!=set(steps):
        return False
    current=b.observed(snapshot,steps,rem)
    return all(index+1<len(path) and current[i]==path[index]
               for i,path in paths.items()) and all(
               proposals[i]==paths[i][index+1][2:4] for i in manual)

def repair(args,candidate,hypothesis):
    """Find recourse after exactly the chosen common first action.

    New horizon is hypothetical and starts at the next observed state.
    Never declare a branch safe solely because its forecast is truncated.
    It must cover the full common comparison window and the new tail
    must be independently verified and terminal-settled.
    """
    s=args["snapshot"];steps=args["steps"];rem=args["rem"]
    manual=args["manual"];weather=args["weather"];flag=args["flag"]
    request=action_at(candidate,0)
    reg.require(all(request[i]==args["proposals"][i] for i in manual),
                "common first manual authority")
    out=ep.advance(s,steps,rem,request,manual,weather,flag,
        solver="sparse",kernel="original",manual_contact_mode="strict")
    if out["status"]!="FEASIBLE" or out["selected"]!=request:
        return None,dict(reason="FIRST_ACTION_NOT_REPRODUCED",generated=0,prefilter=0,pair_checks=0)
    snap=out["snapshot"];dy=out["steps"];carry=out["remainders"]
    throttle,brake=runner.pedals({"control":"automatic"},None,weather)
    num=(6000*throttle-10000*brake)*50
    dv=(abs(num)//1000000)*(1 if num>=0 else -1)
    q={c.id:(max(0,min(120000,c.speed_mm_s+(hypothesis[c.id] if c.id in manual else dv))),0)
       for c in snap.cars}
    p=b.problem(snap,dy,carry,weather,flag,manual)
    p=dict(p,ticks=REPAIR_HORIZON,calendar=((weather,flag),)*REPAIR_HORIZON)
    p,limit=prefix.forecast_prefix(p,q)
    if p is None or p["ticks"]<audit.HORIZON-1:
        return None,dict(reason="REPAIR_FORECAST_LIMIT",generated=0,prefilter=0,pair_checks=0,
                         forecast_limit=limit["forecast_limit"])
    paths,detail=b.build_plan(p,q,None,terminal_reserve=prefix.TERMINAL_RESERVE)
    if paths is None:
        return None,detail
    reg.require(b.verify(p,paths,q),"recourse tail verification")
    full={i:(candidate[i][0],)+path for i,path in paths.items()}
    reg.require(action_at(full,0)==request,"recourse first action mismatch")
    return full,detail

def screen(args,reference,candidate,repair_limit=REPAIR_LIMIT):
    hypotheses=audit.hypotheses(args["snapshot"],args["proposals"],args["manual"])
    if len(hypotheses)>BRANCH_LIMIT:
        return False,(),dict(reason="BRANCH_BUDGET_EXHAUSTED",branches=0,
            required=len(hypotheses),repairs=0,repair_accepted=0,
            generated=0,prefilter=0,pair_checks=0,outcomes={})
    alternatives=[];outcomes={};records=[];repairs=0;repair_accepted=0
    counts=dict(generated=0,prefilter=0,pair_checks=0)
    for h in hypotheses:
        a=audit.rollout(**args,paths=reference,hypothesis=h)
        d=audit.rollout(**args,paths=candidate,hypothesis=h)
        comparison=audit.compare(a,d)
        before=comparison
        if not admissible_comparison(comparison) and repairs<repair_limit:
            # If the two forecasts already hit an identical immutable
            # manual conflict, no automatic branch can remove it.
            fixed=(a["status"]==d["status"]=="FIXED_MANUAL_CONTACT"
                   and a["ticks"]==d["ticks"] and a["fixed_pairs"]==d["fixed_pairs"])
            if not fixed:
                repairs+=1
                alt,detail=repair(args,candidate,h)
                for key in counts:
                    counts[key]+=detail[key]
                if alt is not None:
                    repaired=audit.rollout(**args,paths=alt,hypothesis=h)
                    check=audit.compare(a,repaired)
                    if admissible_comparison(check) and repaired["status"]=="COMPLETE" and repaired["used_suffix"]==audit.HORIZON:
                        alternatives.append(alt)
                        repair_accepted+=1;comparison=check
        outcomes[comparison]=outcomes.get(comparison,0)+1
        records.append(dict(hypothesis=h,before=before,after=comparison))
        if not admissible_comparison(comparison):
            # All required branches must be accepted. Stop at first
            # blocker; report incomplete coverage rather than a pass.
            return False,(),dict(reason="UNRESOLVED_CONTINGENCY",branches=len(records),
                required=len(hypotheses),repairs=repairs,repair_accepted=repair_accepted,
                outcomes=outcomes,records=records,**counts)
    return True,tuple(alternatives),dict(reason="CONDITIONAL_BRANCH_PASS",
        branches=len(records),required=len(hypotheses),repairs=repairs,
        repair_accepted=repair_accepted,outcomes=outcomes,records=records,**counts)

class Controller(early.Controller):
    def __init__(self):
        super().__init__()
        self.capture=None
        self.bank=()
        self.bank_tick=-1
        self.bank_environment=None

    def choose_paths(self,p,proposals,refpaths):
        paths,detail=super().choose_paths(p,proposals,refpaths)
        if detail.get("early_settle_accepted"):
            base,base_detail=old.Controller().choose_paths(p,proposals,refpaths)
            self.capture=(base,base_detail,refpaths,p)
        return paths,detail

    def attempt_plan(self,snapshot,steps,weather,flag,proposals,manual,ordinary,renewing,invalidated):
        self.capture=None
        paths,detail=super().attempt_plan(snapshot,steps,weather,flag,proposals,manual,
                                          ordinary,renewing,invalidated)
        if self.capture is None:
            if paths is not None or invalidated:
                self.bank=()
            return paths,detail
        base,base_detail,refpaths,p=self.capture
        self.capture=None
        if base is None and (renewing or invalidated) and refpaths is not None and (
                old.Controller().reference_acceptable(p,refpaths,proposals)):
            base=refpaths
            base_detail=dict(base_detail,reason="VERIFIED_REFERENCE_CONTINUATION")
        args=dict(snapshot=snapshot,steps=dict(steps),rem=dict(self.rem),weather=weather,
            flag=flag,manual=manual,proposals=dict(proposals),ordinary=self.ordinary,first=ordinary)
        accepted,alternatives,certificate=screen(args,base,paths)
        detail=dict(detail,contingency=certificate,contingency_accepted=accepted)
        for key in ("generated","prefilter","pair_checks"):
            detail[key]+=certificate[key]+base_detail[key]
        if accepted:
            self.bank=alternatives
            self.bank_tick=snapshot.tick
            self.bank_environment=(weather,flag,frozenset(manual))
            detail["reason"]="CONDITIONAL_BRANCH_PASS"
            return paths,detail
        detail["early_settle_accepted"]=False
        detail["reason"]=base_detail["reason"]
        if base is not None or invalidated:
            self.bank=()
        return base,detail

    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        # A previously computed branch may replace an invalid nominal
        # suffix only on exact observation match, never on an inferred
        # driver intention or future calendar.
        adopted=False
        if self.bank and not self.suffix_valid(snapshot,steps,weather,flag,proposals,manual):
            index=snapshot.tick-self.bank_tick
            if self.bank_environment==(weather,flag,frozenset(manual)):
                for paths in self.bank:
                    if matching(paths,index,snapshot,steps,self.rem,proposals,manual):
                        self.paths=paths;self.index=index
                        self.environment=self.bank_environment
                        adopted=True
                        break
            self.bank=()
        out=super().__call__(snapshot,steps,weather,flag,proposals,manual)
        if adopted and self.records:
            self.records[0]["nominal_joint"]["recourse_adopted"]=True
        return out

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
