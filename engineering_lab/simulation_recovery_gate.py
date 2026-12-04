"""REV9.2.9: fail-closed recovery release evidence, not sporting authorization.

Legacy robustness results are separately bound to the current revision and
original plan. Strict candidate outcomes are computed afresh. Diagnostic
contacts and geometric certificates never substitute for full completion.
"""
import argparse
import json
from pathlib import Path
from . import registry as reg, experimental as exp, simulation_runner as runner
from . import simulation_robustness as robust, simulation_foundation as base
from . import simulation_builder as builder, simulation_monte_carlo as mc
from . import simulation_adverse_suite as suite, simulation_narrow_corridor as narrow
from . import simulation_recovery_audit as audit

def legacy_evidence(root,ident,s,cfg,sha):
    # QA already runs the full independent simulation-robustness-check.
    # Rebind its persisted evidence and original exact criterion definitions,
    # not a second expensive simulation or a self-reported PASS string.
    summary=reg.verify(root,ident)
    scenario=reg.read_json(root/"scenario.json")
    reg.require(scenario==base.normalize(s),"legacy scenario binding")
    origin=reg.read_json(root/"source.json")
    reg.require(origin==runner.origin(scenario,origin["source_id"],origin["recipe"],sha),
                "legacy source binding")
    p=reg.read_json(root/(ident+".plan.json"))
    expected=runner.plan(scenario,origin,ident,sha,robust.Profile(scenario,cfg))
    reg.require(p==expected and len(p["criteria"])==45,"legacy criteria binding")
    result=reg.read_json(root/(ident+".result.json"))
    artifact=reg.read_json(root/"artifacts"/"simulation.json")
    reg.require(result["evidence"][0]["file"]=="simulation.json" and len(result["evidence"])==1
        and artifact["revision"]==sha and artifact["model"]==robust.MODEL
        and artifact["scenario_sha256"]==reg.digest(scenario)
        and artifact["origin_sha256"]==reg.digest(origin)
        and artifact["plan_sha256"]==summary["plan_sha256"]
        and artifact["observations"]["metrics"]==result["metrics"],"legacy artifact binding")
    metrics=result["metrics"]
    checks={k:dict(rule=rule,observed=metrics.get(k),
        status="PASS" if k in metrics and reg.check(rule,metrics[k]) else "FAIL")
        for k,rule in sorted(p["criteria"].items())}
    return dict(id=ident,revision=sha,plan_sha256=summary["plan_sha256"],
        criteria=checks,status="PASS" if all(v["status"]=="PASS" for v in checks.values()) else "FAIL")

def strict_pass(a):
    return (a["strict_gate"]=="PASS" and a["classification"]=="COMPLETE"
        and a["status"]=="COMPLETE" and a["ticks"]==a["required_ticks"]
        and a["unchanged"] is True and a["reference_equal"] is True
        and set(a["metrics"])=={"invariants","contacts","manual","physical","boundary","flags","replay"}
        and all(type(v) is int and v==0 for v in a["metrics"].values())
        and type(a["max_nodes"]) is int and 0<=a["max_nodes"]<=4096)

