"""Audit longitudinal infeasibility and compare a bounded throttle reserve challenger.

No promotion: a narrower one-lane corridor between fixed manual cars may be
infeasible even with maximum throttle. Retain all adverse observations.
"""
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as runner
from . import simulation_agents as agents, simulation_events as events
from . import simulation_competition as comp, simulation_predictive as pred
from . import simulation_contact_audit as audit, simulation_monte_carlo as mc, experimental as exp

MODEL="predictive-robustness-audit-v1"
LIMITATIONS=mc.LIMITATIONS+" Same-corridor manual squeeze certificate only under fixed simultaneous rival movements and retained order. Constant-speed TTC is a diagnostic, not a forecast guarantee. Full throttle reserve is an unpromoted challenger; no lateral maneuver, alteration of manual commands or impact physics."
HARD=5301
WARNING_MS=5000
CAUSES=("geometry","actuation_or_flag","nominal_deceleration","feasible")

def reserve_candidate(s,state,out,decisions,weather,flag,policy):
    d=pred.candidate(s,state,out,decisions,weather,flag,policy)
    i=next(i for i,r in enumerate(state) if r[0]==policy[0])
    old=state[i];original=decisions[i][2];rear=d["rear"];dt=s["tick_ms"]
    eligible=rear is not None and rear[0]<=policy[3]+max(0,rear[2]-old[2])
    ceiling=min(120000,old[2]+6*dt) if eligible else original
    speed,detail=pred.select(old[2],ceiling,flag,dt,d["lower_speed_mmps"],d["upper_speed_mmps"],d["desired_speed_mmps"])
    d.update(detail,original_proposed_mmps=original,reserve_eligible=eligible,reserve_ceiling_mmps=ceiling)
    decisions[i][2]=ceiling
    return pred.install(s,state,out,decisions,i,speed,d)

