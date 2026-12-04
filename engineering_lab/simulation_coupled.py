"""Online focal trajectory challenger. Experimental, not sporting physics.

All peers remain centred and use the original longitudinal proposal law; the
focal speed feeds back into the next tick. Constant-speed return prediction,
discrete average-velocity ellipse, periodic straight strip; no real grip,
steering/yaw, track curvature, rival lateral intent or impact response.
"""
from math import isqrt
from . import simulation_lateral as lat, simulation_predictive as pred
from . import simulation_robustness as robust, simulation_competition as comp
from . import simulation_agents as agents, simulation_events as events
from . import simulation_foundation as base, simulation_runner as runner
from . import racecraft_collision as collision, racecraft_core as core
from . import racecraft_space as space, registry as reg
from . import simulation_speed_search as search
from . import simulation_reachability as reach
from . import simulation_lateral_lattice as lattice

PROFILE=lat.maneuver_steps()
LIMITATIONS=__doc__
def envelope(old,previous_step,step,weather,dt=50):
    reg.require(dt==50 and weather in ("dry","wet"),"envelope scope")
    # Synthetic acceleration ellipse: dry 6/10/3, wet 4/6/2.5 m/s².
    lateral=abs(step-previous_step)*400
    a,b,c=(6000,10000,3000) if weather=="dry" else (4000,6000,2500)
    reg.require(lateral<=c,"lateral acceleration")
    def budget(v):
        dv=v*dt//1000
        return isqrt(dv*dv*(c*c-lateral*lateral)//(c*c))
    return max(0,old-budget(b)),min(120000,old+budget(a))

def return_clear(rows,focal,length,horizon_ms=2500):
    # Conservative constant-speed projection: no longitudinal overlap anywhere
    # during the entire return, plus 1 m uncertainty buffer. No future events.
    own=next(r for r in rows if r[0]==focal)
    margin=collision.LONG+1000
    for peer in rows:
        if peer[0]==focal:continue
        start=(peer[1]-own[1])*1000
        end=start+(peer[2]-own[2])*horizon_ms
        lo=min(start,end)-margin*1000
        hi=max(start,end)+margin*1000
        period=length*1000
        if -((-lo)//period)<=hi//period:return False
    return True

class Maneuver:
    def __init__(self,side=1,width=5000,adaptive=False):
        reg.require(type(side) is int and side in (-1,1) and type(width) is int and 1200<=width<=15000,"geometry")
        self.side=side; self.width=width; self.phase="center"
        self.profile=lattice.profile(width) if adaptive else (PROFILE if width>=lat.TARGET+1200 else ())
        self.offset=self.step=self.index=0
        self.starts=self.returns=0
    def advance(self,warning,clear,flag,emergency=False):
        if self.phase=="center" and warning and (flag=="green" or emergency) and self.starts==0 and self.profile:
            self.phase="escape";self.index=0;self.starts+=1
        elif self.phase=="hold" and clear and flag=="green" and not warning:
            self.phase="return";self.index=0;self.returns+=1
        step=0
        if self.phase in ("escape","return"):
            sign=self.side if self.phase=="escape" else -self.side
            step=sign*self.profile[self.index];self.index+=1
            if self.index==len(self.profile):
                self.phase="hold" if self.phase=="escape" else "done"
        self.offset+=step;self.step=step
        return step

def swept(snap,previous,rows,focal,offset,speed,dt,reference=False):
    own=next(r for r in previous if r[0]==focal)
    advance=(speed*dt+own[4])//1000
    endpoint=collision.endpoint(own[1]+advance,offset)
    method=collision.oracle if reference else collision.contact
    result=[]
    for a,b in zip(previous,rows):
        if a[0]==focal:continue
        other=collision.endpoint(a[1]+b[3]-a[3],0)
        hit=method(snap,focal,a[0],endpoint,other)
        if hit["contact"]:result.append([min(focal,a[0]),max(focal,a[0])])
    return result

def stream(s,cfg,reference=False,side=1,width=5000,variant="original"):
    reg.require(variant in ("original","exact","reserve","precaution","yellow_prepare","rear_reach","reach_guard","adaptive_lattice"),"challenger variant")
    focal=cfg["focal_car_id"];dt=s["tick_ms"];length=s["track_length_mm"]
    reg.require(dt==50,"50 ms experiment")
    maneuver=Maneuver(side,width,adaptive=variant=="adaptive_lattice")
    reserve_episode=None
    def control(s,previous,rows,decisions,weather,flag,policy):
        nonlocal reserve_episode
        i=next(i for i,r in enumerate(previous) if r[0]==focal)
        own=previous[i]
        d=(pred.oracle if reference else pred.candidate)(s,previous,rows,decisions,weather,flag,policy)
        legacy=rows[i][2];proposal=decisions[i][2]
        g=robust.geometry(s,previous,rows,focal);sq=g["manual_sandwich"]
        warning=(sq is not None and sq["constant_speed_ttc_ms"] is not None
                 and sq["constant_speed_ttc_ms"]<=robust.WARNING_MS)
        warning=warning or g["lower_speed_mmps"]>g["upper_speed_mmps"]
        rear=search.rear_warning(previous,focal,length) if variant!="original" else False
        warning=warning or rear
        old_offset=maneuver.offset;old_step=maneuver.step
        step=maneuver.advance(warning,return_clear(previous,focal,length),flag,
                              emergency=variant!="original" and (rear or g["lower_speed_mmps"]>g["upper_speed_mmps"]))
        offset=maneuver.offset
        lo,hi=envelope(own[2],old_step,step,weather,dt)
        # In a strip too narrow for the existing full escape, an observed
        # rear threat may warrant earlier bounded acceleration. Preserve
        # the physical envelope and all actual sporting caps.
        narrow_reserve=variant=="rear_reach" and rear and flag=="green" and width<lat.TARGET+1200
        reach_evidence=[]
        if variant in ("reach_guard","adaptive_lattice"):
            narrow=flag=="green" and not maneuver.profile and rear
            if narrow:
                reach_evidence=reach.rear_certificates(previous,focal,length,width,weather)
                # Latch the decision for a continuous observed warning episode.
                # A constant-peer impossibility certificate is not a real-world
                # inevitability claim. Keep the prior pace policy in that case.
                if reserve_episode is None:
                    reserve_episode=bool(reach_evidence) and not any(
                        e["classification"]=="CONTACT_UNAVOIDABLE_IN_PROJECTION" for e in reach_evidence)
                narrow_reserve=reserve_episode
            else:
                reserve_episode=None
        pedal_cap=120000 if (variant in ("reserve","precaution") and rear) or narrow_reserve else proposal
        flag_cap=pred.CAPS[flag]
        if variant=="precaution":flag_cap=min(flag_cap,20000)
        cap=min(pedal_cap,flag_cap)
        pre_crossing_cap=cap
        # Do not initiate an overtake on a non-green flag: keep the end position
        # strictly behind each currently forward nearby rival when attainable.
        if flag!="green":
            for a,b in zip(previous,rows):
                if a[0]==focal:continue
                gap=(a[1]-own[1])%length
                if 0<gap<=agents.RADIUS:
                    advance=gap+b[3]-a[3]-1
                    cap=min(cap,max(0,((advance+1)*1000-1-own[4])//dt))
        upper=min(hi,cap)
        infeasible=lo>upper
        low=upper if infeasible else lo
        # Physical-first challenger: preserve the real cap and its violation
        # in telemetry instead of silently teleporting speed to the cap.
        if variant in ("reach_guard","adaptive_lattice") and infeasible:
            low=upper=lo
        desired=proposal if flag=="green" and min(abs(old_offset),abs(offset))>collision.LAT else legacy
        # REV4 challenger: approach SC speed only during observed yellow.
        # Actual caps and envelope are unchanged; collision minimization
        # outranks this soft pace target. No future calendar access.
        if variant in ("yellow_prepare","rear_reach","reach_guard","adaptive_lattice") and flag=="yellow":
            desired=min(desired,pred.CAPS["safety_car"])
        if narrow_reserve:
            target=search.rear_reach_target(previous,focal,length)
            if target is not None:
                desired=target
        desired=max(low,min(upper,desired))
        snap=core.Snapshot.from_rows(0,length,width,[core.row(r[0],r[1],old_offset if r[0]==focal else 0,r[2]) for r in previous])
        # Bounded speed lattice, including legacy and endpoints. Not a complete
        # search; report collisions even when none of these options is safe.
        choices=sorted({low,upper,desired,max(low,min(upper,legacy)),(low+upper)//2})
        ranked=[]
        for v in choices:
            contacts=swept(snap,previous,rows,focal,offset,v,dt,reference)
            ranked.append((len(contacts),abs(v-desired),v,contacts))
        _,_,speed,contacts=min(ranked)
        predicted_contacts=None
        if variant!="original":
            speed,predicted_contacts=search.choose(previous,rows,focal,old_offset,offset,low,upper,desired,dt,length)
            contacts=swept(snap,previous,rows,focal,offset,speed,dt,reference)
        detail=dict(offset=offset,step=step,phase=maneuver.phase,starts=maneuver.starts,returns=maneuver.returns,
                    previous_step=old_step,low=lo,high=hi,cap=cap,conflict=infeasible,contacts=contacts,
                    warning=warning,legacy_speed=legacy,choices=choices,desired=desired)
        if variant!="original":
            detail.update(rear_warning=rear,flag_cap=flag_cap,pedal_cap=pedal_cap,
                pre_crossing_cap=pre_crossing_cap,search_contacts=predicted_contacts,
                conflict_cause=("flag_or_precaution" if flag_cap<lo else "pedal" if pedal_cap<lo else "order") if infeasible else None)
        if variant in ("reach_guard","adaptive_lattice"):
            detail.update(reach_certificates=reach_evidence, reserve_episode=reserve_episode,
                          physical_first_override=infeasible)
        return pred.install(s,previous,rows,decisions,i,speed,detail)
    run=agents.reference if reference else agents.frames
    timeline=events.reference_timeline if reference else events.timeline
    return run(s,timeline(s,cfg["calendar"]),(focal,*comp.POLICIES["conservative"]),control)

def evaluate(row,side=1,width=5000,variant="original"):
    from itertools import zip_longest
    s=base.normalize(row["scenario"]);cfg=comp.normalize(row["config"],s)
    focal=cfg["focal_car_id"];length=s["track_length_mm"]
    previous=runner.initial(s);offset=0;step=0;trace=[];ref_trace=[];last=previous
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    count=dict(ticks=0,replay=0,invariants=0,manual=0,flag=0,bounds=0,oracle=0,
               envelope_conflicts=0,pair_ticks=0,global_pair_ticks=0,new_focal_contacts=0,
               new_global_contacts=0,changed_speed_ticks=0,non_green_forward_crossings=0)
    first=None;last_d=None;onset=None
    certificates=[];search_errors=0;emergency_starts=0;last_starts=0;last_flag="green"
    if variant in ("reach_guard","adaptive_lattice"):
        count["physical_envelope_violations"]=0
        count["projected_unreachable_ticks"]=0
    for left,right in zip_longest(stream(s,cfg,False,side,width,variant),stream(s,cfg,True,side,width,variant)):
        if right is not None:ref_trace.append(reg.digest(right))
        count["replay"]+=int(left!=right)
        if left is None:continue
        tick,rows,decisions,hits,state,d=left
        trace.append(reg.digest(left));count["ticks"]+=1
        count["invariants"]+=runner.violations(s,previous,rows,tick)
        own=next(r for r in rows if r[0]==focal);old=next(r for r in previous if r[0]==focal)
        count["flag"]+=int(own[2]>pred.CAPS[state[1]] or own[2]>d["cap"])
        lo,hi=envelope(old[2],step,d["step"],state[0])
        count["bounds"]+=int(d["offset"]!=offset+d["step"] or abs(d["offset"])>width-1200
             or abs(d["step"])>lat.STEP or abs(d["step"]-step)>lat.ACCEL
             or (lo,hi)!=(d["low"],d["high"]) or d["conflict"]!=(lo>min(hi,d["cap"]))
             or (not d["conflict"] and not lo<=own[2]<=hi))
        count["envelope_conflicts"]+=int(d["conflict"])
        if variant in ("reach_guard","adaptive_lattice"):
            count["physical_envelope_violations"]+=int(not lo<=own[2]<=hi)
            count["projected_unreachable_ticks"]+=int(any(e["classification"]=="CONTACT_UNAVOIDABLE_IN_PROJECTION" for e in d["reach_certificates"]))
        count["changed_speed_ticks"]+=int(own[2]!=d["legacy_speed"])
        for car,a,b in zip(s["cars"],previous,rows):
            if car["control"]=="manual":
                cmd=commands.get((tick-1,a[0]));p,q=runner.pedals(car,cmd,state[0])
                dv=int((6000*p-10000*q)*50/1000000)
                expected=max(0,min(120000,a[2]+dv))
                count["manual"]+=int(b[2]!=expected or b[6]!=a[6]+int(cmd is not None))
            if state[1]!="green" and a[0]!=focal:
                gap=(a[1]-old[1])%length
                if 0<gap<=agents.RADIUS:
                    count["non_green_forward_crossings"]+=int(own[3]-old[3]>=gap+b[3]-a[3])
        snap=core.Snapshot.from_rows(0,length,width,[core.row(r[0],r[1],offset if r[0]==focal else 0,r[2]) for r in previous])
        observed=swept(snap,previous,rows,focal,d["offset"],own[2],50,True)
        count["oracle"]+=int(observed!=d["contacts"])
        focal_hits={tuple(p) for p in observed}
        current=focal_hits|{tuple(p) for p in hits if focal not in p}
        prior={tuple(p) for p in agents.contacts(previous,previous,length) if focal not in p or abs(offset)<=collision.LAT}
        count["pair_ticks"]+=len(focal_hits);count["global_pair_ticks"]+=len(current)
        count["new_focal_contacts"]+=len(focal_hits-prior);count["new_global_contacts"]+=len(current-prior)
        if focal_hits and first is None:first=tick-1
        if d["conflict"] and onset is None:onset=tick-1
        if variant!="original":
            search_errors+=int(d["search_contacts"]!=len(observed))
            if d["starts"]>last_starts and state[1]!="green":emergency_starts+=1
            if d["conflict"] or focal_hits:
                certificates.append(dict(tick=tick-1,flag=state[1],previous_flag=last_flag,weather=state[0],
                    speed_before=old[2],speed_after=own[2],low=d["low"],high=d["high"],cap=d["cap"],
                    cause=d["conflict_cause"],contacts=observed,offset=d["offset"],rear_warning=d["rear_warning"]))
        last_starts=d["starts"];last_flag=state[1]
        offset=d["offset"];step=d["step"];previous=rows;last=rows;last_d=d
    if variant!="original":count["search_mismatches"]=search_errors
    result=dict(metrics=count,trace_sha256=reg.digest(trace),reference_sha256=reg.digest(ref_trace),
                distance_mm=next(r[3] for r in last if r[0]==focal),first_contact=first,
                first_envelope_conflict=onset,final_offset_mm=offset,phase=last_d["phase"],
                starts=last_d["starts"],returns=last_d["returns"],promotion="NOT_AUTHORIZED")
    if variant!="original":result.update(variant=variant,certificates=certificates,emergency_starts=emergency_starts)
    return result
