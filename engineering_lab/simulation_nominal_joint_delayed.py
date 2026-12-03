"""B1.8: delayed-command closed-loop screening, opt-in experiment.

Screen early-settle alternatives using the *actual B1.4 feedback policy*
after the common initial decision, rather than a fixed ordinary-policy
fallback. Manual histories are hypothetical, not taken from future
fixture data. Equal immutable manual conflicts limit the common nominal
forecast; no certificate is asserted beyond that limit. Actual episode
length, solver, contact checks, full-return gate unchanged.
"""
from copy import deepcopy
from itertools import product, combinations
from . import registry as reg
from . import simulation_nominal_joint_early_settle as early
from . import simulation_nominal_joint_neutralization as old
from . import simulation_nominal_joint_planner as b
from . import simulation_contingency_branch_audit as audit
from . import simulation_multiagent_episode as ep
from . import simulation_runner as runner

MODEL="causal-delayed-command-screen-v1"
HORIZON=80
MIN_COMMON=20
DWELLS=(1,16,40)
BRANCH_BUDGET=32

def histories(snapshot,proposals,manual):
    # Independent constant extremes and delayed switches for each car.
    # Other manuals keep their currently observed increment in the
    # delayed branches. Not the exhaustive set of possible histories.
    ids=tuple(sorted(manual))
    current={i:proposals[i][0]-snapshot.car(i).speed_mm_s for i in ids}
    out=[dict(dwell=1,dv=dict(zip(ids,ds))) for ds in product(*[
        sorted(set((-500,0,300,current[i]))) for i in ids])]
    for i in ids:
        for dwell in DWELLS[1:]:
            for dv in (-500,0,300):
                if dv==current[i]:
                    continue
                out.append(dict(dwell=dwell,dv=dict(current) | {i:dv}))
    unique={}
    for h in out:
        key=(h["dwell"],tuple(sorted(h["dv"].items())))
        unique.setdefault(key,h)
    return tuple(unique.values())

def manual_request(p,proposals,h,i,t,state):
    if t==0:
        return proposals[i][0]
    dv=proposals[i][0]-p["initial"][i][2] if t<h["dwell"] else h["dv"][i]
    return max(0,min(120000,state[2]+dv))

def common_horizon(p,proposals,h):
    fixed={}
    for i in sorted(p["manual"]):
        a=p["initial"][i];path=[a]
        for t in range(p["ticks"]):
            a=b.geometry.move(a,manual_request(p,proposals,h,i,t,a),0,p["length"])
            path.append(a)
        fixed[i]=tuple(path)
    hits=[hit for i,j in combinations(sorted(fixed),2)
          if (hit:=b.geometry.pair_conflict(p,i,fixed[i],j,fixed[j],reference=True))]
    hit=min(hits,key=lambda x:(x["tick"],x["pair"])) if hits else None
    return (p["ticks"] if hit is None else hit["tick"]),hit

def seed(controller,paths,snapshot,weather,flag,manual):
    # At this point the live ordinary policy has consumed this observation.
    # Clone only B1.4 state; no recursion into the challenger.
    c=old.Controller()
    for key in ("ordinary","rem","rem_tick","paths","index","environment","next_retry","records","last_tick"):
        setattr(c,key,deepcopy(getattr(controller,key)))
    if paths is not None:
        c.paths=paths;c.index=0
        c.environment=(weather,flag,frozenset(manual))
    return c