def reserve_oracle(s,state,out,decisions,weather,flag,policy):
    d=pred.oracle(s,state,out,decisions,weather,flag,policy)
    i=next(i for i,r in enumerate(state) if r[0]==policy[0])
    old=state[i];original=decisions[i][2];rear=d["rear"];dt=s["tick_ms"]
    eligible=rear is not None and rear[0]-max(0,rear[2]-old[2])<=policy[3]
    ceiling=min(120000,old[2]+6000*dt//1000) if eligible else original
    low=max(d["nominal_min_speed_mmps"],d["lower_speed_mmps"])
    high=min(ceiling,{"green":120000,"yellow":30000,"safety_car":20000}[flag],d["upper_speed_mmps"])
    feasible=low<=high
    speed=sorted((low,d["desired_speed_mmps"],high))[1] if feasible else max(0,high)
    d.update(admissible_upper_mmps=high,infeasible=not feasible,
        emergency_deceleration=speed<d["nominal_min_speed_mmps"],
        rear_constraint_unmet=speed<d["lower_speed_mmps"],front_constraint_unmet=speed>d["upper_speed_mmps"],
        original_proposed_mmps=original,reserve_eligible=eligible,reserve_ceiling_mmps=ceiling)
    distance=old[3]+(speed*dt+old[4])//1000
    absolute=s["cars"][i]["progress_mm"]+distance
    out[i]=(old[0],absolute%s["track_length_mm"],speed,distance,(speed*dt+old[4])%1000,absolute//s["track_length_mm"],out[i][6])
    decisions[i][2]=ceiling;decisions[i][4]=speed
    return d

def geometry(s,previous,rows,focal):
    """Independent modular scan of actual simultaneous nonfocal advances."""
    length=s["track_length_mm"];dt=s["tick_ms"]
    controls={c["car_id"]:c["control"] for c in s["cars"]}
    old=next(r for r in previous if r[0]==focal)
    low=0;high=120000*dt//1000+1;fronts=[];rears=[]
    for a,b in zip(previous,rows):
        if a[0]==focal:continue
        gap=(a[1]-old[1])%length;advance=b[3]-a[3]
        if gap<=150000:
            high=min(high,gap+advance-HARD)
            if controls[a[0]]=="manual":fronts.append((gap,a[0],a[2],advance))
        elif length-gap<=150000:
            gap=length-gap;low=max(low,advance+HARD-gap)
            if controls[a[0]]=="manual":rears.append((gap,a[0],a[2],advance))
    lower=min(120001,max(0,-((old[4]-1000*low)//dt)))
    upper=max(-1,min(120000,((high+1)*1000-1-old[4])//dt))
    squeeze=None
    if fronts and rears:
        a=min(fronts);b=min(rears)
        span=a[0]+b[0];after=span+a[3]-b[3];closing=b[2]-a[2]
        ttc=max(0,span-2*HARD)*1000//closing if closing>0 else None
        squeeze=dict(front_id=a[1],rear_id=b[1],front_gap_mm=a[0],rear_gap_mm=b[0],
            current_span_mm=span,projected_span_mm=after,required_span_mm=2*HARD,
            deficit_mm=max(0,2*HARD-after),constant_speed_ttc_ms=ttc,
            order_preserving_clearance_infeasible=after<2*HARD)
    return dict(hard_min_advance_mm=low,hard_max_advance_mm=high,
        lower_speed_mmps=lower,upper_speed_mmps=upper,manual_sandwich=squeeze)

def classify(g,proposed,flag,nominal):
    low=g["lower_speed_mmps"];high=g["upper_speed_mmps"]
    cap=min(proposed,{"green":120000,"yellow":30000,"safety_car":20000}[flag],high)
    if low>high:return "geometry"
    if low>cap:return "actuation_or_flag"
    if nominal>cap:return "nominal_deceleration"
    return "feasible"

def diagnose(row,expected):
    s=row["scenario"];cfg=row["config"];cal=cfg["calendar"];focal=cfg["focal_car_id"]
    policy=(focal,*comp.POLICIES["conservative"]);previous=runner.initial(s)
    causes={k:0 for k in CAUSES};trace=[];mismatches=0;pair_ticks=onsets=0
    first_warning=first_conflict=first_contact=None;warning_ticks=squeeze_ticks=0
    for frame in agents.frames(s,events.timeline(s,cal),policy,pred.candidate):
        tick,rows,decisions,hits,state,d=frame;trace.append(reg.digest(frame))
        g=geometry(s,previous,rows,focal);decision=next(v for v in decisions if v[0]==focal)
        old=next(v for v in previous if v[0]==focal)
        nominal=max(0,old[2]-6*s["tick_ms"])
        cause=classify(g,decision[2],state[1],nominal);causes[cause]+=1
        mismatches+=sum(g[k]!=d[k] for k in ("hard_min_advance_mm","hard_max_advance_mm","lower_speed_mmps","upper_speed_mmps"))
        mismatches+=int(d["infeasible"]!=(cause!="feasible"))+int(d["nominal_min_speed_mmps"]!=nominal)
        sq=g["manual_sandwich"];detail=dict(tick_zero_based=tick-1,cause=cause,flag=state[1],**g)
        if sq is not None:
            if sq["constant_speed_ttc_ms"] is not None and sq["constant_speed_ttc_ms"]<=WARNING_MS:
                warning_ticks+=1
                if first_warning is None:first_warning=detail
            if sq["order_preserving_clearance_infeasible"]:
                squeeze_ticks+=1
                if first_conflict is None:first_conflict=detail
        for i,a in enumerate(previous):
            for j in range(i+1,len(previous)):
                b=previous[j]
                if focal not in (a[0],b[0]):continue
                delta=(rows[j][3]-b[3])-(rows[i][3]-a[3])
                t=audit.first_contact(b[1]-a[1],delta,s["track_length_mm"])
                if t is None:continue
                pair_ticks+=1;onsets+=int(t>0)
                if t>0 and first_contact is None:
                    first_contact=dict(detail,pair=[a[0],b[0]],first_fraction=[t.numerator,t.denominator],
                                       actual_speed_mmps=decision[4],proposed_speed_mmps=decision[2])
        previous=rows
    n=expected["checks"]["predictive"]
    return dict(causes=causes,warning_ticks=warning_ticks,manual_squeeze_ticks=squeeze_ticks,
        first_warning=first_warning,first_manual_conflict=first_conflict,first_new_contact=first_contact,
        pair_ticks=pair_ticks,new_focal_contacts=onsets,certificate_mismatches=mismatches,
        trace_mismatches=int(reg.digest(trace)!=expected["traces"]["predictive"]),
        contact_mismatches=int(pair_ticks!=expected["scores"]["predictive"]["focal_pair_ticks"])+
            int(onsets!=n["new_focal_contacts"])+int(sum(causes[k] for k in CAUSES if k!="feasible")!=n["infeasible_ticks"]))

def compare_reserve(row,expected):
    s=row["scenario"];cfg=row["config"];original=reg.digest([s,cfg])
    x=pred.evaluate(s,cfg,reserve_candidate,reserve_oracle);n=x["counts"]
    baseline=expected["scores"]["predictive"]
    scores=dict(distance_mm=x["focal_distance_mm"],focal_pair_ticks=n["focal_pair_ticks"],
                global_onsets=n["new_global_contacts"],final_speed_mmps=x["focal_speed_mmps"])
    return dict(scores=scores,delta_vs_predictive={k:scores[k]-baseline[k] for k in scores},
        counts=n,first_infeasible=x["first_infeasible"],trace_sha256=x["trace_sha256"],
        reference_trace_sha256=x["reference_trace_sha256"],
        tick_mismatches=abs(n["ticks"]-s["ticks"]),
        replay_mismatches=n["replay"]+int(x["trace_sha256"]!=x["reference_trace_sha256"]),
        manual_violations=n["manual"],
        contract_violations=n["invariants"]+n["bounds"]+n["contact_oracle"]+n["unexplained_contacts"]+
            abs(n["events"]-len(cfg["calendar"]["events"]))+int(reg.digest([s,cfg])!=original))

class Profile(mc.Profile):
    MODEL=MODEL
    HYPOTHESIS="Preserve the frozen ensemble, reconcile its adverse contacts and classify exact infeasibility, and compare a bounded rear-threat throttle reserve without promoting it."
    LIMITATIONS=LIMITATIONS
    def __init__(self,s,config):
        super().__init__(s,config)
        self.CRITERIA.update({k:dict(op="eq",threshold=0,unit="count") for k in (
            "robustness_trace_mismatches","robustness_certificate_mismatches","robustness_contact_mismatches",
            "robustness_reserve_contract_violations","robustness_reserve_replay_mismatches",
            "robustness_reserve_tick_mismatches","robustness_reserve_manual_violations")})
        self.CRITERIA["robustness_samples_completed"]=dict(op="eq",threshold=self.configuration["samples"],unit="count")
    def evaluate(self,s):
        obs=super().evaluate(s);rows=obs["ensemble"]["rows"]
        details=[]
        for row,expected in zip(self.manifest,rows):
            details.append(dict(index=row["index"],audit=diagnose(row,expected),reserve=compare_reserve(row,expected)))
        for k in ("trace_mismatches","certificate_mismatches","contact_mismatches"):
            obs["metrics"]["robustness_"+k]=sum(r["audit"][k] for r in details)
        for k in ("contract_violations","replay_mismatches","tick_mismatches","manual_violations"):
            obs["metrics"]["robustness_reserve_"+k]=sum(r["reserve"][k] for r in details)
        obs["metrics"]["robustness_samples_completed"]=len(details)
        obs["robustness"]=dict(rows=details,challenger_promotion="NOT_AUTHORIZED")
        obs["diagnostics"]["robustness"]=dict(samples=len(details),
            causes={k:sum(r["audit"]["causes"][k] for r in details) for k in CAUSES},
            squeeze_samples=[r["index"] for r in details if r["audit"]["manual_squeeze_ticks"]],
            contact_samples=[r["index"] for r in details if r["audit"]["pair_ticks"]],
            contacts=sum(r["audit"]["pair_ticks"] for r in details),
            reserve_contacts=sum(r["reserve"]["scores"]["focal_pair_ticks"] for r in details),
            reserve_deltas={k:sum(r["reserve"]["delta_vs_predictive"][k] for r in details) for k in
                ("distance_mm","focal_pair_ticks","global_onsets","final_speed_mmps")},
            adverse_details=[dict(index=r["index"],**r["audit"]) for r in details if r["audit"]["pair_ticks"]],
            reserve_contact_samples=[r["index"] for r in details if r["reserve"]["scores"]["focal_pair_ticks"]],
            challenger_promotion="NOT_AUTHORIZED")
        return obs

def add_commands(sub):
    for name in ("simulation-robustness","simulation-robustness-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--config",type=Path,required=True)
        if name=="simulation-robustness":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-robustness" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    p=Profile(reg.read_json(source/"scenario.json"),reg.read_json(args.config))
    if args.action=="simulation-robustness":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,p)
    return runner.check(args.registry,args.id,sha,p)
