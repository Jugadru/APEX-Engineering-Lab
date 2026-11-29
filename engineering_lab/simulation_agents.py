"""Bounded frozen-snapshot following experiment; not physical collision avoidance."""
import sys
from fractions import Fraction
from itertools import combinations, zip_longest
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as run0
from . import racecraft_core as core, racecraft_space as space, racecraft_collision as collision, experimental as exp

MODEL="frozen-longitudinal-following-v1"
HYPOTHESIS="Frozen observations and simultaneous updates match an independent scalar reference, preserve manual actions and respect automatic advance budgets."
LIMITATIONS="Synthetic same-corridor longitudinal following; abrupt automatic speed cap is not physical braking. Manual commands remain unchanged. Contacts are diagnostics, not collision response or safety guarantees; no race classification or sporting promotion."
RADIUS=150000
CLEARANCE=collision.LONG+1
MAX_TICKS=1000
CRITERIA={k:dict(op="eq",threshold=0,unit="count") for k in
          ("observation_mismatches","manual_override_violations","automatic_budget_violations","contact_diagnostic_mismatches")}

def validate(s):
    reg.require(s["ticks"]<=MAX_TICKS,"multi-agent tick budget")

def nearest(snapshot,ident):
    rows=snapshot.observations(ident)
    eligible=[(o["gap_mm"],o["id"]) for o in rows if 0<=o["gap_mm"]<=RADIUS]
    return min(eligible) if eligible else None

