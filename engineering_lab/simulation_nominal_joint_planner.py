"""Stage B1: causal nominal joint trajectory planner, opt-in research.

Only current observation, current manual requests and observed environment
enter the controller. A fixed 100-tick hypothetical horizon, repeated
observed manual speed increment, constant observed weather/flag. No actual
future calendar, scenario ID, episode length, oracle witness or trace.
Use shared pure lattice motion/pair primitives, not offline report/search.
Persist a joint suffix and invalidate on observed state/command/environment
mismatch. Original solver remains authoritative. Not robust MPC or release.
"""
from copy import deepcopy
from itertools import combinations
from . import registry as reg
from . import simulation_cooperative_gap as baseline
from . import simulation_multiagent_episode as ep
from . import simulation_multiagent as multi
from . import simulation_coupled as coupled
from . import simulation_lateral as lat
from . import simulation_predictive as pred
from . import simulation_runner as runner
from . import simulation_joint_trajectory_oracle as geometry

HORIZON=100
RETRY_TICKS=10
RENEW_REMAINING=40
PAIR_BUDGET=12000
DELTAS=(-8000,-4000,0,4000,8000)
RELEASES=(10,20,30,40,50,60)
MODEL="causal-nominal-joint-v1.1"

def observed(snapshot,steps,remainders):
    return {c.id:(c.progress_mm,c.lateral_mm,c.speed_mm_s,steps[c.id],remainders[c.id])
            for c in snapshot.cars}

def problem(snapshot,steps,remainders,weather,flag,manual):
    return dict(ids=tuple(c.id for c in snapshot.cars),manual=frozenset(manual),
        initial=observed(snapshot,steps,remainders),length=snapshot.length_mm,
        width=snapshot.half_width_mm,ticks=HORIZON,calendar=((weather,flag),)*HORIZON)

def manual_paths(p,proposals):
    paths={}
    for i in sorted(p["manual"]):
        state=p["initial"][i];path=[state]
        first=proposals[i]
        reg.require(first[1]==0 and state[3]==0,"manual lateral scope")
        dv=first[0]-state[2]
        for t in range(p["ticks"]):
            v=first[0] if t==0 else max(0,min(120000,state[2]+dv))
            state=geometry.move(state,v,0,p["length"]);path.append(state)
        paths[i]=tuple(path)
    return paths

def path_cost(path):
    return (abs(path[-1][1]),abs(path[-1][1]+(1 if path[-1][3]>=0 else -1)*
            multi.stopping_distance(path[-1][3])),sum(abs(a[1]) for a in path[1:]))

