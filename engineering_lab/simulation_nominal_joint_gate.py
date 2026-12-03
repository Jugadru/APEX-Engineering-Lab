"""Explicit failing behavioral check; evidence collection stays separate."""
import argparse
import json
from pathlib import Path
from . import registry as reg

def evaluate(report):
    reg.require(report["schema"]==1 and len(report["original"])==20 and
                len(report["prior_adverse"])==12,"B1 coverage")
    a=report["summary"]["original"];b=report["summary"]["prior_adverse"]
    checks=dict(original_comparability=a["aggregate"]["compared"]==20,
        original_full_return=a["aggregate"]["full_return"]=="PASS",
        original_individual_nonregression=a["individual_nonregression"]=="PASS",
        original_individual_improvement=a["individual_improvement"]=="PASS",
        prior_adverse_comparability=b["aggregate"]["compared"]==12,
        prior_adverse_strict_safety=b["strict_safety"]=="PASS",
        prior_adverse_full_return=b["aggregate"]["full_return"]=="PASS",
        prior_adverse_individual_nonregression=b["individual_nonregression"]=="PASS",
        deterministic_replay=all(c["replay_equal"] and c["baseline_replay_equal"] and
            c["unchanged"] for c in report["original"]+report["prior_adverse"]))
    return dict(status="PASS" if all(checks.values()) else "FAIL",
        checks=checks,failed=[k for k,v in checks.items() if not v],
        promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    result=evaluate(reg.read_json(a.report))
    print("STAGE_B1_BEHAVIOR_CHECK "+json.dumps(result,sort_keys=True),flush=True)
    return int(result["status"]!="PASS")

if __name__=="__main__":
    raise SystemExit(main())
