"""Offline diagnosis of the rejected early-return experiment.

The original early-return safety assertions remain strict. This module
never selects a driving action or promotes a controller. An exhaustive
single-pair search checks a bounded integer action space at the failed
state; it is not proof of whole-fleet or multi-tick infeasibility.
"""
import argparse
import json
from itertools import product
from pathlib import Path
from . import simulation_early_return as early
from . import simulation_cooperative_gap as old
from . import simulation_temporal_bottleneck as temporal
from . import simulation_multiagent as multi, simulation_coupled as coupled
from . import simulation_lateral as lat, simulation_predictive as pred
from . import simulation_agents as agents, racecraft_collision as col
from . import racecraft_core as core, registry as reg
from . import simulation_foundation as base, simulation_competition as comp
from . import simulation_events as events, simulation_runner as runner

PAIR_BUDGET=20000

def comparative_gate(report):
    """Never compare terminal displacement as improvement after early stop."""
    invalid=[a["name"] for a in report if a["old_ticks"]!=a["new_ticks"]
        or a["old_status"]!=a["new_status"] or a["old_metrics"]!=a["new_metrics"]
        or not a["unchanged"] or not a["replay_equal"]]
    comparable=[a for a in report if a["name"] not in invalid]
    worse=[a["name"] for a in comparable if a["new_mm"]>a["old_mm"]
           or len(a["new_held"])>len(a["old_held"])]
    old_total=sum(a["old_mm"] for a in comparable)
    new_total=sum(a["new_mm"] for a in comparable)
    return dict(old_mm=old_total,new_mm=new_total,
        compared=len(comparable),required=len(report),noncomparable=invalid,
        regressed=sorted(set(invalid+worse)),
        old_held=sum(len(a["old_held"]) for a in comparable),
        new_held=sum(len(a["new_held"]) for a in comparable),
        improvement="PASS" if not invalid and not worse and new_total<old_total else "FAIL",
        full_return="PASS" if not invalid and not any(a["new_held"] for a in report) else "FAIL",
        promotion="NOT_AUTHORIZED")

def physical_actions(s,steps,desired,manual,weather,flag,i):
    if i in manual:
        yield desired[i]
        return
    c=s.car(i);old_step=steps[i];width=s.half_width_mm-1200
    for dy in range(max(-lat.STEP,old_step-lat.ACCEL),min(lat.STEP,old_step+lat.ACCEL)+1):
        y=c.lateral_mm+dy
        stop=y+(1 if dy>=0 else -1)*multi.stopping_distance(dy)
        if abs(y)>width or abs(stop)>width:
            continue
        lo,hi=coupled.envelope(c.speed_mm_s,old_step,dy,weather)
        for v in range(lo,min(hi,pred.CAPS[flag])+1):
            yield (v,dy)

def pair_probe(s,steps,rem,desired,manual,weather,flag,pair,budget=PAIR_BUDGET):
    i,j=pair
    a=tuple(physical_actions(s,steps,desired,manual,weather,flag,i))
    b=tuple(physical_actions(s,steps,desired,manual,weather,flag,j))
    total=len(a)*len(b);examined=0
    for u,v in product(a,b):
        if examined>=budget:
            break
        examined+=1
        dx=(u[0]*50+rem[i])//1000;dz=(v[0]*50+rem[j])//1000
        ci,cj=s.car(i),s.car(j)
        ei=col.endpoint(ci.progress_mm+dx,ci.lateral_mm+u[1])
        ej=col.endpoint(cj.progress_mm+dz,cj.lateral_mm+v[1])
        if col.oracle(s,i,j,ei,ej)["contact"]:
            continue
        if flag!="green":
            crossing=False
            for k,l,d,e in ((i,j,dx,dz),(j,i,dz,dx)):
                dist=(s.car(l).progress_mm-s.car(k).progress_mm)%s.length_mm
                if k not in manual and 0<dist<=agents.RADIUS and d>=dist+e:
                    crossing=True
            if crossing:
                continue
        return dict(pair=list(pair),status="PAIR_WITNESS",examined=examined,total=total,
                    actions=[list(u),list(v)])
    return dict(pair=list(pair),status="PAIR_DOMAIN_EXHAUSTED" if examined==total
                else "PAIR_BUDGET_EXHAUSTED",examined=examined,total=total)

