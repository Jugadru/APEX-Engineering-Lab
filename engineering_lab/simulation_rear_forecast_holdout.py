"""Fixed-candidate rear forecast validation, REV9.2.9.5.3 research.

No controller changes. The candidate (150 mm/s per tick, nominal ego
progress) was chosen on the original tuning set and may underestimate
manual acceleration. Additional predeclared adversarial scenarios are
not used to choose a new parameter. Preserve all old gate requirements;
supplement scenario aggregates with per-vehicle terminal comparisons.
No release authorization, even if every exploratory comparison passes.
"""
import argparse
import json
from pathlib import Path
from . import simulation_rear_forecast_sensitivity as sweep
from . import simulation_early_return_failure as gates
from . import simulation_cooperative_gap as baseline
from . import simulation_adverse_suite as suite
from . import registry as reg

DV=150
CAP=None

def individual_gate(rows):
    """Compare identities, not just total offsets and held counts."""
    aggregate=gates.comparative_gate(rows)
    invalid=set(aggregate["noncomparable"])
    worse=[];recovered=[];newly_held=[]
    for row in rows:
        if row["name"] in invalid:
            continue
        old={x[0]:(x[1],x[2]) for x in row["old_held"]}
        new={x[0]:(x[1],x[2]) for x in row["new_held"]}
        for i in sorted(set(old)|set(new)):
            a=old.get(i,(0,0));b=new.get(i,(0,0))
            change=dict(case=row["name"],id=i,old_offset=a[0],new_offset=b[0],
                        old_step=a[1],new_step=b[1])
            if i in old and i not in new:
                recovered.append(change)
            if i in new and i not in old:
                newly_held.append(change)
            if abs(b[0])>abs(a[0]) or (i in new and i not in old):
                worse.append(change)
    return dict(aggregate=aggregate,vehicle_regressions=worse,
                recovered_vehicles=recovered,newly_held=newly_held,
                individual_nonregression="PASS" if not invalid and not worse else "FAIL",
                individual_improvement="PASS" if aggregate["improvement"]=="PASS" and not worse else "FAIL",
                promotion="NOT_AUTHORIZED")

def holdout_cases():
    """12 fixed additional workloads: weather, lateral sign and threat type.

    Full-throttle manual increments are 300 mm/s per tick, twice the
    candidate forecast. Commands remain immutable. Calendar transitions
    and alternate strip widths exercise causal adaptation, not future
    information. All episodes retain the original 120 tick duration.
    """
    for weather in ("dry","wet"):
        for sign in (-1,1):
            side="left" if sign<0 else "right"
            other="wet" if weather=="dry" else "dry"
            for kind in ("rear-surge","rear-brake","two-auto-transition"):
                name=f"holdout-{kind}-{weather}-{side}"
                if kind=="rear-surge":
                    states={1:(1500,23000),2:(suite.LENGTH-43500,20000),
                            3:(660000,22000),4:(1200000,22000)}
                    manual=(2,)
                    offsets={1:sign*3000}
                    commands=[dict(tick=t,car_id=2,throttle_permille=1000,brake_permille=0)
                              for t in range(15,55)]
                    events=[]
                    width=5000
                elif kind=="rear-brake":
                    states={1:(100000,23000),2:(65000,29000),
                            3:(155000,21000),4:(900000,22000)}
                    manual=(2,3)
                    offsets={1:sign*3000}
                    commands=[dict(tick=t,car_id=2,throttle_permille=0,brake_permille=700)
                              for t in range(25,48)]
                    events=[]
                    width=4500
                else:
                    states={1:(2500,21000),2:(suite.LENGTH-47500,23500),
                            3:(61000,22000),4:(17500,22500)}
                    manual=(2,3)
                    offsets={4:sign*3000}
                    commands=[dict(tick=t,car_id=2,throttle_permille=1000,brake_permille=0)
                              for t in range(12,26)]
                    events=[dict(tick=20,kind="weather",value=other),
                            dict(tick=45,kind="flag",value="yellow"),
                            dict(tick=95,kind="flag",value="green")]
                    width=5500
                c=suite.case(name,weather,4,width,states,manual=manual,
                    offsets=offsets,commands=commands,events=events,
                    expectation="INVESTIGATE")
                yield c

def compare_case(name,row,width,offsets,mode):
    digest=reg.digest(row)
    a=baseline.evaluate(row,width,offsets,manual_contact_mode=mode)
    b=sweep.evaluate(row,width,offsets,mode,DV,CAP)
    out=sweep.comparison(name,row,digest,a,b)
    out["baseline_replay_equal"]=a["trace_sha256"]==a["reference_sha256"]
    out["required_ticks"]=row["scenario"]["ticks"]
    out["baseline_strict_complete"]=(a["status"]=="COMPLETE" and
        a["ticks"]==out["required_ticks"] and not any(a["metrics"].values()))
    out["candidate_strict_complete"]=(b["status"]=="COMPLETE" and
        b["ticks"]==out["required_ticks"] and not any(b["metrics"].values()))
    return out

def collect(research):
    tuning=[compare_case(*c) for c in sweep.cases(research)]
    reg.require(len(tuning)==20,"tuning coverage")
    tuning_gate=individual_gate(tuning)
    print("REAR_TUNING_INDIVIDUAL "+json.dumps(tuning_gate,sort_keys=True),flush=True)
    rows=[]
    for c in holdout_cases():
        row=compare_case(c["name"],c["row"],c["width"],c["offsets"],"strict")
        rows.append(row)
        print("REAR_HOLDOUT_CASE "+json.dumps(row,sort_keys=True),flush=True)
    reg.require(len(rows)==12 and len({r["input_sha256"] for r in rows})==12,"holdout coverage")
    report=individual_gate(rows)
    report.update(baseline_strict_complete=sum(r["baseline_strict_complete"] for r in rows),
        candidate_strict_complete=sum(r["candidate_strict_complete"] for r in rows),
        baseline_failures=[r["name"] for r in rows if not r["baseline_strict_complete"]],
        candidate_failures=[r["name"] for r in rows if not r["candidate_strict_complete"]],
        strict_safety="PASS" if all(r["candidate_strict_complete"] and
            r["baseline_replay_equal"] and r["replay_equal"] and r["unchanged"]
            for r in rows) else "FAIL")
    print("REAR_HOLDOUT_GATE "+json.dumps(report,sort_keys=True),flush=True)
    return dict(schema=1,scope="FIXED_CANDIDATE_ADDITIONAL_ADVERSARIAL_VALIDATION",
                candidate="dv150-nominal",tuning=tuning,tuning_gate=tuning_gate,
                holdouts=rows,holdout_gate=report,
                release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research",type=Path,default=Path("research"))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    reg.publish_once(args.output,collect(args.research))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