def contacts(previous,current,length):
    # Linear swept centres; inclusive conservative clearance from Racecraft.
    pairs=[]
    for (a,u),(b,v) in combinations(zip(previous,current),2):
        x=b[1]-a[1];y=x+(v[3]-b[3])-(u[3]-a[3])
        lo=min(x,y)-collision.LONG;hi=max(x,y)+collision.LONG
        if -((-lo)//length)<=hi//length:
            pairs.append([a[0],b[0]])
    return pairs

def frames(s,timeline=None,policy=None,controller=None):
    state=run0.initial(s);dt=s["tick_ms"];length=s["track_length_mm"]
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    for tick in range(s["ticks"]):
        weather,flag,events=next(timeline) if timeline is not None else (s["initial_weather"],"green",[])
        snap=core.Snapshot.from_rows(tick,length,5000,[core.row(r[0],r[1],0,r[2]) for r in state])
        out=[];decisions=[]
        for c,row in zip(s["cars"],state):
            ident,pos,speed,distance,rem,crossings,count=row
            lead=nearest(snap,ident)
            cmd=commands.get((tick,ident));a,b=run0.pedals(c,cmd,weather)
            focal=policy is not None and ident==policy[0] and c["control"]=="automatic"
            if focal:a=policy[1] if weather=="dry" else policy[2]
            num=(6000*a-10000*b)*dt
            proposed=max(0,min(120000,speed+(abs(num)//1000000)*(1 if num>=0 else -1)))
            speed=proposed;budget=None
            if c["control"]=="automatic":
                speed=min(speed,{"green":120000,"yellow":30000,"safety_car":20000}[flag])
            if c["control"]=="automatic" and lead is not None:
                budget=max(0,lead[0]-(policy[3] if focal else CLEARANCE))
                speed=min(speed,max(0,((budget+1)*1000-1-rem)//dt))
            delta,rest=divmod(speed*dt+rem,1000)
            laps,pos=divmod(pos+delta,length)
            out.append((ident,pos,speed,distance+delta,rest,crossings+laps,count+int(cmd is not None)))
            decisions.append([ident,list(lead) if lead is not None else None,proposed,budget,speed])
        detail=controller(s,state,out,decisions,weather,flag,policy) if controller is not None else None
        frame=(tick+1,out,decisions,contacts(state,out,length))
        frame=frame if timeline is None else frame+([weather,flag,events],)
        yield frame if controller is None else frame+(detail,)
        state=out

def reference(s,timeline=None,policy=None,controller=None):
    # Separate absolute distance accumulation, rational speed update, exhaustive forward-gap scan.
    dt=s["tick_ms"];length=s["track_length_mm"]
    commands={c["car_id"]:{} for c in s["cars"]}
    for cmd in s["commands"]:
        commands[cmd["car_id"]][cmd["tick"]]=(cmd["throttle_permille"],cmd["brake_permille"])
    state=run0.initial(s);travel=[0]*len(state)
    for tick in range(s["ticks"]):
        weather,flag,events=next(timeline) if timeline is not None else (s["initial_weather"],"green",[])
        out=[];decisions=[]
        for i,(c,row) in enumerate(zip(s["cars"],state)):
            ident,pos,speed,_,_,_,count=row
            options=sorted(((v[1]-pos)%length,v[0]) for v in state if v[0]!=ident and (v[1]-pos)%length<=RADIUS)
            lead=options[0] if options else None
            cmd=commands[ident].get(tick)
            a,b=(cmd or (0,0)) if c["control"]=="manual" else ((500,0) if weather=="dry" else (350,0))
            focal=policy is not None and ident==policy[0] and c["control"]=="automatic"
            if focal:a=policy[2] if weather=="wet" else policy[1]
            proposed=min(120000,max(0,speed+int(Fraction((6*a-10*b)*dt,1000))))
            speed=proposed;budget=None
            if c["control"]=="automatic":
                if flag=="yellow":speed=min(speed,30000)
                elif flag=="safety_car":speed=min(speed,20000)
            if c["control"]=="automatic" and lead is not None:
                budget=max(0,lead[0]-(policy[3] if focal else 5301))
                # Binary search greatest legal integer velocity, not the candidate closed form.
                lo,hi=0,speed
                while lo<hi:
                    mid=(lo+hi+1)//2
                    if (travel[i]%1000+mid*dt)//1000<=budget:lo=mid
                    else:hi=mid-1
                speed=lo
            travel[i]+=speed*dt;distance=travel[i]//1000
            absolute=c["progress_mm"]+distance
            out.append((ident,absolute%length,speed,distance,travel[i]%1000,absolute//length,count+int(cmd is not None)))
            decisions.append([ident,list(lead) if lead is not None else None,proposed,budget,speed])
        detail=controller(s,state,out,decisions,weather,flag,policy) if controller is not None else None
        if controller is not None:
            for i,row in enumerate(out):travel[i]=row[3]*1000+row[4]
        hits=[]
        for i,j in combinations(range(len(state)),2):
            start=state[j][1]-state[i][1]
            end=start+out[j][3]-state[j][3]-out[i][3]+state[i][3]
            # All possible images for bounded 120000 mm advances and length >= 1M.
            if any(min(start,end)<=k*length+5300 and max(start,end)>=k*length-5300 for k in (-1,0,1)):
                hits.append([state[i][0],state[j][0]])
        frame=(tick+1,out,decisions,hits)
        frame=frame if timeline is None else frame+([weather,flag,events],)
        yield frame if controller is None else frame+(detail,)
        state=out

def evaluate(s,timeline=None,reference_timeline=None,expected_events=None,policy=None):
    s=base.normalize(s);validate(s)
    prev=run0.initial(s);last=prev;trace=[];reference_trace=[];first=None
    metrics={k:0 for k in ("ticks_executed","invalid_commands","replay_mismatches","state_invariant_violations",*CRITERIA)}
    diagnostics=dict(automatic_limited_steps=0,observed_leader_steps=0,manual_steps=0,
                     initial_contact_pairs=len(contacts(prev,prev,s["track_length_mm"])),
                     swept_contact_pair_ticks=0,new_contact_pair_ticks=0)
    event_mode=expected_events is not None
    if event_mode:
        metrics.update(event_state_mismatches=0,event_count_mismatches=0,flag_cap_violations=0)
        diagnostics.update(events_applied=0,wet_ticks=0,yellow_ticks=0,safety_car_ticks=0,green_ticks=0,flag_limited_steps=0)
    reg.require(policy is None or event_mode,"policy requires event timeline")
    if policy is not None:
        metrics["policy_application_mismatches"]=0
        diagnostics.update(focal_limited_steps=0,focal_speed_drop_mmps=0,focal_pedal_permille_ticks=0,focal_contact_pair_ticks=0)
        candidate=frames(s,timeline,policy);oracle=reference(s,reference_timeline,policy)
    else:
        candidate=frames(s,timeline) if event_mode else frames(s)
        oracle=reference(s,reference_timeline) if event_mode else reference(s)
    for left,right in zip_longest(candidate,oracle):
        if left is not None:
            tick,rows,decisions,hits=left[:4]
            if event_mode:
                weather,flag,events=left[4]
                diagnostics["events_applied"]+=len(events)
                diagnostics["wet_ticks"]+=int(weather=="wet")
                diagnostics[flag+"_ticks"]+=1
            metrics["ticks_executed"]+=1
            metrics["state_invariant_violations"]+=int(tick!=metrics["ticks_executed"])+run0.violations(s,prev,rows,tick)
            initial_hits=contacts(prev,prev,s["track_length_mm"])
            diagnostics["swept_contact_pair_ticks"]+=len(hits)
            if policy is not None:diagnostics["focal_contact_pair_ticks"]+=sum(policy[0] in h for h in hits)
            diagnostics["new_contact_pair_ticks"]+=sum(h not in initial_hits for h in hits)
            for c,old,new,d in zip(s["cars"],prev,rows,decisions):
                ident,lead,proposed,budget,speed=d
                diagnostics["observed_leader_steps"]+=int(lead is not None)
                diagnostics["automatic_limited_steps"]+=int(speed<proposed)
                diagnostics["manual_steps"]+=int(c["control"]=="manual")
                if policy is not None and c["control"]=="automatic":
                    focal=ident==policy[0]
                    pedal=(policy[1] if weather=="dry" else policy[2]) if focal else (500 if weather=="dry" else 350)
                    expected=min(120000,old[2]+6*pedal*s["tick_ms"]//1000)
                    expected_budget=None if lead is None else max(0,lead[0]-(policy[3] if focal else CLEARANCE))
                    metrics["policy_application_mismatches"]+=int(proposed!=expected or budget!=expected_budget)
                    if focal:
                        diagnostics["focal_limited_steps"]+=int(speed<proposed)
                        diagnostics["focal_speed_drop_mmps"]+=max(0,old[2]-new[2])
                        diagnostics["focal_pedal_permille_ticks"]+=pedal
                if event_mode and c["control"]=="automatic":
                    cap={"green":120000,"yellow":30000,"safety_car":20000}[flag]
                    metrics["flag_cap_violations"]+=int(new[2]>cap)
                    diagnostics["flag_limited_steps"]+=int(proposed>cap)
                metrics["manual_override_violations"]+=int(c["control"]=="manual" and (speed!=proposed or budget is not None or new[2]!=proposed))
                metrics["automatic_budget_violations"]+=int(budget is not None and new[3]-old[3]>budget)
            trace.append(reg.digest(left));prev=rows;last=rows
        if right is not None:reference_trace.append(reg.digest(right))
        if left!=right:
            metrics["replay_mismatches"]+=1
            if first is None:first=dict(tick=metrics["ticks_executed"],candidate_sha256=reg.digest(left),reference_sha256=reg.digest(right))
        if left is not None and right is not None:
            metrics["observation_mismatches"]+=int([d[:2] for d in left[2]]!=[d[:2] for d in right[2]])
            metrics["contact_diagnostic_mismatches"]+=int(left[3]!=right[3])
            if event_mode:metrics["event_state_mismatches"]+=int(left[4]!=right[4])
    if event_mode:metrics["event_count_mismatches"]=abs(diagnostics["events_applied"]-expected_events)
    counts={c["car_id"]:0 for c in s["cars"]}
    for c in s["commands"]:counts[c["car_id"]]+=1
    metrics["invalid_commands"]=sum(abs(row[6]-counts[row[0]]) for row in last)
    return dict(metrics=metrics,diagnostics=diagnostics,trace=trace,trace_sha256=reg.digest(trace),
                reference_trace_sha256=reg.digest(reference_trace),first_mismatch=first,
                final_state=[dict(zip(("car_id","progress_mm","speed_mmps","distance_mm","remainder","line_crossings","manual_commands"),r)) for r in last],
                elapsed_simulation_ms=metrics["ticks_executed"]*s["tick_ms"])

def add_commands(sub):
    for name in ("simulation-agents","simulation-agents-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True);p.add_argument("--id",required=True)
        if name=="simulation-agents":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision();profile=sys.modules[__name__]
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    if args.action=="simulation-agents":
        reg.require(not args.source.resolve().is_relative_to(checkout),"source must be outside checkout")
        return run0.execute(args.source,args.source_id,args.registry,args.id,sha,profile)
    return run0.check(args.registry,args.id,sha,profile)
