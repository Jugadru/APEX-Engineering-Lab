"""Paired synthetic pace policies, not pit strategy or sporting classification."""
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_agents as agents
from . import simulation_events as events, simulation_runner as runner, strategy_risk as risk, experimental as exp

MODEL="paired-pace-policy-v1"
LIMITATIONS=events.LIMITATIONS+" Counterfactual focal-car pace policies only; requested pedal exposure and abrupt speed drops are proxies, not fuel, tyre wear or calibrated risk. No pit optimization or universal winner."
# All policies retain at least the original 5301 mm margin.
POLICIES={"conservative":(350,250,10301),"balanced":(500,350,5301),"aggressive":(750,550,5301)}
MAX_TICKS=240

def normalize(config,s):
    reg.exact(config,"schema focal_car_id calendar")
    reg.require(type(config["schema"]) is int and config["schema"]==1,"competition schema")
    focal=config["focal_car_id"]
    reg.require(base.integer(focal,1,99) and any(c["car_id"]==focal and c["control"]=="automatic" for c in s["cars"]),"automatic focal car required")
    reg.require(s["ticks"]<=MAX_TICKS,"paired tick budget")
    return dict(schema=1,focal_car_id=focal,calendar=events.normalize(config["calendar"],s))

def score(obs,focal):
    v=next(c for c in obs["final_state"] if c["car_id"]==focal)
    d=obs["diagnostics"]
    return dict(distance_mm=v["distance_mm"],final_speed_mmps=v["speed_mmps"],
                requested_pedal_permille_ticks=d["focal_pedal_permille_ticks"],
                limited_steps=d["focal_limited_steps"],speed_drop_mmps=d["focal_speed_drop_mmps"],
                contact_pair_ticks=d["focal_contact_pair_ticks"])

def compare(rows):
    base_row=rows["balanced"];out={}
    for name,row in rows.items():
        out[name]={k:row[k]-base_row[k] for k in base_row}
    return out

class Profile:
    MODEL=MODEL
    HYPOTHESIS="Paired focal-car pace policies use identical initial and exogenous conditions, preserve all previous criteria, and reproduce each policy outcome and comparison."
    LIMITATIONS=LIMITATIONS
    CRITERIA=events.Profile.CRITERIA | {
        "policy_application_mismatches":dict(op="eq",threshold=0,unit="count"),
        "policy_tick_mismatches":dict(op="eq",threshold=0,unit="count"),
        "policy_runs_completed":dict(op="eq",threshold=3,unit="count"),
        "balanced_baseline_mismatches":dict(op="eq",threshold=0,unit="count")}
    def __init__(self,s,config):
        self.configuration=normalize(config,base.normalize(s))
    def validate(self,s):
        reg.require(self.configuration==normalize(self.configuration,s),"competition binding")
    def evaluate(self,s):
        s=base.normalize(s);self.validate(s)
        c=self.configuration["calendar"];focal=self.configuration["focal_car_id"]
        results={};scores={}
        for name in risk.PROFILES:
            policy=(focal,*POLICIES[name])
            obs=agents.evaluate(s,events.timeline(s,c),events.reference_timeline(s,c),len(c["events"]),policy)
            results[name]=obs;scores[name]=score(obs,focal)
        # Verify balanced exactly reproduces the pre-existing event profile, not just a score.
        baseline=events.Profile(s,c).evaluate(s)
        balanced=results["balanced"]
        mismatch=sum(balanced[k]!=baseline[k] for k in ("trace","reference_trace_sha256","final_state","elapsed_simulation_ms"))
        metrics={k:sum(o["metrics"][k] for o in results.values()) for k in balanced["metrics"] if k!="ticks_executed"}
        metrics.update(ticks_executed=min(o["metrics"]["ticks_executed"] for o in results.values()),
                       policy_tick_mismatches=sum(abs(o["metrics"]["ticks_executed"]-s["ticks"]) for o in results.values()),
                       policy_runs_completed=len(results),balanced_baseline_mismatches=mismatch)
        trace=[results[n]["trace_sha256"] for n in risk.PROFILES]
        ref=[results[n]["reference_trace_sha256"] for n in risk.PROFILES]
        diagnostics=dict(focal_car_id=focal,calendar_sha256=reg.digest(c),
                         policy_parameters={n:list(POLICIES[n]) for n in risk.PROFILES},
                         scores=scores,deltas_vs_balanced=compare(scores),
                         total_policy_ticks=sum(o["metrics"]["ticks_executed"] for o in results.values()),
                         baseline_trace_sha256=baseline["trace_sha256"],
                         policy_trace_sha256={n:results[n]["trace_sha256"] for n in risk.PROFILES})
        return dict(metrics=metrics,diagnostics=diagnostics,trace=trace,trace_sha256=reg.digest(trace),
                    reference_trace_sha256=reg.digest(ref),elapsed_simulation_ms=metrics["ticks_executed"]*s["tick_ms"],
                    configuration=self.configuration,policy_results=results,
                    comparison_meaning="PAIRED_COUNTERFACTUAL_NOT_SPORTING_RANKING")

def add_commands(sub):
    for name in ("simulation-competition","simulation-competition-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--config",type=Path,required=True)
        if name=="simulation-competition":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-competition" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    p=Profile(reg.read_json(source/"scenario.json"),reg.read_json(args.config))
    if args.action=="simulation-competition":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,p)
    return runner.check(args.registry,args.id,sha,p)
