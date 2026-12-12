"""Conditional feedback shadow, not an active controller or robust MPC proof.

Compare two first actions from identical observations, then original B1.4
feedback with only current observations. Candidate may try a return-only
tail once after observing the changed environment. Strict solver never
waived; fixed manual contacts attributed separately, never called a pass.
"""
import argparse
import json
from itertools import combinations
from pathlib import Path
from . import registry as reg
from . import simulation_precommit_shadow as shadow
from . import simulation_nominal_joint_delayed as delayed
from . import simulation_nominal_joint_planner as b
from . import simulation_nominal_joint_prefix as prefix
from . import simulation_nominal_joint_neutralization as old
from . import simulation_multiagent_episode as ep
from . import simulation_temporal_bottleneck as temporal
from . import simulation_rear_forecast_holdout as holdout
from . import simulation_contingency_branch_audit as costs
from . import planner_evidence_chunks as chunks
from . import simulation_runner as runner

MODEL="conditional-feedback-shadow-v1"
EXPECTED={
    "dry-2":("ee0255bd9c99fa10772a0585b8beaa37ddb57f68b6df2faf055cc009dfeb792d","ad01631dffc83d04f570a0e893be5347bf3c7b5e6d563aa69eeddf5cb0ec43ca"),
    "holdout-rear-surge-wet-left":("a7fd80aba80e546b99f5e25d374914306174801069c770b43a1a8292a8cda6b0","59ab9635020e9f8b5e7531ba33f642507bb809439c7720ecd2010aad3864b601"),
    "holdout-two-auto-transition-wet-left":("465edcfea576c211f8eba079f9a92310d20f8596c68a841615bec449ff1bc6d9","49fb38b53f267e4f199657d302a73388ebed6740f4f9467bb0d05e17d367c9a1"),
    "holdout-rear-surge-wet-right":("d56f9958f25aed40704a60a9530a71190bdf9562582cf636070a342197325db4","36869aec4b6483787b595758883b1afbb848baae003de04e173a62a55746cc6d"),
    "holdout-two-auto-transition-wet-right":("9f0842561450b2f3c67005bd7c6c61841794dcd9c692dbd9b1cda692f2f4aa06","dafe99bdfe1839a9d176d903cdaf7174b4530482b0eb5bc9f0f8ca3d972ababe"),
}

def fixed_contacts(p,fixed):
    hits=[h for i,j in combinations(sorted(fixed),2)
          if (h:=b.geometry.pair_conflict(p,i,fixed[i],j,fixed[j],reference=True)) is not None]
    return sorted(hits,key=lambda h:(h["tick"],h["pair"]))

def classify_failure(status,tick,pairs,hits):
    expected={tuple(h["pair"]) for h in hits if h["tick"]==tick}
    actual={tuple(sorted(x)) for x in pairs}
    return ("EXOGENOUS_MANUAL_CONTACT" if status=="FIXED_MANUAL_CONTACT" and actual and actual<=expected
            else "UNRESOLVED_FAILURE")

def return_path(p,q):
    path,detail=b.build_plan(p,q,None,terminal_reserve=prefix.TERMINAL_RESERVE,
                             schedule_factory=lambda p,i:((0,0,0),),skip_clear=False)
    if path is not None:
        reg.require(b.verify(p,path,q) and all(b.terminal_settled(path[i],prefix.TERMINAL_RESERVE)
                    for i in p["ids"] if i not in p["manual"]),"return witness")
    return path,detail

def verify_edge(p,before,after,manual_requests,weather,flag):
    q=dict(p,ticks=1,calendar=((weather,flag),),initial=before)
    paths={i:(before[i],after[i]) for i in p["ids"]}
    for i in p["ids"]:
        if i in p["manual"]:
            reg.require(after[i][2:4]==manual_requests[i] and after[i]==b.geometry.move(before[i],*manual_requests[i],p["length"]),"manual edge")
        else:
            reg.require(b.geometry.validate_path(q,i,paths[i]),"automatic edge")
    reg.require(all(b.geometry.pair_conflict(q,i,paths[i],j,paths[j],reference=True) is None
                    for i,j in combinations(p["ids"],2)),"independent strict pair edge")