def summarize(legacy,frozen,adverse):
    reg.require(set(legacy)=={"dry","wet"},"legacy group coverage")
    reg.require(len(frozen)==8 and {(a["group"],a["index"]) for a in frozen}
                =={(g,i) for g in ("dry","wet") for i in range(4)},"frozen coverage")
    expected={c["name"]:c["expectation"] for c in suite.manifest()}
    reg.require(len(adverse)==len(expected) and {a["name"]:a["expectation"] for a in adverse}
                ==expected,"adverse coverage")
    def row_gate(rows):
        failed=[a["case_id"] for a in rows if not strict_pass(a)]
        return dict(status="FAIL" if failed else "PASS",passed=len(rows)-len(failed),
                    required=len(rows),blockers=failed)
    previous=dict(status="PASS" if all(x["status"]=="PASS" and len(x["criteria"])==45
                 and all(v["status"]=="PASS" for v in x["criteria"].values())
                 for x in legacy.values()) else "FAIL",criteria_per_group=45)
    positives=[a for a in adverse if a["expectation"]=="COMPLETE"]
    stress=[a for a in adverse if a["expectation"]=="INVESTIGATE"]
    negative=[a for a in adverse if a["expectation"] in ("EMPTY_DOMAIN","FIXED_MANUAL_CONTACT")]
    failures=[a["case_id"] for a in negative if not (
        a["status"]==a["expectation"] and a["ticks"]==0 and a["strict_gate"]=="FAIL"
        and a["unchanged"] is True and a["reference_equal"] is True
        and not any(a["metrics"].values())
        and ((a["expectation"]=="EMPTY_DOMAIN" and any(
            x["id"]==1 and x["cause"]=="CAP_BELOW_MINIMUM_SPEED" for x in a["failure"]["empty"]))
          or (a["expectation"]=="FIXED_MANUAL_CONTACT" and
              any(x["pair"]==[2,3] for x in a["manual_evidence"])))) ]
    held=[dict(case_id=a["case_id"],vehicles=a["return_evidence"]) for a in frozen+adverse
          if a["return_evidence"]]
    gates=dict(legacy=previous,frozen_strict=row_gate(frozen),
        adverse_stress=row_gate(stress),clear_return=row_gate(positives),
        negative_controls=dict(status="FAIL" if failures else "PASS",
            required=len(negative),passed=len(negative)-len(failures),blockers=failures),
        terminal_return=dict(status="INCONCLUSIVE" if held else "PASS",held=held),
        oriented_track_integration=dict(status="NOT_RUN"),
        post_merge_regression=dict(status="NOT_RUN"))
    return dict(gates=gates,blocking_gates=[k for k,v in gates.items() if v["status"]!="PASS"],
                release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def collect(research,dry_registry,wet_registry,sha):
    dry=reg.read_json(research/"simulation-foundation.json")
    wet,_=builder.build(reg.read_json(research/"simulation-builder.json"))
    legacy={};frozen=[];adverse=[]
    for group,s,root in (("dry",dry,dry_registry),("wet",wet,wet_registry)):
        cfg=reg.read_json(research/("simulation-monte-carlo-"+group+".json"))
        legacy[group]=legacy_evidence(root,"EXP-ROB-"+group.upper(),s,cfg,sha)
        for row in mc.generate(s,cfg):
            a=audit.inspect(row)
            frozen.append(dict(case_id=group+"-"+str(row["index"]),group=group,index=row["index"],**a))
    for c in suite.manifest():
        cert=None
        if c["name"].startswith("narrow-closing-"):
            cert=narrow.fixed_corridor_certificate(c["row"],c["width"],1,2,3,c["offsets"])
        a=audit.inspect(c["row"],c["width"],c["offsets"],cert)
        adverse.append(dict(case_id=c["name"],name=c["name"],expectation=c["expectation"],
                            manifest_sha256=suite.binding(c),**a))
    return dict(schema=1,revision=sha,legacy=legacy,frozen=frozen,adverse=adverse,
                **summarize(legacy,frozen,adverse))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--research",type=Path,default=Path("research"))
    p.add_argument("--dry-registry",type=Path,required=True)
    p.add_argument("--wet-registry",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--require-pass",action="store_true",
        help="Exit nonzero when the release remains blocked; default is evidence collection.")
    args=p.parse_args()
    sha,checkout=exp.revision()
    reg.require(not args.output.resolve().is_relative_to(checkout),"evidence outside checkout")
    report=collect(args.research,args.dry_registry,args.wet_registry,sha)
    reg.publish_once(args.output,report)
    print("RECOVERY_RELEASE_GATE "+json.dumps(dict(revision=sha,gates=report["gates"],
        blocking_gates=report["blocking_gates"],release_status=report["release_status"],
        promotion=report["promotion"]),sort_keys=True),flush=True)
    return int(args.require_pass and report["release_status"]!="PASS")

if __name__=="__main__":
    raise SystemExit(main())
