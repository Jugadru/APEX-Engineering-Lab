"""Research-only strategic evidence gates; no gameplay adapter."""
import argparse
import json
import math
from pathlib import Path
from . import registry as reg, experimental as exp, exp_reports
from . import strategy_historical as h, strategy_historical_validation as v
from . import racecraft_historical_reference as hist

ENTRIES=(
("strategy_weather_decision","strategy","EXP-STRATEGY-001"),
("strategy_adaptive_decision","adaptive","EXP-ADAPTIVE-001"),
("strategy_weather_prediction","weather","EXP-WEATHER-001"),
("strategy_multi_stint","stint","EXP-STINT-001"),
("strategy_tyre_degradation","tyre-strategy","EXP-TYRE-STRATEGY-001"),
("strategy_undercut_overcut","duel","EXP-DUEL-001"),
("strategy_pit_window","window","EXP-WINDOW-001"),
("strategy_traffic_prediction","traffic","EXP-TRAFFIC-001"),
("strategy_adaptive_rival","rival","EXP-RIVAL-001"),
("strategy_double_stack","stack","EXP-STACK-001"),
("strategy_safety_car","sc","EXP-SC-001"),
("strategy_risk","risk","EXP-RISK-001"),
)
LIMITS=("No causal optimal strategy or real-time sporting validation.",
        "No calibrated tyres, weather, Safety Car, traffic or shared-box physics.",
        "No independent provider or prospective trial; downstream rights unresolved.")
def synthetic(reports,sha,specs):
    reg.require(reg.sha40(sha),"exact revision")
    names={name for name,_,_ in ENTRIES}
    reg.require({x["experiment"] for x in reports}==names and len(reports)==len(names),"complete strategy coverage")
    out=[]
    for r in sorted(reports,key=lambda x:x["experiment"]):
        name=r["experiment"];s=specs[name]
        reg.require(r["revision"]==sha and r["reported_status"]=="PASS" and r["origin"]=="SYNTHETIC"
                    and r["promotion"]=="NOT_AUTHORIZED" and r["gameplay_validation"]=="NOT_RUN","synthetic evidence scope")
        reg.require(r["configuration"]==s["config"],"configuration drift")
        rows=r["metrics"]
        reg.require(len(rows)==len(s["criteria"]) and {m["metric"] for m in rows}==set(s["criteria"]),"criteria coverage")
        for m in rows:
            rule=s["criteria"][m["metric"]]
            reg.require(all(m[k]==rule[k] for k in ("op","threshold","unit")) and reg.numeric(m["observed"])
                        and m["criterion_met"] is True and reg.check(rule,m["observed"]),"criterion mismatch")
        out.append(dict(experiment=name,criteria=len(rows),result_sha256=r["result_sha256"]))
    return dict(kind="STRATEGIC_SYNTHETIC_GATE",status="PASS",revision=sha,experiments=out,
                promotion="NOT_AUTHORIZED",gameplay_validation="NOT_RUN",limitations=LIMITS)

def near(a,b):
    return reg.numeric(a) and reg.numeric(b) and math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12)

def historical(old,refined,data,validation,sha):
    reg.require(reg.sha40(sha),"exact revision")
    for r,kind in zip((old,refined,data,validation),("OBSERVATIONAL_PIT_INTERVAL_HOLDOUT","HISTORICAL_DEVELOPMENT_REFINEMENT","OBSERVED_COMPLETED_LAP_RISK_SET","TEMPORAL_OBSERVED_PIT_HAZARD")):
        reg.require(r["kind"]==kind and r["source_sha"]==hist.F1DB_SHA and r["status"]=="PASS"
                    and r["promotion"]=="NOT_AUTHORIZED","historical source/scope")
    reg.require(old["observations"]==refined["observations"]==268 and old["team_beats_baseline"] is False
                and refined["refined_beats_pooled"] is False and refined["fresh_holdout"]=="NOT_RUN","adverse evidence missing")
    reg.require(near(old["baseline_mae_laps"],5.027985074626866) and near(old["team_mae_laps"],5.798507462686567)
                and near(refined["metrics"]["refined"]["mae_laps"],5.742537313432836),"adverse metrics drift")
    reg.require(data["row_sha256"]==v.DEVELOPMENT_DIGEST and data["counts"]==validation["training_counts"]
                and data["counts"]["observed_laps"]==25343,"development binding")
    reg.require(validation["training_year"]==2012 and validation["test_year"]==2013
                and validation["selected"]=="M2" and validation["observations"]==22779
                and validation["test_counts"]["observed_laps"]==22779 and validation["test_counts"]["pit_events"]==951
                and not validation["test_issues"],"temporal evidence binding")
    reg.require(validation["model_sha256"]=="49eef988cd6444d4cbf6bf6540646baaebc1b80cdfaf0988691d28fffafcc249","frozen model changed")
    rounds=validation["round_metrics"]
    reg.require([r["round"] for r in rounds]==list(range(1,20))
                and sum(r["observations"] for r in rounds)==validation["observations"],"round coverage")
    m=validation["metrics"]
    reg.require(set(m)==set(v.MODELS),"model coverage")
    for name in v.MODELS:
        for key in ("brier","log_loss"):
            agg=sum(r["observations"]*r["metrics"][name][key] for r in rounds)/validation["observations"]
            reg.require(near(m[name][key],agg),"aggregate metric mismatch")
        reg.require(0<=m[name]["ece"]<=1 and 0<m[name]["mean_probability"]<1
                    and near(m[name]["observed_rate"],951/22779),"calibration domain")
    intervals=v.bootstrap(rounds,validation["selected"])
    reg.require(intervals==validation["paired_95pct_gain_vs_M1"],"bootstrap replay")
    criteria,status=v.gate(m,validation["selected"],intervals,rounds,validation["test_counts"])
    reg.require(criteria==validation["criteria"] and status==validation["scientific_status"]=="PASS"
                and len(criteria)==10 and all(criteria.values()),"scientific criteria")
    reg.require(near(m["M2"]["brier"],.03846609627206179) and near(m["M2"]["log_loss"],.15726119122440443),"temporal metric drift")
    return dict(kind="STRATEGIC_HISTORICAL_GATE",status="PASS",revision=sha,scientific_status=status,
                criteria=criteria,selected="M2",prior_adverse_preserved=True,
                underprediction=m["M2"]["mean_probability"]<m["M2"]["observed_rate"],
                development_M1_better=validation["selection_log_loss_sums"]["M1"]<validation["selection_log_loss_sums"]["M2"],
                promotion="NOT_AUTHORIZED",gameplay_validation="NOT_RUN",limitations=LIMITS)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("mode",choices=("synthetic","historical"));p.add_argument("--directory",type=Path,required=True)
    p.add_argument("--revision",required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    if a.mode=="synthetic":
        result=synthetic([exp_reports.report(a.directory/folder,ident) for _,folder,ident in ENTRIES],a.revision,exp.specs())
    else:
        result=historical(*(reg.read_json(a.directory/name) for name in ("strategy-historical.json","strategy-refinement.json","strategy-data.json","strategy-validation.json")),a.revision)
    reg.publish_once(a.output,result);print(json.dumps(result,sort_keys=True))

if __name__=="__main__":
    main()