def requests_at(row,frame,weather):
    s=core.Snapshot.from_rows(frame["snapshot"]["tick"],frame["snapshot"]["length_mm"],
        frame["snapshot"]["half_width_mm"],frame["snapshot"]["cars"])
    manual=frozenset(c["car_id"] for c in row["scenario"]["cars"] if c["control"]=="manual")
    requests={a["id"]:tuple(a["request"]) for a in frame["maneuver_requests"]}
    commands={(c["tick"],c["car_id"]):c for c in row["scenario"]["commands"]}
    for c in row["scenario"]["cars"]:
        i=c["car_id"]
        if i not in manual:
            continue
        a,b=runner.pedals(c,commands.get((frame["tick"],i)),weather)
        n=(6000*a-10000*b)*50
        dv=(abs(n)//1000000)*(1 if n>=0 else -1)
        requests[i]=(max(0,min(120000,s.car(i).speed_mm_s+dv)),0)
    return s,manual,requests

def diagnose(row,width,offsets,ids,mode):
    digest=reg.digest(row)
    baseline=list(old.stream(row,width,offsets,manual_contact_mode=mode))
    candidate=list(early.rejected_stream(row,width,offsets,manual_contact_mode=mode))
    reference=list(early.rejected_stream(row,width,offsets,reference=True,manual_contact_mode=mode))
    reg.require(candidate==reference and reg.digest(row)==digest,"replay or scenario mismatch")
    s=base.normalize(row["scenario"]);cfg=comp.normalize(row["config"],s)
    calendar=list(events.reference_timeline(s,cfg["calendar"]))
    last=candidate[-1];tick=last["tick"];failure=last.get("failure")
    # Compare only physical states, not controller-specific evidence.
    first_difference=next((a["tick"] for a,b in zip(candidate,baseline)
        if any(a[k]!=b[k] for k in ("snapshot","steps","remainders","status"))),None)
    probes=[]
    if failure:
        snap,manual,desired=requests_at(row,last,failure["weather"])
        for p in failure["blocked_pairs"]:
            pair=tuple(p["pair"])
            if mode=="record" and set(pair)<=manual:
                continue
            probes.append(pair_probe(snap,last["steps"],last["remainders"],desired,
                       manual,failure["weather"],failure["flag"],pair))
    relevant=set(ids)
    if failure:
        relevant.update(i for p in failure["blocked_pairs"] for i in p["pair"])
        relevant.update(x["id"] for x in failure["empty"])
    def compact(frame):
        return dict(tick=frame["tick"],status=frame["status"],
            weather=calendar[frame["tick"]][0],flag=calendar[frame["tick"]][1],
            cars=[dict(c,step=frame["steps"][c["id"]],remainder=frame["remainders"][c["id"]])
                  for c in frame["snapshot"]["cars"] if c["id"] in relevant],
            requests=[a for a in frame["maneuver_requests"] if a["id"] in relevant])
    # Full histories are retained, with a concise last-12 summary.
    history=[compact(f) for f in candidate]
    original_history=[compact(f) for f in baseline]
    return dict(input_sha256=digest,first_physical_divergence=first_difference,
        failure_tick=tick if failure else None,failure=failure,pair_probes=probes,
        baseline_committed=sum(f["status"]=="FEASIBLE" for f in baseline),
        candidate_committed=sum(f["status"]=="FEASIBLE" for f in candidate),
        candidate_status=last["status"],reference_equal=True,
        candidate_history=history,baseline_history=original_history,
        failure_state=history[-1],baseline_same_tick=original_history[min(tick,len(original_history)-1)],
        promotion="NOT_AUTHORIZED")

def collect(research):
    cases={}
    for name,row,width,offsets,mode in temporal.critical_cases(research):
        cases[name]=diagnose(row,width,offsets,temporal.CRITICAL[name],mode)
    reg.require(set(cases)==set(temporal.CRITICAL),"critical coverage")
    return dict(schema=1,scope="OFFLINE_FAILED_STATE_PAIR_PROBE",
                cases=cases,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def summary(report):
    return {name:{k:v for k,v in c.items() if k not in
            ("candidate_history","baseline_history")} for name,c in report["cases"].items()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    report=collect(args.research)
    reg.publish_once(args.output,report)
    print("EARLY_FAILURE_DIAGNOSIS "+json.dumps(summary(report),sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