def rollout(c,p,proposals,h,snapshot,steps,rem,ordinary,n):
    s=snapshot;dy=dict(steps);carry=dict(rem)
    weather,flag=p["calendar"][0];manual=p["manual"]
    exposure={i:0 for i in p["ids"] if i not in manual}
    a,z=runner.pedals({"control":"automatic"},None,weather)
    num=(6000*a-10000*z)*50
    dv=(abs(num)//1000000)*(1 if num>=0 else -1)
    for t in range(n):
        state=b.observed(s,dy,carry)
        q=dict(proposals) if t==0 else {i:(
            manual_request(p,proposals,h,i,t,state[i]) if i in manual else
            max(0,min(120000,state[i][2]+dv)),0) for i in p["ids"]}
        if t==0:
            request=dict(ordinary)
            if c.paths is not None and c.suffix_valid(s,dy,weather,flag,q,manual):
                request={i:path[c.index+1][2:4] for i,path in c.paths.items()}
                c.index+=1
        else:
            c.observe_remainders(s.tick,carry)
            request=c(s,dy,weather,flag,q,manual)
        reg.require(all(request[i]==q[i] for i in manual),"manual authority")
        out=ep.advance(s,dy,carry,request,manual,weather,flag,
            solver="sparse",kernel="original",manual_contact_mode="strict")
        if out["status"]!="FEASIBLE":
            return dict(status=out["status"],ticks=t,costs=audit.costs(s,dy,exposure,manual))
        s=out["snapshot"];dy=out["steps"];carry=out["remainders"]
        for i in exposure:
            exposure[i]+=abs(s.car(i).lateral_mm)
    return dict(status="COMPLETE",ticks=n,costs=audit.costs(s,dy,exposure,manual))

def screen(controller,p,proposals,snapshot,steps,ordinary,base,candidate):
    weather,flag=p["calendar"][0];manual=p["manual"]
    problem=dict(p,ticks=HORIZON,calendar=((weather,flag),)*HORIZON)
    hs=histories(snapshot,proposals,manual);records=[]
    if len(hs)>BRANCH_BUDGET:
        return False,dict(reason="BRANCH_BUDGET_EXHAUSTED",required=len(hs),records=[])
    for h in hs:
        n,limit=common_horizon(problem,proposals,h)
        if n<MIN_COMMON:
            records.append(dict(hypothesis=h,horizon=n,forecast_limit=limit,comparison="UNRESOLVED_SHORT_PREFIX"))
            return False,dict(reason="UNRESOLVED_SHORT_PREFIX",required=len(hs),records=records)
        a=rollout(seed(controller,base,snapshot,weather,flag,manual),problem,proposals,h,
            snapshot,steps,controller.rem,ordinary,n)
        d=rollout(seed(controller,candidate,snapshot,weather,flag,manual),problem,proposals,h,
            snapshot,steps,controller.rem,ordinary,n)
        result=audit.compare(a,d)
        records.append(dict(hypothesis=h,horizon=n,forecast_limit=limit,reference=a,
            candidate=d,comparison=result))
        if result not in ("EQUAL_COST","CANDIDATE_IMPROVEMENT","REFERENCE_INCOMPLETE"):
            return False,dict(reason="UNRESOLVED_BRANCH",required=len(hs),records=records)
    return True,dict(reason="CONDITIONAL_PREFIX_PASS",required=len(hs),records=records)

class Controller(early.Controller):
    def __init__(self):
        super().__init__()
        self.capture=None

    def choose_paths(self,p,proposals,refpaths):
        paths,detail=super().choose_paths(p,proposals,refpaths)
        if detail.get("early_settle_accepted"):
            base,base_detail=old.Controller().choose_paths(p,proposals,refpaths)
            self.capture=(p,base,base_detail,refpaths)
        return paths,detail

    def attempt_plan(self,snapshot,steps,weather,flag,proposals,manual,ordinary,renewing,invalidated):
        self.capture=None
        paths,detail=super().attempt_plan(snapshot,steps,weather,flag,proposals,manual,
                                          ordinary,renewing,invalidated)
        if self.capture is None:
            return paths,detail
        p,base,base_detail,refpaths=self.capture
        self.capture=None
        if base is None and (renewing or invalidated) and refpaths is not None and (
                old.Controller().reference_acceptable(p,refpaths,proposals)):
            base=refpaths
            base_detail=dict(base_detail,reason="VERIFIED_REFERENCE_CONTINUATION")
        accepted,certificate=screen(self,p,proposals,snapshot,steps,ordinary,base,paths)
        detail=dict(detail,delayed_screen=certificate,delayed_accepted=accepted)
        for k in ("generated","prefilter","pair_checks"):
            detail[k]+=base_detail[k]
        if accepted:
            detail["reason"]="CONDITIONAL_PREFIX_PASS"
            return paths,detail
        detail["early_settle_accepted"]=False
        detail["reason"]=base_detail["reason"]
        return base,detail

def stream(row,width=5000,offsets=None,mode="strict",reference=False):
    return ep.stream(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,reference=reference,
        fleet_policy_factory=Controller,manual_contact_mode=mode)

def evaluate(row,width=5000,offsets=None,mode="strict"):
    return ep.evaluate(row,width,initial_offsets=offsets,solver="sparse",
        audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=Controller,manual_contact_mode=mode)
