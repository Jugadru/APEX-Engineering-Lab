"""Native causal B1 comparison on unchanged original and known adverse cases."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from . import registry as reg
from . import simulation_nominal_joint_planner as joint
from . import simulation_cooperative_gap as baseline
from . import simulation_rear_forecast_sensitivity as sweep
from . import simulation_rear_forecast_holdout as holdout

def compare(name,row,width,offsets,mode,planner=joint):
    digest=reg.digest(row)
    start=perf_counter()
    a=baseline.evaluate(row,width,offsets,manual_contact_mode=mode)
    baseline_seconds=perf_counter()-start
    start=perf_counter()
    b=planner.evaluate(row,width,offsets,mode)
    candidate_seconds=perf_counter()-start
    result=sweep.comparison(name,row,digest,a,b)
    frames=list(planner.stream(row,width,offsets,mode))
    reg.require(reg.digest([reg.digest(f) for f in frames])==b["trace_sha256"],"trace binding")
    decisions=[m["nominal_joint"] for f in frames for m in f["maneuver_requests"]
               if m.get("nominal_joint") is not None]
    result.update(baseline_replay_equal=a["trace_sha256"]==a["reference_sha256"],
        candidate_strict_complete=b["status"]=="COMPLETE" and
            b["ticks"]==row["scenario"]["ticks"] and not any(b["metrics"].values()),
        new_plans=sum(d["status"]=="NEW_PLAN" for d in decisions),
        suffix_ticks=sum(d["status"]=="SUFFIX" for d in decisions),
        invalidations=sum(d["invalidated"] for d in decisions),
        renewals=sum(d.get("renewal",False) for d in decisions),
        renewed_plans=sum(d.get("renewal",False) and d["status"]=="NEW_PLAN" for d in decisions),
        retained_suffix=sum(d.get("renewal_failed_retained",False) for d in decisions),
        forecast_limited=sum(d.get("forecast_limit") is not None for d in decisions),
        forecast_too_near=sum(d["reason"]=="NOMINAL_MANUAL_CONFLICT_TOO_NEAR" for d in decisions),
        early_settle_attempts=sum(d.get("early_settle_attempt",False) for d in decisions),
        early_settle_accepted=sum(d.get("early_settle_accepted",False) for d in decisions),
        contingency_attempts=sum("contingency" in d for d in decisions),
        contingency_accepted=sum(d.get("contingency_accepted",False) for d in decisions),
        contingency_branches=sum(d.get("contingency",{}).get("branches",0) for d in decisions),
        contingency_repairs=sum(d.get("contingency",{}).get("repairs",0) for d in decisions),
        contingency_repaired=sum(d.get("contingency",{}).get("repair_accepted",0) for d in decisions),
        recourse_adopted=sum(d.get("recourse_adopted",False) for d in decisions),
        delayed_attempts=sum("delayed_screen" in d for d in decisions),
        delayed_accepted=sum(d.get("delayed_accepted",False) for d in decisions),
        delayed_branches=sum(len(d.get("delayed_screen",{}).get("records",())) for d in decisions),
        generated=sum(d["generated"] for d in decisions),
        prefilter=sum(d["prefilter"] for d in decisions),
        pair_checks=sum(d["pair_checks"] for d in decisions),
        baseline_seconds=round(baseline_seconds,6),candidate_seconds=round(candidate_seconds,6))
    return result

def collect(research,planner=joint):
    original=[];adverse=[]
    for case in sweep.cases(research):
        result=compare(*case,planner=planner);original.append(result)
        print("STAGE_B1_CASE "+json.dumps(result,sort_keys=True),flush=True)
    for c in holdout.holdout_cases():
        result=compare(c["name"],c["row"],c["width"],c["offsets"],"strict",planner=planner)
        adverse.append(result)
        print("STAGE_B1_CASE "+json.dumps(result,sort_keys=True),flush=True)
    reg.require(len(original)==20 and len(adverse)==12,"coverage")
    a=holdout.individual_gate(original);b=holdout.individual_gate(adverse)
    b["strict_safety"]="PASS" if all(r["candidate_strict_complete"] and r["baseline_replay_equal"]
        and r["replay_equal"] and r["unchanged"] for r in adverse) else "FAIL"
    summary=dict(original=a,prior_adverse=b,
        **{key:sum(r[key] for r in original+adverse) for key in
           ("new_plans","suffix_ticks","invalidations","renewals","renewed_plans","retained_suffix","forecast_limited","forecast_too_near","early_settle_attempts","early_settle_accepted","contingency_attempts","contingency_accepted","contingency_branches","contingency_repairs","contingency_repaired","recourse_adopted","delayed_attempts","delayed_accepted","delayed_branches","generated","prefilter","pair_checks")},
        promotion="NOT_AUTHORIZED")
    print("STAGE_B1_GATE "+json.dumps(summary,sort_keys=True),flush=True)
    return dict(schema=1,model=planner.MODEL,original=original,prior_adverse=adverse,
        summary=summary,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--variant",choices=("reference-b11","prefix","neutralization","early-settle","recourse","delayed"),default="reference-b11")
    a=p.parse_args()
    planner=joint
    if a.variant=="prefix":
        from . import simulation_nominal_joint_prefix as planner
    elif a.variant=="neutralization":
        from . import simulation_nominal_joint_neutralization as planner
    elif a.variant=="early-settle":
        from . import simulation_nominal_joint_early_settle as planner
    elif a.variant=="recourse":
        from . import simulation_nominal_joint_recourse as planner
    elif a.variant=="delayed":
        from . import simulation_nominal_joint_delayed as planner
    reg.publish_once(a.output,collect(a.research,planner))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