def rollout(controller,snapshot,steps,rem,p,proposals,first,hypothesis,alternative):
    name,weather,flag,dv=hypothesis
    original=p["calendar"][0]
    qbranch=dict(p,calendar=(original,)+((weather,flag),)*(p["ticks"]-1))
    fixed=shadow.fixed_manual(qbranch,proposals,dv)
    hits=fixed_contacts(qbranch,fixed)
    c=delayed.seed(controller,None,snapshot,*original,p["manual"])
    if alternative:
        c.paths=None;c.index=0;c.environment=None;c.next_retry=snapshot.tick+1
    s=snapshot;dy=dict(steps);carry=dict(rem);manual=p["manual"]
    exposure={i:0 for i in p["ids"] if i not in manual}
    paths={i:[p["initial"][i]] for i in p["ids"]}
    trace=[];status="COMPLETE";classification="COMPLETE";repair=None;first_selected=None
    for t,(w,f) in enumerate(qbranch["calendar"]):
        before=b.observed(s,dy,carry)
        a,z=runner.pedals({"control":"automatic"},None,w)
        num=(6000*a-10000*z)*50
        auto_dv=(abs(num)//1000000)*(1 if num>=0 else -1)
        q=dict(proposals) if t==0 else {i:(fixed[i][t+1][2:4] if i in manual else
                                          (max(0,min(120000,before[i][2]+auto_dv)),0)) for i in p["ids"]}
        if t==0:
            request=dict(first)
        else:
            c.observe_remainders(s.tick,carry)
            request=c(s,dy,w,f,q,manual)
            if alternative and t==1:
                # Search only using the observation at this tick. No branch
                # name, future calendar, fixed paths or remaining time supplied.
                rp,limit=c.forecast_problem(s,dy,carry,w,f,manual,q)
                if rp is None:
                    repair=dict(reason="NO_FORECAST",limit=limit)
                else:
                    tail,repair=return_path(rp,q)
                    if tail is not None:
                        c.paths=tail;c.index=1;c.environment=(w,f,frozenset(manual))
                        request={i:tail[i][1][2:4] for i in p["ids"]}
                        repair=dict(repair,tail_sha256=reg.digest(tail))
        reg.require(all(request[i]==q[i] for i in manual),"manual authority")
        out=ep.advance(s,dy,carry,request,manual,w,f,solver="sparse",kernel="original",manual_contact_mode="strict")
        if out["status"]!="FEASIBLE":
            status=out["status"];classification=classify_failure(status,t,out["fixed_pairs"],hits)
            trace.append(dict(tick=t,status=status,fixed_pairs=out["fixed_pairs"]))
            break
        s=out["snapshot"];dy=out["steps"];carry=out["remainders"]
        after=b.observed(s,dy,carry)
        verify_edge(p,before,after,q,w,f)
        for i in manual:reg.require(after[i]==fixed[i][t+1],"fixed history identity")
        if t==0:first_selected=out["selected"]
        for i in paths:paths[i].append(after[i])
        for i in exposure:exposure[i]+=abs(after[i][1])
        trace.append(dict(tick=t,request=request,selected=out["selected"],state=after))
    completed=len(next(iter(paths.values())))-1
    if status=="COMPLETE":reg.require(completed==p["ticks"] and not hits,"full strict branch")
    settled=status=="COMPLETE" and all(b.terminal_settled(paths[i],prefix.TERMINAL_RESERVE) for i in exposure)
    return dict(status=status,classification=classification,ticks=completed,first_selected=first_selected,
                first_reproduced=first_selected==first,terminal_reserve=settled,repair=repair,
                fixed_contacts=hits,costs=costs.costs(s,dy,exposure,manual),trace=trace)

def verdict(a,d):
    if not d["first_reproduced"]:return "FIRST_EDGE_NOT_REPRODUCED"
    if a["classification"]==d["classification"]=="EXOGENOUS_MANUAL_CONTACT" and a["ticks"]==d["ticks"]:
        return "EXOGENOUS_NOT_CERTIFIED"
    if d["status"]!="COMPLETE":return "UNRESOLVED_CANDIDATE"
    if not d["terminal_reserve"]:return "RETURN_NOT_CERTIFIED"
    if a["status"]!="COMPLETE":return "CANDIDATE_COMPLETE_REFERENCE_INCOMPLETE"
    if any(x>y for i in a["costs"] for x,y in zip(d["costs"][i],a["costs"][i])):
        return "COST_REGRESSION"
    return "COMPLETE_NONREGRESSING"

class Observer(old.Controller):
    def __init__(self):
        super().__init__();self.probes=[]
    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        chosen=super().__call__(snapshot,steps,weather,flag,proposals,manual)
        starts=[c.id for c in snapshot.cars if c.id not in manual and c.lateral_mm==steps[c.id]==0 and chosen[c.id][1]!=0]
        if not starts:return chosen
        reg.require(len(self.probes)<shadow.MAX_PROBES,"probe budget")
        p,limit=self.forecast_problem(snapshot,steps,self.rem,weather,flag,manual,proposals)
        row=dict(tick=snapshot.tick,starts=starts,forecast=limit,branches=[])
        if p is None:
            row["status"]="NO_FORECAST";self.probes.append(row);return chosen
        tail,detail=return_path(p,proposals)
        # No nominal witness is not global infeasibility. Try a single
        # return-directed request at unchanged reference longitudinal speed.
        first=({i:tail[i][1][2:4] for i in p["ids"]} if tail is not None else
               {i:(chosen[i] if i in manual else (chosen[i][0],ep.target_step(snapshot.car(i).lateral_mm,steps[i],0))) for i in p["ids"]})
        row.update(first=first,reference_first=chosen,source="NOMINAL_RETURN" if tail is not None else "UNCERTIFIED_CENTER_REQUEST",search=detail)
        hs=list(shadow.hypotheses(p,proposals))
        reg.require(len(hs)<=16,"branch budget")
        for h in hs:
            a=rollout(self,snapshot,steps,self.rem,p,proposals,chosen,h,False)
            d=rollout(self,snapshot,steps,self.rem,p,proposals,first,h,True)
            row["branches"].append(dict(name=h[0],hypothesis=h,reference=a,candidate=d,verdict=verdict(a,d)))
        for arm in ("reference","candidate"):
            reg.require(all(x[arm]["first_selected"]==row["branches"][0][arm]["first_selected"] for x in row["branches"]),"shared first edge across branches")
        row["status"]="FINITE_NONREGRESSION" if all(x["verdict"]=="COMPLETE_NONREGRESSING" for x in row["branches"]) else "NOT_CERTIFIED"
        self.probes.append(row)
        return chosen

def inspect(f):
    name,row,width,offsets,mode=f
    digest=reg.digest(row);plain=list(old.stream(row,width,offsets,mode));o=Observer()
    frames=list(ep.stream(row,width,initial_offsets=offsets,solver="sparse",audit="integer",kernel="original",
                         diagnostics=True,fleet_policy_factory=lambda:o,manual_contact_mode=mode))
    reg.require(plain==frames and reg.digest(row)==digest,"baseline mutation")
    trace=reg.digest([reg.digest(x) for x in frames])
    reg.require((digest,trace)==EXPECTED[name],"historical trace binding")
    reg.require(len(frames)==row["scenario"]["ticks"] and all(x["status"]=="FEASIBLE" and not any(x["metrics"].values()) for x in frames),"strict baseline")
    print("FEEDBACK_CASE "+json.dumps(dict(name=name,probes=[dict(tick=x["tick"],status=x["status"],branches=[(z["name"],z["verdict"]) for z in x["branches"]]) for x in o.probes]),sort_keys=True),flush=True)
    return dict(name=name,input_sha256=digest,trace_sha256=trace,probes=o.probes)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True);parser.add_argument("--research",type=Path,default=Path("research"))
    a=parser.parse_args()
    fixtures=[(n,r,w,o,m) for n,r,w,o,m in temporal.critical_cases(a.research) if n=="dry-2"]
    fixtures.extend((c["name"],c["row"],c["width"],c["offsets"],"strict") for c in holdout.holdout_cases()
                    if "-wet-" in c["name"] and ("rear-surge" in c["name"] or "two-auto-transition" in c["name"]))
    reg.require(len(fixtures)==5 and {x[0] for x in fixtures}==set(EXPECTED),"frozen coverage")
    cases=[inspect(f) for f in fixtures]
    reg.require(sum(len(x["probes"]) for x in cases)==3,"historical onset coverage")
    report=dict(schema=1,model=MODEL,cases=cases,scope="SHADOW_ONLY",release_status="BLOCKED",promotion="NOT_AUTHORIZED")
    m=chunks.write(a.output,report)
    reg.require(chunks.restore(a.output)==reg.canonical(report)+b"\n","evidence identity")
    print("FEEDBACK_SUMMARY "+json.dumps(m,sort_keys=True),flush=True)
    return 0

if __name__=="__main__":raise SystemExit(main())
