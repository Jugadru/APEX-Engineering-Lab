"""Predictive focal-car longitudinal controller, with explicit infeasibility.

Current-tick simultaneous proposals are centrally observable; no future event access.
Soft following target and hard geometric clearance are separate. Not physical safety.
"""
from itertools import zip_longest
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as runner
from . import simulation_agents as agents, simulation_events as events
from . import simulation_competition as competition, simulation_contact_audit as audit
from . import racecraft_core as core, experimental as exp

MODEL="predictive-focal-longitudinal-v1"
LIMITATIONS=audit.LIMITATIONS+" Centralized one-tick proposals and one-second constant-speed lookahead; focal conservative policy only. Soft desired margin, integer geometric hard separation, nominal deceleration 6000 mm/s² with explicit emergency override. No lateral avoidance, impact response, physical calibration or guarantee for infeasible/overlapping states."
HARD=5301
BRAKE=6000
CAPS={"green":120000,"yellow":30000,"safety_car":20000}

def ceildiv(a,b):return -((-a)//b)

def ttc(gap,closing):
    return max(0,gap-HARD)*1000//closing if closing>0 else None

def target(old,front,rear,soft,proposed):
    desired=proposed
    if front is not None:
        gap,ident,v=front
        desired=min(desired,v+gap-soft)
    if rear is not None:
        gap,ident,v=rear
        if gap<=soft+max(0,v-old):
            desired=max(desired,v)
    return max(0,desired)

def select(old,proposed,flag,dt,lower,upper,desired):
    nominal=max(0,old-BRAKE*dt//1000)
    hi=min(proposed,CAPS[flag],upper)
    lo=max(nominal,lower)
    feasible=lo<=hi
    speed=max(0,min(hi,max(lo,desired))) if feasible else max(0,hi)
    return speed,dict(lower_speed_mmps=lower,upper_speed_mmps=upper,nominal_min_speed_mmps=nominal,
                      admissible_upper_mmps=hi,desired_speed_mmps=desired,
                      infeasible=not feasible,emergency_deceleration=speed<nominal,
                      rear_constraint_unmet=speed<lower,front_constraint_unmet=speed>upper)

def install(s,state,out,decisions,i,speed,detail):
    old=state[i];r=out[i];dt=s["tick_ms"]
    advance,rem=divmod(speed*dt+old[4],1000)
    laps,pos=divmod(old[1]+advance,s["track_length_mm"])
    out[i]=(old[0],pos,speed,old[3]+advance,rem,old[5]+laps,r[6])
    decisions[i][4]=speed
    return detail

def candidate(s,state,out,decisions,weather,flag,policy):
    focal,_,_,soft=policy;i=next(i for i,r in enumerate(state) if r[0]==focal)
    old=state[i];dt=s["tick_ms"];length=s["track_length_mm"]
    snap=core.Snapshot.from_rows(0,length,5000,[core.row(r[0],r[1],0,r[2]) for r in state])
    peers={r[0]:(r,n) for r,n in zip(state,out)}
    fronts=[];rears=[];minimum=0;maximum=120000*dt//1000+1
    for o in snap.observations(focal):
        gap=o["gap_mm"];r,n=peers[o["id"]];advance=n[3]-r[3]
        if 0<=gap<=agents.RADIUS:
            fronts.append((gap,r[0],r[2]));maximum=min(maximum,gap+advance-HARD)
        elif -agents.RADIUS<=gap<0:
            rears.append((-gap,r[0],r[2]));minimum=max(minimum,advance+HARD+gap)
    front=min(fronts) if fronts else None;rear=min(rears) if rears else None
    lower=min(120001,max(0,ceildiv(minimum*1000-old[4],dt)))
    upper=max(-1,min(120000,((maximum+1)*1000-1-old[4])//dt))
    proposed=decisions[i][2]
    desired=target(old[2],front,rear,soft,proposed)
    speed,detail=select(old[2],proposed,flag,dt,lower,upper,desired)
    detail.update(front=list(front) if front else None,rear=list(rear) if rear else None,
                  front_ttc_ms=ttc(front[0],old[2]-front[2]) if front else None,
                  rear_ttc_ms=ttc(rear[0],rear[2]-old[2]) if rear else None,
                  hard_min_advance_mm=minimum,hard_max_advance_mm=maximum)
    return install(s,state,out,decisions,i,speed,detail)

def oracle(s,state,out,decisions,weather,flag,policy):
    # Independently scan periodic gaps and binary-search legal integer velocities.
    focal,_,_,soft=policy;i=next(i for i,r in enumerate(state) if r[0]==focal)
    old=state[i];dt=s["tick_ms"];length=s["track_length_mm"]
    ahead=[];behind=[];lo_mm=0;hi_mm=120000*dt//1000+1
    for j,r in enumerate(state):
        if j==i:continue
        d=(r[1]-old[1])%length
        motion=out[j][3]-r[3]
        if d<=150000:
            ahead.append((d,r[0],r[2]));hi_mm=min(hi_mm,d+motion-5301)
        elif length-d<=150000:
            behind.append((length-d,r[0],r[2]));lo_mm=max(lo_mm,motion+5301-(length-d))
    front=sorted(ahead)[0] if ahead else None;rear=sorted(behind)[0] if behind else None
    def travel(v):return (v*dt+old[4])//1000
    lo,hi=0,120001
    while lo<hi:
        mid=(lo+hi)//2
        if travel(mid)>=lo_mm:hi=mid
        else:lo=mid+1
    lower=lo
    lo,hi=-1,120000
    while lo<hi:
        mid=(lo+hi+1)//2
        if travel(mid)<=hi_mm:lo=mid
        else:hi=mid-1
    upper=lo
    proposed=decisions[i][2]
    desired=proposed
    if front:desired=min(desired,front[2]+front[0]-soft)
    if rear and rear[0]-max(0,rear[2]-old[2])<=soft:desired=max(desired,rear[2])
    desired=max(0,desired)
    nominal=max(0,old[2]-6*dt)
    hi=min(proposed,{"green":120000,"yellow":30000,"safety_car":20000}[flag],upper)
    lo=max(lower,nominal)
    feasible=lo<=hi
    speed=max(0,hi) if not feasible else sorted((lo,desired,hi))[1]
    def time(gap,closing):return (1000*max(0,gap-5301))//closing if closing>0 else None
    detail=dict(lower_speed_mmps=lower,upper_speed_mmps=upper,nominal_min_speed_mmps=nominal,
                admissible_upper_mmps=hi,desired_speed_mmps=desired,infeasible=not feasible,
                emergency_deceleration=speed<nominal,rear_constraint_unmet=speed<lower,
                front_constraint_unmet=speed>upper,
                front=list(front) if front else None,rear=list(rear) if rear else None,
                front_ttc_ms=time(front[0],old[2]-front[2]) if front else None,
                rear_ttc_ms=time(rear[0],rear[2]-old[2]) if rear else None,
                hard_min_advance_mm=lo_mm,hard_max_advance_mm=hi_mm)
    absolute=s["cars"][i]["progress_mm"]+old[3]+travel(speed)
    out[i]=(focal,absolute%length,speed,old[3]+travel(speed),(speed*dt+old[4])%1000,absolute//length,out[i][6])
    decisions[i][4]=speed
    return detail

def evaluate(s,config,controller=None,reference_controller=None):
    s=base.normalize(s);config=competition.normalize(config,s)
    focal=config["focal_car_id"];c=config["calendar"];policy=(focal,*competition.POLICIES["conservative"])
    reg.require((controller is None)==(reference_controller is None),"paired controllers required")
    stream=agents.frames(s,events.timeline(s,c),policy,candidate if controller is None else controller)
    reference=agents.reference(s,events.reference_timeline(s,c),policy,oracle if reference_controller is None else reference_controller)
    previous=runner.initial(s);trace=[];ref=[];first=None;last=previous
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    count=dict(ticks=0,replay=0,invariants=0,manual=0,bounds=0,contact_oracle=0,events=0,
               new_focal_contacts=0,new_global_contacts=0,focal_pair_ticks=0,infeasible_ticks=0,
               emergency_ticks=0,rear_ttc_ticks=0,front_ttc_ticks=0,unexplained_contacts=0)
    first_infeasible=None
    for left,right in zip_longest(stream,reference):
        if right is not None:ref.append(reg.digest(right))
        if left!=right:
            count["replay"]+=1
            if first is None:first=dict(tick=count["ticks"],candidate_sha256=reg.digest(left),reference_sha256=reg.digest(right))
        if left is None:continue
        tick,rows,decisions,hits,state,d=left
        trace.append(reg.digest(left));count["ticks"]+=1;count["events"]+=len(state[2])
        count["invariants"]+=int(tick!=count["ticks"])+runner.violations(s,previous,rows,tick)
        initial=agents.contacts(previous,previous,s["track_length_mm"])
        new=[h for h in hits if h not in initial]
        count["new_global_contacts"]+=len(new)
        n=sum(focal in h for h in new);count["new_focal_contacts"]+=n
        count["focal_pair_ticks"]+=sum(focal in h for h in hits)
        count["unexplained_contacts"]+=n if not d["infeasible"] else 0
        count["infeasible_ticks"]+=int(d["infeasible"]);count["emergency_ticks"]+=int(d["emergency_deceleration"])
        count["rear_ttc_ticks"]+=int(d["rear_ttc_ms"] is not None);count["front_ttc_ticks"]+=int(d["front_ttc_ms"] is not None)
        if d["infeasible"] and first_infeasible is None:first_infeasible=dict(tick_zero_based=tick-1,**d)
        for i,(car,old,row,decision) in enumerate(zip(s["cars"],previous,rows,decisions)):
            if car["control"]=="manual":
                cmd=commands.get((tick-1,car["car_id"]))
                a,b=runner.pedals(car,cmd,state[0]);num=(6000*a-10000*b)*s["tick_ms"]
                expected=max(0,min(120000,old[2]+(abs(num)//1000000)*(1 if num>=0 else -1)))
                count["manual"]+=int(row[2]!=expected or row[6]!=old[6]+int(cmd is not None))
            else:
                count["bounds"]+=int(row[2]>CAPS[state[1]] or row[2]>decision[2])
                if car["car_id"]==focal:
                    advance=row[3]-old[3]
                    if not d["infeasible"]:
                        count["bounds"]+=int(not d["hard_min_advance_mm"]<=advance<=d["hard_max_advance_mm"] or row[2]<d["nominal_min_speed_mmps"])
                    count["bounds"]+=int(d["emergency_deceleration"]!=(row[2]<d["nominal_min_speed_mmps"]))
                elif decision[3] is not None:count["bounds"]+=int(row[3]-old[3]>decision[3])
        # Independent swept boundary oracle for each pair, including endpoints and wrap.
        found=[]
        for i,a in enumerate(previous):
            for j in range(i+1,len(previous)):
                b=previous[j];delta=(rows[j][3]-b[3])-(rows[i][3]-a[3])
                if audit.first_contact(b[1]-a[1],delta,s["track_length_mm"]) is not None:found.append([a[0],b[0]])
        count["contact_oracle"]+=int(found!=hits)
        previous=rows;last=rows
    v=next(r for r in last if r[0]==focal)
    return dict(counts=count,trace=trace,reference_trace=ref,trace_sha256=reg.digest(trace),
                reference_trace_sha256=reg.digest(ref),first_mismatch=first,first_infeasible=first_infeasible,
                focal_distance_mm=v[3],focal_speed_mmps=v[2])

class Profile(audit.Profile):
    MODEL=MODEL
    HYPOTHESIS="Predictive focal conservative control preserves legacy evidence, avoids new focal contacts in tested scenarios without increasing global contact onsets, and reproduces bounded simultaneous decisions."
    LIMITATIONS=LIMITATIONS
    CRITERIA=audit.Profile.CRITERIA | {k:dict(op="eq",threshold=0,unit="count") for k in (
        "predictive_tick_mismatches","predictive_replay_mismatches","predictive_invariant_violations",
        "predictive_manual_violations","predictive_bound_violations","predictive_contact_oracle_mismatches",
        "predictive_event_count_mismatches","predictive_new_focal_contacts","predictive_global_contact_regression",
        "predictive_unexplained_contacts")}
    def evaluate(self,s):
        s=base.normalize(s);obs=super().evaluate(s)
        p=evaluate(s,self.configuration);n=p["counts"]
        baseline=obs["policy_results"]["conservative"]["diagnostics"]
        obs["metrics"].update(predictive_tick_mismatches=abs(n["ticks"]-s["ticks"]),
            predictive_replay_mismatches=n["replay"],predictive_invariant_violations=n["invariants"],
            predictive_manual_violations=n["manual"],predictive_bound_violations=n["bounds"],
            predictive_contact_oracle_mismatches=n["contact_oracle"],
            predictive_event_count_mismatches=abs(n["events"]-len(self.configuration["calendar"]["events"])),
            predictive_new_focal_contacts=n["new_focal_contacts"],
            predictive_global_contact_regression=max(0,n["new_global_contacts"]-baseline["new_contact_pair_ticks"]),
            predictive_unexplained_contacts=n["unexplained_contacts"])
        obs["predictive_result"]=p
        obs["diagnostics"]["predictive"]=dict(**n,distance_mm=p["focal_distance_mm"],
            speed_mmps=p["focal_speed_mmps"],first_infeasible=p["first_infeasible"],
            trace_sha256=p["trace_sha256"],reference_trace_sha256=p["reference_trace_sha256"],
            baseline_focal_contacts=baseline["focal_contact_pair_ticks"],baseline_global_onsets=baseline["new_contact_pair_ticks"])
        return obs

def add_commands(sub):
    for name in ("simulation-predictive","simulation-predictive-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--config",type=Path,required=True)
        if name=="simulation-predictive":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-predictive" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    p=Profile(reg.read_json(source/"scenario.json"),reg.read_json(args.config))
    if args.action=="simulation-predictive":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,p)
    return runner.check(args.registry,args.id,sha,p)