def nominal_reference(p,snapshot,steps,remainders,proposals,ordinary,first,manual):
    """Forecast the ordinary feedback policy, not an actual future replay."""
    policy=deepcopy(ordinary);fixed=manual_paths(p,proposals)
    paths={i:[p["initial"][i]] for i in p["ids"]}
    s=snapshot;dy=dict(steps);rem=dict(remainders)
    weather,flag=p["calendar"][0]
    a,b=runner.pedals({"control":"automatic"},None,weather)
    num=(6000*a-10000*b)*50
    auto_dv=(abs(num)//1000000)*(1 if num>=0 else -1)
    for t in range(p["ticks"]):
        if t==0:
            requests=first
        else:
            q={c.id:(fixed[c.id][t+1][2],0) if c.id in manual else
                (max(0,min(120000,c.speed_mm_s+auto_dv)),0) for c in s.cars}
            requests=policy(s,dict(dy),weather,flag,q,manual)
        out=ep.advance(s,dy,rem,requests,manual,weather,flag,
            solver="sparse",kernel="original",manual_contact_mode="strict")
        if out["status"]!="FEASIBLE":
            return None,t
        s=out["snapshot"];dy=out["steps"];rem=out["remainders"]
        for i,state in observed(s,dy,rem).items():
            paths[i].append(state)
    return {i:tuple(path) for i,path in paths.items()},p["ticks"]

def schedules(p,i):
    yield (0,0,0)
    for side in (-1,1):
        for start in (0,10):
            for release in RELEASES:
                if start<release<p["ticks"]:
                    yield side,start,release

def auto_path(p,i,schedule,target):
    side,start,release=schedule
    state=p["initial"][i];path=[state];width=p["width"]-1200
    for t,(weather,flag) in enumerate(p["calendar"]):
        lateral=side*min(lat.TARGET,width) if start<=t<release else 0
        dy=ep.target_step(state[1],state[3],lateral)
        lo,hi=coupled.envelope(state[2],state[3],dy,weather)
        hi=min(hi,pred.CAPS[flag])
        if lo>hi:
            return None
        v=min({lo,hi,max(lo,min(hi,state[2]))},
              key=lambda v:(abs(v-target),abs(v-state[2]),v))
        state=geometry.move(state,v,dy,p["length"])
        stop=state[1]+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        if abs(state[1])>width or abs(stop)>width:
            return None
        path.append(state)
    return tuple(path) if state[1]==state[3]==0 else None

def compatible(p,i,a,j,b,reference=False):
    return geometry.pair_conflict(p,i,a,j,b,reference=reference) is None

def verify(p,paths,proposals):
    if set(paths)!=set(p["ids"]):
        return False
    fixed=manual_paths(p,proposals)
    for i,path in paths.items():
        if len(path)!=p["ticks"]+1 or path[0]!=p["initial"][i]:
            return False
        if i in fixed:
            if path!=fixed[i]:
                return False
        elif not geometry.validate_path(p,i,path) or path[-1][1] or path[-1][3]:
            # geometry.validate_path uses only physical constraints for auto.
            return False
    return all(compatible(p,i,paths[i],j,paths[j],True)
               for i,j in combinations(p["ids"],2))

def terminal_settled(path,reserve=0):
    return len(path)>reserve and all(a[1]==a[3]==0 for a in path[-(reserve+1):])

def build_plan(p,proposals,refpaths,terminal_reserve=0,
               schedule_factory=schedules,speed_deltas=DELTAS,path_rank=None,
               skip_clear=True):
    """Finite joint search with default B1.4 semantics.

    Explicit opt-in hooks let experimental callers vary the library and
    ranking without modifying the verified reference variant.
    """
    fixed=manual_paths(p,proposals)
    autos=tuple(i for i in p["ids"] if i not in p["manual"])
    domains={};generated=0;prefilter=0
    if skip_clear and refpaths is not None and all((terminal_settled(refpaths[i],terminal_reserve) if terminal_reserve else path_cost(refpaths[i])[:2]==(0,0)) for i in autos):
        return None,dict(reason="REFERENCE_TERMINAL_CLEAR",generated=0,prefilter=0,pair_checks=0)
    for i in autos:
        values={max(0,min(120000,p["initial"][i][2]+d)) for d in speed_deltas}
        values.add(proposals[i][0])
        values.update(p["initial"][j][2] for j in fixed)
        unique=set();seen=set()
        for schedule in schedule_factory(p,i):
            for target in sorted(values):
                generated+=1
                path=auto_path(p,i,schedule,target)
                if path is None or path in seen or not terminal_settled(path,terminal_reserve):
                    continue
                seen.add(path)
                # Never improve total lateral exposure by making another
                # automatic worse within the nominal reference prediction.
                if refpaths is not None and any(a>b for a,b in
                        zip(path_cost(path),path_cost(refpaths[i]))):
                    continue
                good=True
                for j,peer in fixed.items():
                    prefilter+=1
                    if not compatible(p,i,path,j,peer):
                        good=False;break
                if good:
                    unique.add(path)
        def rank(path):
            pace=sum(abs(a[2]-proposals[i][0]) for a in path[1:])
            return ((path_cost(path),pace,path) if path_rank is None
                    else path_rank(path,pace))
        domains[i]=tuple(sorted(unique,key=rank))
    for i,j in combinations(fixed,2):
        if not compatible(p,i,fixed[i],j,fixed[j]):
            return None,dict(reason="NOMINAL_FIXED_MANUAL_CONFLICT",
                generated=generated,prefilter=prefilter,pair_checks=0)
    order=tuple(sorted(autos,key=lambda i:(len(domains[i]),i)))
    checks=0;exhausted=False;selected={}
    def visit(depth):
        nonlocal checks,exhausted
        if depth==len(order):
            return dict(fixed) | dict(selected)
        i=order[depth]
        for path in domains[i]:
            ok=True
            for j,peer in selected.items():
                if checks>=PAIR_BUDGET:
                    exhausted=True;return None
                checks+=1
                if not compatible(p,i,path,j,peer):
                    ok=False;break
            if ok:
                selected[i]=path
                found=visit(depth+1)
                del selected[i]
                if found is not None:
                    return found
            if exhausted:
                return None
        return None
    paths=visit(0)
    if paths is not None:
        reg.require(verify(p,paths,proposals),"nominal witness failed independent sweep")
    return paths,dict(reason="WITNESS" if paths is not None else
        "BUDGET_EXHAUSTED" if exhausted else "LIBRARY_EXHAUSTED",
        generated=generated,prefilter=prefilter,pair_checks=checks)

class Controller:
    def __init__(self):
        self.ordinary=baseline.Controller()
        self.rem=None;self.rem_tick=-1
        self.paths=None;self.index=0;self.environment=None
        self.next_retry=0;self.records=[];self.last_tick=-1

    def observe_remainders(self,tick,remainders):
        self.rem_tick=tick;self.rem=dict(remainders)

    def eligible(self,snapshot,flag):
        return (2<=len(snapshot.cars)<=4 and flag=="green" and
                snapshot.half_width_mm-1200>geometry.col.LAT)

    def plan_length(self):
        return 0 if self.paths is None else len(next(iter(self.paths.values())))-1

    def forecast_problem(self,snapshot,steps,remainders,weather,flag,manual,proposals):
        return problem(snapshot,steps,remainders,weather,flag,manual),{}

    def choose_paths(self,p,proposals,refpaths):
        return build_plan(p,proposals,refpaths)

    def reference_acceptable(self,p,paths,proposals):
        return verify(p,paths,proposals)

    def attempt_plan(self,snapshot,steps,weather,flag,proposals,manual,ordinary,renewing,invalidated):
        p,extra=self.forecast_problem(snapshot,steps,self.rem,weather,flag,manual,proposals)
        if p is None:
            return None,dict(generated=0,prefilter=0,pair_checks=0,
                reference_forecast_ticks=0,renewal=renewing,**extra)
        refpaths,ticks=nominal_reference(p,snapshot,steps,self.rem,proposals,
                                        self.ordinary,ordinary,manual)
        paths,detail=self.choose_paths(p,proposals,refpaths)
        detail.update(extra,reference_forecast_ticks=ticks,renewal=renewing)
        if paths is None and (renewing or invalidated) and refpaths is not None and self.reference_acceptable(p,refpaths,proposals):
            paths=refpaths
            detail["reason"]="VERIFIED_REFERENCE_CONTINUATION"
        return paths,detail

    def suffix_valid(self,snapshot,steps,weather,flag,proposals,manual):
        if self.paths is None or self.environment!=(weather,flag,frozenset(manual)):
            return False
        if self.index>=self.plan_length():
            return False
        current=observed(snapshot,steps,self.rem)
        return set(current)==set(self.paths) and all(
            current[i]==self.paths[i][self.index] for i in current) and all(
            proposals[i]==(self.paths[i][self.index+1][2],self.paths[i][self.index+1][3])
            for i in manual)

    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        reg.require(self.rem_tick==snapshot.tick and set(self.rem)==set(steps)
            and snapshot.tick==self.last_tick+1,"causal observation sequence")
        self.last_tick=snapshot.tick
        ordinary=self.ordinary(snapshot,steps,weather,flag,proposals,manual)
        self.records=self.ordinary.evidence()
        decision=dict(status="REFERENCE",reason="NO_TRIGGER",generated=0,prefilter=0,pair_checks=0)
        chosen=ordinary
        invalidated=self.paths is not None and not self.suffix_valid(
            snapshot,steps,weather,flag,proposals,manual)
        if invalidated:
            self.paths=None;self.index=0;self.next_retry=snapshot.tick
            decision["reason"]="SUFFIX_INVALIDATED"
        # Preserve reference for large grids and narrow geometry. B1 only
        # investigates green wide-strip maneuvers; no claim for other states.
        eligible=self.eligible(snapshot,flag)
        trigger=any((c.lateral_mm or steps[c.id] or ordinary[c.id][1])
                    for c in snapshot.cars if c.id not in manual)
        renewing=self.paths is not None and self.plan_length()-self.index<=RENEW_REMAINING
        # Renew while a certified nominal suffix is still available. An
        # unsuccessful renewal never discards that suffix. Expiry itself
        # is a trigger even when the cars are currently centred.
        if eligible and ((self.paths is None and (trigger or invalidated)) or renewing) and snapshot.tick>=self.next_retry:
            self.next_retry=snapshot.tick+RETRY_TICKS
            paths,detail=self.attempt_plan(snapshot,steps,weather,flag,proposals,
                                           manual,ordinary,renewing,invalidated)
            decision.update(detail)
            if paths is not None:
                self.paths=paths;self.index=0
                self.environment=(weather,flag,frozenset(manual))
                decision["status"]="NEW_PLAN"
                decision["plan_sha256"]=reg.digest(paths)
            elif renewing:
                decision["renewal_failed_retained"]=True
        if eligible and self.paths is not None:
            reg.require(self.suffix_valid(snapshot,steps,weather,flag,proposals,manual),
                        "suffix mismatch before action")
            chosen={i:(path[self.index+1][2],path[self.index+1][3])
                    for i,path in self.paths.items()}
            if decision["status"]!="NEW_PLAN":
                decision["status"]="SUFFIX"
                if not decision.get("renewal_failed_retained"):
                    decision["reason"]="OBSERVATION_MATCH"
            decision["suffix_index"]=self.index
            self.index+=1
        decision["invalidated"]=invalidated
        for n,record in enumerate(self.records):
            i=record["id"]
            if chosen[i]!=ordinary[i]:
                record.update(request=list(chosen[i]),phase="NOMINAL_JOINT",reserved=False,
                    age=0,predicted_hold=0,target_speed=chosen[i][0])
            record["nominal_joint"]=decision if n==0 else None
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
