"""Verify persisted Stage A1 evidence against original scenario inputs.

A valid file can contain an inconclusive result; only an independently
replayed witness certifies existence within the declared hard model.
This verifier does not prove library exhaustion or optimality, and
never authorizes promotion.
"""
import argparse
import json
from pathlib import Path
from . import simulation_joint_trajectory_oracle as oracle
from . import simulation_temporal_bottleneck as temporal
from . import registry as reg

def verify_report(report,research):
    reg.require(report["schema"]==1 and report["model"]==oracle.MODEL
                and report["offline_future_inputs"] is True
                and report["release_status"]=="BLOCKED"
                and report["promotion"]=="NOT_AUTHORIZED","report scope")
    fixtures={name:(row,width,offsets,mode) for name,row,width,offsets,mode
              in temporal.critical_cases(research)}
    reg.require(set(report["cases"])==set(fixtures)==set(temporal.CRITICAL),
                "critical coverage")
    results={}
    for name,(row,width,offsets,mode) in fixtures.items():
        c=report["cases"][name];p=oracle.problem(row,width,offsets)
        reg.require(c["name"]==name and c["input_sha256"]==reg.digest(row)
                    and c["width"]==width and c["ticks"]==p["ticks"]
                    and c["offsets"]==[[i,y] for i,y in sorted(offsets.items())]
                    and c["promotion"]=="NOT_AUTHORIZED","fixture binding")
        reg.require(type(c["pair_checks"]) is int and type(c["budget"]) is int
                    and 0<=c["pair_checks"]<=c["budget"]<=oracle.DEFAULT_BUDGET,
                    "search bounds")
        if c["status"]=="WITNESS":
            paths={int(i):tuple(tuple(a) for a in path)
                   for i,path in c["witness_paths"].items()}
            reg.require(c["independent_verified"] is True and
                        c["scope_status"]=="PASS" and
                        c["witness_sha256"]==reg.digest(paths)
                        and oracle.verify(p,paths),"persisted witness invalid")
            results[name]="VERIFIED_WITNESS"
        else:
            reg.require(c["status"] in ("LIBRARY_EXHAUSTED","BUDGET_EXHAUSTED")
                        and c["independent_verified"] is False
                        and c["witness_sha256"] is None
                        and "witness_paths" not in c
                        and c["scope_status"]=="INCONCLUSIVE","unresolved scope")
            results[name]="INCONCLUSIVE"
    expected="WITNESSES_FOUND_PENDING_REVIEW" if all(v=="VERIFIED_WITNESS"
             for v in results.values()) else "INCONCLUSIVE"
    reg.require(report["stage_a_status"]==expected,"aggregate binding")
    return dict(cases=results,stage_a_status=expected,
        verified=sum(v=="VERIFIED_WITNESS" for v in results.values()),
        promotion="NOT_AUTHORIZED")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--report",type=Path,required=True)
    a=p.parse_args()
    print("STAGE_A_REPLAY "+json.dumps(verify_report(reg.read_json(a.report),a.research),
                                      sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
