"""Small deterministic pseudo-random paired ensemble; not real race probabilities."""
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as runner
from . import simulation_agents as agents, simulation_events as events
from . import simulation_competition as comp, simulation_predictive as pred, experimental as exp

MODEL="paired-scenario-ensemble-v1"
ALGORITHM="sha256-domain-separated-ensemble-v1"
NAMES=(*comp.POLICIES,"predictive")
LIMITATIONS=pred.LIMITATIONS+" Small artificial pseudo-random ensemble; no calibrated event probabilities, real race risk, confidence claim or universal policy ranking. Original strict baseline gates retained; ensemble contact outcomes are observations, not discarded samples."
MAX_SAMPLES=4

def draw(seed,index,channel,lo,hi):
    # Domain-separated integer draw; fixed modulo mapping, not cryptographic randomness.
    return lo+int(reg.digest([ALGORITHM,seed,index,channel])[:16],16)%(hi-lo+1)

def normalize(config,s):
    reg.exact(config,"schema seed samples baseline")
    reg.require(type(config["schema"]) is int and config["schema"]==1,"ensemble schema")
    reg.require(base.integer(config["seed"],0,2**32-1) and base.integer(config["samples"],2,MAX_SAMPLES),"ensemble seed/count")
    reg.require(12<=s["ticks"]<=120,"ensemble tick budget")
    return dict(schema=1,seed=config["seed"],samples=config["samples"],baseline=comp.normalize(config["baseline"],s))

