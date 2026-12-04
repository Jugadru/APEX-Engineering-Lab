"""Offline factorial rear-contingency sensitivity; no sporting promotion.

Six predefined forecasts, same original 20 cases, same solver and controls.
The less conservative acceleration/progress assumptions are hypotheses, not
physical safety guarantees. All variants retain original return projection,
reserve and escape horizon. No future events supplied to any controller.
This is exploratory tuning on known cases; independent holdouts are required
before any policy could be selected. Default protected controller unchanged.
"""
import argparse
import json
from pathlib import Path
from . import simulation_rear_protected_return as shield
from . import simulation_cooperative_gap as baseline
from . import simulation_early_return_failure as gates
from . import simulation_multiagent_episode as ep
from . import simulation_monte_carlo as mc, simulation_builder as builder
from . import simulation_adverse_suite as suite, registry as reg

VARIANTS=tuple((f"dv{dv}-{label}",dv,cap)
    for dv in (300,150,0)
    for label,cap in (("contingency",shield.CONTINGENCY_SPEED),("nominal",None)))

class ForecastController(shield.Controller):
    def __init__(self,dv,cap):
        super().__init__()
        self.dv=dv
        self.cap=cap

    def contingency_veto(self,snapshot,desired,manual,ident,path):
        return shield.rear_veto(snapshot,desired,manual,ident,path,
                              manual_dv=self.dv,ego_cap=self.cap)

def cases(research):
    dry=reg.read_json(research/"simulation-foundation.json")
    wet,_=builder.build(reg.read_json(research/"simulation-builder.json"))
    for label,s in (("dry",dry),("wet",wet)):
        cfg=reg.read_json(research/("simulation-monte-carlo-"+label+".json"))
        for row in mc.generate(s,cfg):
            yield label+"-"+str(row["index"]),row,5000,{},"record"
    for c in suite.manifest():
        yield c["name"],c["row"],c["width"],c["offsets"],"strict"

def held(row,result):
    manual={c["car_id"] for c in row["scenario"]["cars"] if c["control"]=="manual"}
    frame=result["last"]
    return [[c["id"],c["lateral_mm"],frame["steps"][c["id"]]]
        for c in frame["snapshot"]["cars"] if c["id"] not in manual and
        (c["lateral_mm"] or frame["steps"][c["id"]])]

def comparison(name,row,digest,a,b):
    oh,nh=held(row,a),held(row,b)
    return dict(name=name,input_sha256=digest,
        old_ticks=a["ticks"],new_ticks=b["ticks"],
        old_status=a["status"],new_status=b["status"],
        old_metrics=a["metrics"],new_metrics=b["metrics"],
        old_trace=a["trace_sha256"],new_trace=b["trace_sha256"],
        replay_equal=b["trace_sha256"]==b["reference_sha256"],
        unchanged=reg.digest(row)==digest,old_held=oh,new_held=nh,
        old_mm=sum(abs(x[1]) for x in oh),new_mm=sum(abs(x[1]) for x in nh),
        failure=b["last"].get("failure"))

def evaluate(row,width,offsets,mode,dv,cap):
    return ep.evaluate(row,width,initial_offsets=offsets,node_limit=4096,
        solver="sparse",audit="integer",kernel="original",diagnostics=True,
        fleet_policy_factory=lambda:ForecastController(dv,cap),
        manual_contact_mode=mode)

def collect(research):
    fixtures=list(cases(research))
    reg.require(len(fixtures)==20 and len({c[0] for c in fixtures})==20,"original coverage")
    baselines={}
    for name,row,width,offsets,mode in fixtures:
        digest=reg.digest(row)
        result=baseline.evaluate(row,width,offsets,manual_contact_mode=mode)
        reg.require(reg.digest(row)==digest and result["trace_sha256"]==
                    result["reference_sha256"],"baseline binding")
        baselines[name]=(digest,result)
    reports=[]
    for label,dv,cap in VARIANTS:
        rows=[]
        for name,row,width,offsets,mode in fixtures:
            digest,a=baselines[name]
            b=evaluate(row,width,offsets,mode,dv,cap)
            if (dv,cap)==(shield.MANUAL_DV,shield.CONTINGENCY_SPEED):
                control=shield.evaluate(row,width,offsets,manual_contact_mode=mode)
                reg.require(b==control,"default forecast changed")
            rows.append(comparison(name,row,digest,a,b))
        gate=gates.comparative_gate(rows)
        summary=dict(variant=label,manual_dv_mmps_per_tick=dv,
                     ego_forecast_cap_mmps=cap,gate=gate,
                     critical=[{k:r[k] for k in ("name","new_ticks","new_status","new_held","new_mm","failure")}
                               for r in rows if r["old_held"] or r["name"] in gate["regressed"]])
        reports.append(dict(**summary,rows=rows))
        print("REAR_FORECAST_VARIANT "+json.dumps(summary,sort_keys=True),flush=True)
    # No automatic winner selection: this ensemble is the tuning data.
    return dict(schema=1,scope="EXPLORATORY_FORECAST_SENSITIVITY",
                variants=reports,release_status="BLOCKED",promotion="NOT_AUTHORIZED")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--research",type=Path,default=Path("research"))
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report=collect(args.research)
    reg.publish_once(args.output,report)
    print("REAR_FORECAST_SUMMARY "+json.dumps({r["variant"]:r["gate"]
          for r in report["variants"]},sort_keys=True),flush=True)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
