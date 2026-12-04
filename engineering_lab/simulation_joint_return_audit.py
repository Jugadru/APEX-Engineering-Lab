"""Original and prior adversarial comparisons for joint rollout challenger."""
import argparse
import json
from pathlib import Path
from . import simulation_joint_return as joint
from . import simulation_cooperative_gap as baseline
from . import simulation_rear_forecast_sensitivity as sweep
from . import simulation_rear_forecast_holdout as holdout
from . import registry as reg

def compare(name,row,width,offsets,mode):
    digest=reg.digest(row)
    a=baseline.evaluate(row,width,offsets,manual_contact_mode=mode)
    b=joint.evaluate(row,width,offsets,mode)
    r=sweep.comparison(name,row,digest,a,b)
    r["baseline_replay_equal"]=a["trace_sha256"]==a["reference_sha256"]
    r["candidate_strict_complete"]=b["status"]=="COMPLETE" and b["ticks"]==row["scenario"]["ticks"] and not any(b["metrics"].values())
    frames=list(joint.stream(row,width,offsets,mode))
    reg.require(reg.digest([reg.digest(f) for f in frames])==b["trace_sha256"],"evidence binding")
    decisions=[m["joint_decision"] for f in frames for m in f["maneuver_requests"]
               if m.get("joint_decision") is not None]
    r["accepted"]=sum(d["status"]=="ACCEPTED" for d in decisions)
    r["rejected"]=sum(d["status"]=="REJECTED" for d in decisions)
    r["forecast_steps"]=sum(x[branch]["ticks"] for d in decisions for x in d["forecasts"]
                            for branch in ("ordinary","novel"))
    return r

def collect(research):
    original=[];adverse=[]
    for case in sweep.cases(research):
        r=compare(*case);original.append(r)
        print("JOINT_RETURN_CASE "+json.dumps(r,sort_keys=True),flush=True)
    for c in holdout.holdout_cases():
        r=compare(c["name"],c["row"],c["width"],c["offsets"],"strict")
        adverse.append(r)
        print("JOINT_RETURN_CASE "+json.dumps(r,sort_keys=True),flush=True)
    reg.require(len(original)==20 and len(adverse)==12,"coverage")
    a=holdout.individual_gate(original);b=holdout.individual_gate(adverse)
    b["strict_safety"]="PASS" if all(r["candidate_strict_complete"] and r["baseline_replay_equal"] and r["replay_equal"] and r["unchanged"] for r in adverse) else "FAIL"
    report=dict(schema=1,original=original,prior_adverse=adverse,original_gate=a,adverse_gate=b,
                release_status="BLOCKED",promotion="NOT_AUTHORIZED")
    print("JOINT_RETURN_GATE "+json.dumps(dict(original=a,prior_adverse=b,
        accepted=sum(r["accepted"] for r in original+adverse),
        rejected=sum(r["rejected"] for r in original+adverse),
        forecast_steps=sum(r["forecast_steps"] for r in original+adverse)),sort_keys=True),flush=True)
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    reg.publish_once(a.output,collect(a.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