def generate(s,c):
    s=base.normalize(s);c=normalize(c,s);out=[]
    length=s["track_length_mm"];ticks=s["ticks"];seed=c["seed"]
    for i in range(c["samples"]):
        def d(channel,lo,hi):return draw(seed,i,channel,lo,hi)
        spacing=d("spacing",8000,18000);anchor=d("anchor",0,length-1)
        weather=("dry","wet")[d("initial_weather",0,1)]
        order=sorted(s["cars"],key=lambda car:(d("grid-"+str(car["car_id"]),0,2**64-1),car["car_id"]))
        cars=[]
        for slot,car in enumerate(order):
            v=max(0,min(120000,car["speed_mmps"]+d("speed-"+str(car["car_id"]),-4000,4000)))
            cars.append(dict(car,progress_mm=(anchor-slot*spacing)%length,speed_mmps=v))
        first=d("weather_change",1,ticks//3)
        yellow=d("yellow",ticks//3+1,ticks//2)
        neutral=d("neutral",ticks//2+1,2*ticks//3)
        green=d("green",2*ticks//3+1,ticks-1)
        other="wet" if weather=="dry" else "dry"
        calendar=dict(schema=1,events=[dict(tick=first,kind="weather",value=other),
            dict(tick=yellow,kind="flag",value="yellow"),
            dict(tick=neutral,kind="flag",value="safety_car"),
            dict(tick=green,kind="flag",value="green"),
            dict(tick=green,kind="weather",value=weather)])
        scenario=base.normalize(dict(s,scenario_id="SCN-ENSEMBLE-"+str(i+1),
                    seed=d("scenario_seed",0,2**32-1),initial_weather=weather,cars=cars))
        cfg=comp.normalize(dict(schema=1,focal_car_id=c["baseline"]["focal_car_id"],calendar=calendar),scenario)
        out.append(dict(index=i,spacing_mm=spacing,scenario=scenario,config=cfg,
                        scenario_sha256=reg.digest(scenario),config_sha256=reg.digest(cfg)))
    return out

def sample(row):
    s=row["scenario"];c=row["config"];focal=c["focal_car_id"];cal=c["calendar"]
    scores={};checks={};traces={};refs={}
    errors=dict(ticks=0,replay=0,invariants=0,manual=0,contracts=0,input_mutations=0)
    original=reg.digest([s,c])
    for name,params in comp.POLICIES.items():
        obs=agents.evaluate(s,events.timeline(s,cal),events.reference_timeline(s,cal),len(cal["events"]),(focal,*params))
        m=obs["metrics"];d=obs["diagnostics"];v=comp.score(obs,focal)
        errors["ticks"]+=abs(m["ticks_executed"]-s["ticks"])
        errors["replay"]+=m["replay_mismatches"]+int(obs["trace_sha256"]!=obs["reference_trace_sha256"])
        errors["invariants"]+=m["state_invariant_violations"]
        errors["manual"]+=m["manual_override_violations"]+m["invalid_commands"]
        errors["contracts"]+=sum(v for k,v in m.items() if k not in
             ("ticks_executed","replay_mismatches","state_invariant_violations","manual_override_violations","invalid_commands"))
        scores[name]=dict(distance_mm=v["distance_mm"],focal_pair_ticks=v["contact_pair_ticks"],
                          global_onsets=d["new_contact_pair_ticks"],final_speed_mmps=v["final_speed_mmps"])
        checks[name]=m;traces[name]=obs["trace_sha256"];refs[name]=obs["reference_trace_sha256"]
        errors["input_mutations"]+=int(reg.digest([s,c])!=original)
    obs=pred.evaluate(s,c);n=obs["counts"]
    errors["ticks"]+=abs(n["ticks"]-s["ticks"])
    errors["replay"]+=n["replay"]+int(obs["trace_sha256"]!=obs["reference_trace_sha256"])
    errors["invariants"]+=n["invariants"];errors["manual"]+=n["manual"]
    errors["contracts"]+=n["bounds"]+n["contact_oracle"]+n["unexplained_contacts"]+abs(n["events"]-len(cal["events"]))
    errors["input_mutations"]+=int(reg.digest([s,c])!=original)
    scores["predictive"]=dict(distance_mm=obs["focal_distance_mm"],focal_pair_ticks=n["focal_pair_ticks"],
                              global_onsets=n["new_global_contacts"],final_speed_mmps=obs["focal_speed_mmps"])
    checks["predictive"]=n;traces["predictive"]=obs["trace_sha256"];refs["predictive"]=obs["reference_trace_sha256"]
    return dict(index=row["index"],scores=scores,checks=checks,errors=errors,traces=traces,reference_traces=refs,
                first_infeasible=obs["first_infeasible"],first_predictive_mismatch=obs["first_mismatch"])

def distribution(values):
    # Exact finite-sample totals; means are sum/count, not estimates of real probabilities.
    return dict(count=len(values),sum=sum(values),min=min(values),max=max(values),
                sorted_values=sorted(values))

def aggregate(rows):
    keys=("distance_mm","focal_pair_ticks","global_onsets","final_speed_mmps")
    summaries={name:{k:distribution([r["scores"][name][k] for r in rows]) for k in keys} for name in NAMES}
    deltas={name:{k:distribution([r["scores"][name][k]-r["scores"]["balanced"][k] for r in rows]) for k in keys} for name in NAMES}
    adverse={name:[r["index"] for r in rows if r["scores"][name]["focal_pair_ticks"]>0] for name in NAMES}
    worse=[r["index"] for r in rows if r["scores"]["predictive"]["global_onsets"]>r["scores"]["conservative"]["global_onsets"]]
    infeasible=[r["index"] for r in rows if r["checks"]["predictive"]["infeasible_ticks"]>0]
    return dict(summaries=summaries,deltas_vs_balanced=deltas,contact_samples=adverse,
                predictive_global_regression_samples=worse,predictive_infeasible_samples=infeasible,
                interpretation="DESCRIPTIVE_SYNTHETIC_SAMPLE_NOT_RACE_PROBABILITY")

class Profile:
    MODEL=MODEL
    HYPOTHESIS="Retain strict original predictive baseline gates and execute every precommitted paired scenario/policy with exact reference agreement, preserved commands and complete adverse observations."
    LIMITATIONS=LIMITATIONS
    def __init__(self,s,config):
        s=base.normalize(s);c=normalize(config,s)
        self.manifest=generate(s,c)
        self.configuration=dict(c,algorithm=ALGORITHM,manifest_sha256=reg.digest(self.manifest))
        self.CRITERIA=pred.Profile.CRITERIA | {k:dict(op="eq",threshold=0,unit="count") for k in
            ("ensemble_tick_mismatches","ensemble_replay_mismatches","ensemble_invariant_violations",
             "ensemble_manual_violations","ensemble_contract_violations","ensemble_input_mutations")}
        self.CRITERIA.update(ensemble_samples_completed=dict(op="eq",threshold=c["samples"],unit="count"),
                             ensemble_policy_runs_completed=dict(op="eq",threshold=4*c["samples"],unit="count"))
    def validate(self,s):
        c={k:self.configuration[k] for k in ("schema","seed","samples","baseline")}
        reg.require(c==normalize(c,s),"ensemble configuration")
        reg.require(self.configuration["algorithm"]==ALGORITHM and self.manifest==generate(s,c)
                    and self.configuration["manifest_sha256"]==reg.digest(self.manifest),"ensemble manifest binding")
    def evaluate(self,s):
        s=base.normalize(s);self.validate(s)
        obs=pred.Profile(s,self.configuration["baseline"]).evaluate(s)
        rows=[sample(row) for row in self.manifest]
        totals={k:sum(r["errors"][k] for r in rows) for k in ("ticks","replay","invariants","manual","contracts","input_mutations")}
        obs["metrics"].update(ensemble_tick_mismatches=totals["ticks"],ensemble_replay_mismatches=totals["replay"],
            ensemble_invariant_violations=totals["invariants"],ensemble_manual_violations=totals["manual"],
            ensemble_contract_violations=totals["contracts"],ensemble_input_mutations=totals["input_mutations"],
            ensemble_samples_completed=len(rows),ensemble_policy_runs_completed=sum(len(r["scores"]) for r in rows))
        trace=[[r["traces"][n] for n in NAMES] for r in rows]
        ref=[[r["reference_traces"][n] for n in NAMES] for r in rows]
        obs["ensemble"]=dict(configuration=self.configuration,manifest=self.manifest,rows=rows,aggregate=aggregate(rows),
                            trace_sha256=reg.digest(trace),reference_trace_sha256=reg.digest(ref))
        obs["diagnostics"]["ensemble"]=dict(**obs["ensemble"]["aggregate"],samples=len(rows),
            policy_runs=sum(len(r["scores"]) for r in rows),manifest_sha256=self.configuration["manifest_sha256"],
            trace_sha256=reg.digest(trace),reference_trace_sha256=reg.digest(ref))
        return obs

def add_commands(sub):
    for name in ("simulation-monte-carlo","simulation-monte-carlo-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--config",type=Path,required=True)
        if name=="simulation-monte-carlo":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-monte-carlo" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    p=Profile(reg.read_json(source/"scenario.json"),reg.read_json(args.config))
    if args.action=="simulation-monte-carlo":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,p)
    return runner.check(args.registry,args.id,sha,p)
