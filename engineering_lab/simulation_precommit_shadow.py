"""Shadow-only precommit return witness; never changes a controller request.

At a requested onset, search a return-only joint trajectory from the current
observation. Screen the same automatic trajectory against a finite library of
immediate hypothetical environment/manual changes. Not robust MPC or a proof
of infeasibility; no episode endpoint, actual future calendar or future commands
enter the probe. Original solver and behavioral acceptance remain authoritative.
"""
import argparse
from itertools import combinations
from pathlib import Path
from . import registry as reg
from . import simulation_nominal_joint_planner as b
from . import simulation_nominal_joint_prefix as prefix
from . import simulation_nominal_joint_neutralization as old
from . import simulation_multiagent_episode as ep
from . import simulation_temporal_bottleneck as temporal
from . import simulation_rear_forecast_holdout as holdout
from . import planner_evidence_chunks as chunks

MODEL="offline-precommit-shadow-return-v1"
MAX_PROBES=16
DV=(-500,0,300)

def check_problem(p):
    reg.require(type(p["ticks"]) is int and prefix.MIN_HORIZON<=p["ticks"]<=prefix.MAX_HORIZON,"forecast horizon")
    reg.require(2<=len(p["ids"])<=4 and set(p["initial"])==set(p["ids"]) and set(p["manual"])<=set(p["ids"]),"roster")
    reg.require(len(p["calendar"])==p["ticks"] and len(set(p["calendar"]))==1,"constant observed environment")

def hypotheses(p,proposals):
    check_problem(p)
    weather,flag=p["calendar"][0]
    current={i:proposals[i][0]-p["initial"][i][2] for i in sorted(p["manual"])}
    yield ("nominal",weather,flag,current)
    yield ("weather", "wet" if weather=="dry" else "dry",flag,current)
    for other in sorted(b.pred.CAPS):
        if other!=flag:
            yield ("flag:"+other,weather,other,current)
    for i in sorted(current):
        for dv in DV:
            if dv!=current[i]:
                yield (f"manual:{i}:{dv}",weather,flag,dict(current)|{i:dv})

def fixed_manual(p,proposals,dv):
    out={}
    for i in sorted(p["manual"]):
        a=p["initial"][i];path=[a]
        for t in range(p["ticks"]):
            v=proposals[i][0] if t==0 else max(0,min(120000,a[2]+dv[i]))
            a=b.geometry.move(a,v,0,p["length"]);path.append(a)
        out[i]=tuple(path)
    return out

def screen(p,proposals,paths):
    check_problem(p)
    autos=tuple(i for i in p["ids"] if i not in p["manual"])
    if not b.verify(p,paths,proposals) or not all(b.terminal_settled(paths[i],prefix.TERMINAL_RESERVE) for i in autos):
        return dict(status="INVALID_NOMINAL",branches=[])
    # This is a return-only alternative, not permission for a fresh departure.
    if any(p["initial"][i][1]==p["initial"][i][3]==0 and any(a[1] or a[3] for a in paths[i]) for i in autos):
        return dict(status="NEW_DEPARTURE",branches=[])
    records=[]
    for name,weather,flag,dv in hypotheses(p,proposals):
        q=dict(p,calendar=(p["calendar"][0],)+((weather,flag),)*(p["ticks"]-1))
        branch={i:paths[i] for i in autos}|fixed_manual(q,proposals,dv)
        reg.require(all(branch[i][1][2:4]==proposals[i] for i in p["manual"]),"observed manual command binding")
        invalid=[i for i in autos if not b.geometry.validate_path(q,i,branch[i])]
        conflicts=[]
        if not invalid:
            for i,j in combinations(p["ids"],2):
                hit=b.geometry.pair_conflict(q,i,branch[i],j,branch[j],reference=True)
                if hit is not None:conflicts.append(hit)
        records.append(dict(name=name,weather=weather,flag=flag,manual_dv=dv,invalid_auto=invalid,conflicts=conflicts,
                            status="FAIL" if invalid or conflicts else "PASS"))
    reg.require(records[0]["name"]=="nominal" and records[0]["status"]=="PASS","nominal oracle parity")
    return dict(status="FINITE_LIBRARY_PASS" if all(x["status"]=="PASS" for x in records) else "FINITE_LIBRARY_FAIL",
                branches=records,plan_sha256=reg.digest(paths))

