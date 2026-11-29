"""Contact audit of existing paired policies; no movement changes or collision response."""
from fractions import Fraction
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as runner
from . import simulation_agents as agents, simulation_events as events, simulation_competition as competition
from . import racecraft_collision as collision, experimental as exp

MODEL="paired-pace-contact-audit-v1"
LIMIT=collision.LONG
LIMITATIONS=competition.LIMITATIONS+" Contact onset and rear constraint diagnostics are geometric only; infeasibility is relative to current proposed motion and policy caps, not a proof about physical braking or alternative controls."

def first_contact(start,delta,length):
    """Boundary-time oracle for periodic linear centre trajectories.
    Foundation length >= 1M and per-tick travel <=120000 mm ensure these three images suffice.
    """
    times={Fraction(0),Fraction(1)}
    if delta:
        for image in (-length,0,length):
            for edge in (-LIMIT,LIMIT):
                t=Fraction(image+edge-start,delta)
                if 0<=t<=1:times.add(t)
    for t in sorted(times):
        gap=(start+delta*t)%length
        if min(gap,length-gap)<=LIMIT:return t
    return None

def maximum_advance(old,decision,flag,dt):
    cap={"green":120000,"yellow":30000,"safety_car":20000}[flag]
    upper=(min(decision[2],cap)*dt+old[4])//1000
    return upper if decision[3] is None else min(upper,decision[3])

def audit_policy(s,config,name,expected):
    focal=config["focal_car_id"];calendar=config["calendar"];length=s["track_length_mm"];dt=s["tick_ms"]
    cars={c["car_id"]:c for c in s["cars"]}
    old={r[0]:r for r in runner.initial(s)}
    policy=(focal,*competition.POLICIES[name]);trace=[]
    pairs={};mismatch=0;bound_errors=0
    for frame in agents.frames(s,events.timeline(s,calendar),policy):
        tick,rows,decisions,hits,state=frame
        trace.append(reg.digest(frame));new={r[0]:r for r in rows}
        d=next(d for d in decisions if d[0]==focal)
        focal_delta=new[focal][3]-old[focal][3]
        upper=maximum_advance(old[focal],d,state[1],dt)
        # The existing policy picks the greatest admissible integer velocity.
        # Distance budgets are integer mm; quantisation may make upper unattainable.
        cap={"green":120000,"yellow":30000,"safety_car":20000}[state[1]]
        speed_upper=min(d[2],cap)
        if d[3] is not None:speed_upper=min(speed_upper,max(0,((d[3]+1)*1000-1-old[focal][4])//dt))
        exact_max=(speed_upper*dt+old[focal][4])//1000
        bound_errors+=int(focal_delta!=exact_max or exact_max>upper)
        found=[]
        for rival in sorted(cars):
            if rival==focal:continue
            rival_delta=new[rival][3]-old[rival][3]
            start=old[focal][1]-old[rival][1]
            t=first_contact(start,focal_delta-rival_delta,length)
            if t is None:continue
            pair=sorted((focal,rival));found.append(pair)
            entry=pairs.setdefault(rival,dict(pair=pair,rival_control=cars[rival]["control"],
                        pair_ticks=0,new_pair_ticks=0,initial_overlap_ticks=0,
                        rear_manual_infeasible_onsets=0,first_contact=None,first_onset=None))
            entry["pair_ticks"]+=1
            gap=start%length
            # Only an initially separated rear manual rival can give this certificate.
            rear_manual=t>0 and LIMIT<gap<length//2 and cars[rival]["control"]=="manual"
            required=max(0,rival_delta+LIMIT+1-gap) if rear_manual else None
            infeasible=rear_manual and required>exact_max
            detail=dict(tick_zero_based=tick-1,first_fraction=[t.numerator,t.denominator],
                        signed_start_gap_mm=gap if 2*gap<length else gap-length,
                        focal_advance_mm=focal_delta,rival_advance_mm=rival_delta,
                        focal_speed_before_mmps=old[focal][2],focal_speed_after_mmps=new[focal][2],
                        rival_speed_before_mmps=old[rival][2],rival_speed_after_mmps=new[rival][2],
                        front_budget_mm=d[3],max_admissible_advance_mm=exact_max,
                        rear_manual_required_advance_mm=required,
                        rear_manual_infeasible=bool(infeasible))
            if entry["first_contact"] is None:entry["first_contact"]=detail
            if t==0:entry["initial_overlap_ticks"]+=1
            else:
                entry["new_pair_ticks"]+=1
                if entry["first_onset"] is None:entry["first_onset"]=detail
                entry["rear_manual_infeasible_onsets"]+=int(infeasible)
        mismatch+=int(sorted(found)!=sorted(h for h in hits if focal in h))
        old=new
    rows=[pairs[k] for k in sorted(pairs)]
    total=sum(p["pair_ticks"] for p in rows)
    onsets=sum(p["new_pair_ticks"] for p in rows)
    overlap=sum(p["initial_overlap_ticks"] for p in rows)
    return dict(pair_ticks=total,new_pair_ticks=onsets,initial_overlap_ticks=overlap,
                rear_manual_infeasible_onsets=sum(p["rear_manual_infeasible_onsets"] for p in rows),
                pairs=rows,contact_oracle_mismatches=mismatch,
                advance_bound_mismatches=bound_errors,
                trace_mismatches=int(trace!=expected["trace"]),
                count_mismatches=int(total!=expected["diagnostics"]["focal_contact_pair_ticks"])+int(total!=onsets+overlap))

class Profile(competition.Profile):
    MODEL=MODEL
    HYPOTHESIS="Preserve every paired-policy trace and reconcile focal contact counts and exact contact onsets with an independent boundary oracle and explicit rear-manual advance feasibility."
    LIMITATIONS=LIMITATIONS
    CRITERIA=competition.Profile.CRITERIA | {k:dict(op="eq",threshold=0,unit="count") for k in
        ("contact_oracle_mismatches","advance_bound_mismatches","contact_trace_mismatches","contact_count_mismatches")}
    def evaluate(self,s):
        s=base.normalize(s)
        obs=super().evaluate(s)
        audit={n:audit_policy(s,self.configuration,n,obs["policy_results"][n]) for n in competition.POLICIES}
        for metric,key in (("contact_oracle_mismatches","contact_oracle_mismatches"),
                           ("advance_bound_mismatches","advance_bound_mismatches"),
                           ("contact_trace_mismatches","trace_mismatches"),
                           ("contact_count_mismatches","count_mismatches")):
            obs["metrics"][metric]=sum(v[key] for v in audit.values())
        obs["diagnostics"]["contact_audit"]=audit
        obs["diagnostics"]["physical_safety_status"]="NOT_ESTABLISHED"
        return obs

def add_commands(sub):
    for name in ("simulation-contact-audit","simulation-contact-audit-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--config",type=Path,required=True)
        if name=="simulation-contact-audit":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-contact-audit" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    p=Profile(reg.read_json(source/"scenario.json"),reg.read_json(args.config))
    if args.action=="simulation-contact-audit":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,p)
    return runner.check(args.registry,args.id,sha,p)
