"""Compare candidate to preserved B1.3, separately from original gate."""
import argparse
import json
from pathlib import Path
from . import registry as reg
from . import simulation_rear_forecast_holdout as holdout

def compare(old,new):
    reg.require((old["model"],new["model"]) in (
        ("causal-nominal-joint-prefix-v1","causal-nominal-joint-neutralization-v1"),
        ("causal-nominal-joint-neutralization-v1","causal-nominal-joint-early-settle-v1"),
        ("causal-nominal-joint-neutralization-v1","causal-conditional-recourse-v1"),
        ("causal-nominal-joint-neutralization-v1","causal-delayed-command-screen-v1")),"model binding")
    result={}
    for group,required in (("original",20),("prior_adverse",12)):
        a={x["name"]:x for x in old[group]};b={x["name"]:x for x in new[group]}
        reg.require(len(a)==len(b)==required and set(a)==set(b),"coverage")
        rows=[]
        for name in sorted(a):
            x,y=a[name],b[name]
            reg.require(x["input_sha256"]==y["input_sha256"],"scenario binding")
            rows.append(dict(name=name,old_ticks=x["new_ticks"],new_ticks=y["new_ticks"],
                old_status=x["new_status"],new_status=y["new_status"],
                old_metrics=x["new_metrics"],new_metrics=y["new_metrics"],
                old_held=x["new_held"],new_held=y["new_held"],
                old_mm=x["new_mm"],new_mm=y["new_mm"],
                unchanged=x["unchanged"] and y["unchanged"],
                replay_equal=x["replay_equal"] and y["replay_equal"]))
        result[group]=holdout.individual_gate(rows)
        result[group]["rows"]=rows
    status="PASS" if all(v["individual_nonregression"]=="PASS" for v in result.values()) else "FAIL"
    return dict(status=status,groups=result,promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--candidate",type=Path,required=True)
    a=p.parse_args()
    result=compare(reg.read_json(a.reference),reg.read_json(a.candidate))
    summary={k:{a:b for a,b in v.items() if a!="rows"} for k,v in result["groups"].items()}
    print("B1_PREDECESSOR_NONREGRESSION "+json.dumps(dict(reference=a.reference.name,candidate=a.candidate.name,status=result["status"],groups=summary,
          promotion="NOT_AUTHORIZED"),sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

if __name__=="__main__":
    raise SystemExit(main())