def return_only(p,proposals):
    check_problem(p)
    # Existing exact path/sweep primitives, unchanged 15-tick terminal reserve.
    # Deliberately narrow: no lateral departure schedule in this library.
    path,detail=b.build_plan(p,proposals,None,terminal_reserve=prefix.TERMINAL_RESERVE,
                             schedule_factory=lambda p,i:((0,0,0),),skip_clear=False)
    if path is None:
        return dict(status="NO_NOMINAL_WITNESS",search=detail,branches=[])
    result=screen(p,proposals,path)
    result["search"]=detail
    result["first_requests"]={i:list(path[i][1][2:4]) for i in p["ids"]}
    result["settled_ticks"]={i:max((t+1 for t,a in enumerate(path[i]) if a[1] or a[3]),default=0)
                             for i in p["ids"] if i not in p["manual"]}
    return result

class Observer(old.Controller):
    def __init__(self):
        super().__init__();self.probes=[];self.omitted=0;self.initial_displaced=[]
    def __call__(self,snapshot,steps,weather,flag,proposals,manual):
        if snapshot.tick==0:
            self.initial_displaced=[c.id for c in snapshot.cars if c.id not in manual and (c.lateral_mm or steps[c.id])]
        # The baseline consumes the observation exactly once. Do not change
        # requests, evidence, state, retry, or suffix; no observer data is fed back.
        chosen=super().__call__(snapshot,steps,weather,flag,proposals,manual)
        starts=[c.id for c in snapshot.cars if c.id not in manual and
                c.lateral_mm==steps[c.id]==0 and chosen[c.id][1]!=0]
        if starts:
            if len(self.probes)>=MAX_PROBES:
                self.omitted+=1
                return chosen
            p,detail=self.forecast_problem(snapshot,steps,self.rem,weather,flag,manual,proposals)
            result=dict(status="NO_FORECAST",branches=[]) if p is None else return_only(p,proposals)
            self.probes.append(dict(tick=snapshot.tick,starts=starts,observed_weather=weather,observed_flag=flag,
                                    chosen={i:list(v) for i,v in chosen.items()},forecast=detail,result=result))
        return chosen

def inspect(fixture):
    name,row,width,offsets,mode=fixture
    digest=reg.digest(row)
    plain=list(old.stream(row,width,offsets,mode))
    observer=Observer()
    frames=list(ep.stream(row,width,initial_offsets=offsets,solver="sparse",audit="integer",kernel="original",
                          diagnostics=True,fleet_policy_factory=lambda:observer,manual_contact_mode=mode))
    reg.require(frames==plain and reg.digest(row)==digest,"shadow changed baseline or input")
    reg.require(len(frames)==row["scenario"]["ticks"] and all(f["status"]=="FEASIBLE" and not any(f["metrics"].values()) for f in frames),"baseline incomplete or unsafe")
    reg.require(observer.omitted==0,"probe budget exhausted")
    for item in observer.probes:
        f=frames[item["tick"]]
        item["executed_starts"]=[i for i in item["starts"] if f["steps"][i]!=0]
    out=dict(name=name,input_sha256=digest,baseline_trace_sha256=reg.digest([reg.digest(f) for f in frames]),
             ticks=len(frames),observer_equal=True,initial_displaced=observer.initial_displaced,probes=observer.probes)
    print("PRECOMMIT_CASE "+name+" "+str([(x["tick"],x["result"]["status"]) for x in observer.probes]),flush=True)
    return out

def collect(research):
    fixtures=[(name,row,width,offsets,mode) for name,row,width,offsets,mode in temporal.critical_cases(research) if name=="dry-2"]
    fixtures.extend((c["name"],c["row"],c["width"],c["offsets"],"strict") for c in holdout.holdout_cases()
                    if "-wet-" in c["name"] and ("rear-surge" in c["name"] or "two-auto-transition" in c["name"]))
    reg.require(len(fixtures)==5 and len({x[0] for x in fixtures})==5,"frozen fixture coverage")
    cases=[inspect(f) for f in fixtures]
    probes=[p for c in cases for p in c["probes"]]
    reg.require(bool(probes),"no onset observed")
    counts={}
    for p in probes:
        s=p["result"]["status"];counts[s]=counts.get(s,0)+1
    return dict(schema=1,model=MODEL,scope="SHADOW_ONLY",cases=cases,probe_counts=counts,
                release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    report=collect(a.research)
    manifest=chunks.write(a.output,report)
    reg.require(chunks.restore(a.output)==reg.canonical(report)+b"\n","report parity")
    print("PRECOMMIT_SUMMARY "+str(report["probe_counts"])+" "+manifest["sha256"],flush=True)
    return 0

if __name__=="__main__":raise SystemExit(main())
