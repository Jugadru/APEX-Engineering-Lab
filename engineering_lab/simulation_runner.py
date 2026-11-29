"""Deterministic synthetic longitudinal runner; not the sporting engine."""
import platform
from fractions import Fraction
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_builder as builder, experimental as exp

MODEL="integer-longitudinal-v1"
LIMITATIONS="Independent synthetic longitudinal cars; no collisions, race classification, tyre physics, strategy or physical calibration. Seed binds scenario, no random dynamics. No sporting promotion."

def pedals(car,command,weather):
    if car["control"]=="automatic":
        return (500 if weather=="dry" else 350),0
    return (command["throttle_permille"],command["brake_permille"]) if command else (0,0)

def initial(s):
    # id, position, speed, distance travelled, sub-mm remainder, line crossings, manual commands
    return [(c["car_id"],c["progress_mm"],c["speed_mmps"],0,0,0,0) for c in s["cars"]]

def frames(s):
    dt=s["tick_ms"];length=s["track_length_mm"];weather=s["initial_weather"]
    commands={(c["tick"],c["car_id"]):c for c in s["commands"]}
    state=initial(s)
    for tick in range(s["ticks"]):
        out=[]
        for c,row in zip(s["cars"],state):
            ident,pos,speed,distance,rem,crossings,count=row
            cmd=commands.get((tick,ident))
            a,b=pedals(c,cmd,weather)
            num=(6000*a-10000*b)*dt
            dv=(abs(num)//1000000)*(1 if num>=0 else -1)
            speed=max(0,min(120000,speed+dv))
            delta,rem=divmod(speed*dt+rem,1000)
            laps,pos=divmod(pos+delta,length)
            out.append((ident,pos,speed,distance+delta,rem,crossings+laps,count+int(cmd is not None)))
        state=out
        yield tick+1,state

def reference(s):
    # Separate per-car command maps, rational arithmetic and absolute progress.
    by_car={c["car_id"]:{} for c in s["cars"]}
    for cmd in s["commands"]:
        by_car[cmd["car_id"]][cmd["tick"]]=(cmd["throttle_permille"],cmd["brake_permille"])
    state=[[c["speed_mmps"],0,0] for c in s["cars"]] # speed, exact thousandths of mm, count
    for tick in range(s["ticks"]):
        rows=[]
        for i,c in enumerate(s["cars"]):
            speed,travel,count=state[i]
            cmd=by_car[c["car_id"]].get(tick)
            if c["control"]=="manual":
                a,b=cmd if cmd is not None else (0,0)
            else:
                a,b=(500,0) if s["initial_weather"]=="dry" else (350,0)
            change=int(Fraction((6*a-10*b)*s["tick_ms"],1000))
            speed=min(120000,max(0,speed+change))
            travel+=speed*s["tick_ms"];count+=int(cmd is not None)
            state[i]=[speed,travel,count]
            distance=travel//1000
            absolute=c["progress_mm"]+distance
            rows.append((c["car_id"],absolute%s["track_length_mm"],speed,distance,travel%1000,absolute//s["track_length_mm"],count))
        yield tick+1,rows

def violations(s,previous,current,tick):
    n=int(len(current)!=len(s["cars"]))
    dt=s["tick_ms"];length=s["track_length_mm"]
    for c,old,row in zip(s["cars"],previous,current):
        ident,pos,speed,distance,rem,crossings,count=row
        n+=int(not all(type(v) is int for v in row))
        n+=int(ident!=c["car_id"] or not 0<=pos<length or not 0<=speed<=120000 or not 0<=rem<1000)
        n+=int(distance<old[3] or crossings<old[5] or not old[6]<=count<=old[6]+1 or count>tick)
        n+=int(c["progress_mm"]+distance!=crossings*length+pos)
        n+=int((distance-old[3])*1000+rem-old[4]!=speed*dt)
    return n

def evaluate(s):
    from itertools import zip_longest
    s=base.normalize(s);trace=[];ref_trace=[];mismatch=0;bad=0;first=None;executed=0
    prev=initial(s);last=prev
    for left,right in zip_longest(frames(s),reference(s)):
        if left is not None:
            tick,rows=left;executed+=1
            bad+=int(tick!=executed)+violations(s,prev,rows,tick)
            trace.append(reg.digest(left));prev=rows;last=rows
        if right is not None:
            ref_trace.append(reg.digest(right))
        if left!=right:
            mismatch+=1
            if first is None:
                first=dict(tick=executed,candidate=None if left is None else [left[0],[list(r) for r in left[1]]],
                           reference=None if right is None else [right[0],[list(r) for r in right[1]]])
    counts={c["car_id"]:0 for c in s["cars"]}
    for c in s["commands"]:
        counts[c["car_id"]]+=1
    invalid=sum(abs(r[6]-counts[r[0]]) for r in last)
    return dict(metrics=dict(ticks_executed=executed,invalid_commands=invalid,replay_mismatches=mismatch,
                state_invariant_violations=bad),trace=trace,trace_sha256=reg.digest(trace),
                reference_trace_sha256=reg.digest(ref_trace),first_mismatch=first,
                final_state=[dict(zip(("car_id","progress_mm","speed_mmps","distance_mm","remainder","line_crossings","manual_commands"),r)) for r in last],
                elapsed_simulation_ms=executed*s["tick_ms"])

def origin(s,source_id,recipe,sha):
    p=base.plan(s,source_id,sha)
    result=dict(source_id=source_id,source_plan_sha256=reg.validate_plan(p),recipe=None,builder_sha256=None)
    if recipe is not None:
        r=builder.normalize_recipe(recipe)
        reg.require(builder.build(r)[0]==s,"recipe/scenario mismatch")
        result.update(recipe=r,builder_sha256=reg.digest(builder.receipt(r,source_id,sha)))
    return result

def plan(s,o,ident,sha,profile=None):
    reg.experiment_id(ident);reg.require(ident!=o["source_id"],"new experiment ID required")
    p=base.plan(s,ident,sha)
    p["hypothesis"]="Every declared tick executes and agrees exactly with independent rational replay, with legal commands and state invariants."
    p["scope"]="Synthetic "+MODEL+"; scenario_sha256="+reg.digest(s)+"; origin_sha256="+reg.digest(o)
    p["workload"]["environment"]="Python standard library; "+MODEL+"; offline only"
    if profile is not None:
        profile.validate(s)
        p["hypothesis"]=profile.HYPOTHESIS
        p["scope"]="Synthetic "+profile.MODEL+"; scenario_sha256="+reg.digest(s)+"; origin_sha256="+reg.digest(o)
        p["workload"]["environment"]="Python standard library; "+profile.MODEL+"; offline only"
        p["criteria"].update(profile.CRITERIA)
        if hasattr(profile,"configuration"):
            p["scope"]+="; config_sha256="+reg.digest(profile.configuration)
    reg.validate_plan(p)
    return p

def execute(source,source_id,root,ident,sha,profile=None):
    prior=base.check(source,source_id,sha)
    s=reg.read_json(source/"scenario.json")
    has_recipe=(source/"recipe.json").exists();has_receipt=(source/"builder.json").exists()
    reg.require(has_recipe==has_receipt,"partial builder source")
    recipe=None
    if has_recipe:
        builder.check(source,source_id,sha)
        recipe=reg.read_json(source/"recipe.json")
    o=origin(s,source_id,recipe,sha)
    reg.require(prior["plan_sha256"]==o["source_plan_sha256"],"source plan mismatch")
    p=plan(s,o,ident,sha,profile)
    root.mkdir(mode=0o700);(root/"artifacts").mkdir(mode=0o700)
    reg.publish_once(root/"scenario.json",s);reg.publish_once(root/"source.json",o)
    frozen=reg.register_plan(root,p)
    obs=evaluate(s) if profile is None else profile.evaluate(s)
    model=MODEL if profile is None else profile.MODEL
    limitations=LIMITATIONS if profile is None else profile.LIMITATIONS
    artifact=dict(schema=1,model=model,revision=sha,scenario_sha256=reg.digest(s),
                  origin_sha256=reg.digest(o),plan_sha256=frozen["plan_sha256"],
                  environment=platform.python_version()+"; "+platform.system()+" "+platform.machine(),
                  observations=obs,promotion="NOT_AUTHORIZED")
    path=root/"artifacts"/"simulation.json";reg.publish_once(path,artifact)
    metrics=obs["metrics"]
    status="PASS" if all(reg.check(p["criteria"][k],v) for k,v in metrics.items()) else "FAIL"
    result=dict(schema=1,id=ident,plan_sha256=frozen["plan_sha256"],candidate_sha=sha,lab_sha=sha,
        status=status,metrics=metrics,evidence=[dict(file=path.name,sha256=reg.checksum(reg.bounded_bytes(path)))],
        limitations=limitations)
    summary=reg.register_result(root,result)
    return summarize(summary,s,obs,sha,profile)

def summarize(summary,s,obs,sha,profile=None):
    model=MODEL if profile is None else profile.MODEL
    limitations=LIMITATIONS if profile is None else profile.LIMITATIONS
    out=dict(**summary,simulation_status=summary["reported_status"],model=model,revision=sha,
                scenario_sha256=reg.digest(s),cars=len(s["cars"]),ticks_declared=s["ticks"],
                metrics=obs["metrics"],trace_sha256=obs["trace_sha256"],
                reference_trace_sha256=obs["reference_trace_sha256"],
                elapsed_simulation_ms=obs["elapsed_simulation_ms"],limitations=limitations)
    if profile is not None:
        out["diagnostics"]=obs["diagnostics"]
    return out

def check(root,ident,sha,profile=None):
    summary=reg.verify(root,ident)
    s=reg.read_json(root/"scenario.json");reg.require(s==base.normalize(s),"scenario order")
    o=reg.read_json(root/"source.json")
    reg.require(o==origin(s,o["source_id"],o["recipe"],sha),"source binding")
    p=reg.read_json(root/(ident+".plan.json"))
    reg.require(p==plan(s,o,ident,sha,profile),"execution plan binding")
    a=reg.read_json(root/"artifacts"/"simulation.json")
    reg.exact(a,"schema model revision scenario_sha256 origin_sha256 plan_sha256 environment observations promotion")
    reg.require(a["schema"]==1 and a["model"]==(MODEL if profile is None else profile.MODEL) and a["revision"]==sha and a["scenario_sha256"]==reg.digest(s)
                and a["origin_sha256"]==reg.digest(o) and a["plan_sha256"]==summary["plan_sha256"]
                and reg.nonempty(a["environment"]) and a["promotion"]=="NOT_AUTHORIZED","artifact binding")
    r=reg.read_json(root/(ident+".result.json"))
    reg.require(len(r["evidence"])==1 and r["evidence"][0]["file"]=="simulation.json","execution evidence")
    obs=evaluate(s) if profile is None else profile.evaluate(s)
    reg.require(obs==a["observations"] and r["metrics"]==obs["metrics"],"execution replay mismatch")
    return summarize(summary,s,obs,sha,profile)

def add_commands(sub):
    for name in ("simulation-execute","simulation-execution-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True);p.add_argument("--id",required=True)
        if name=="simulation-execute":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    if args.action=="simulation-execute":
        reg.require(not args.source.resolve().is_relative_to(checkout),"source must be outside checkout")
        return execute(args.source,args.source_id,args.registry,args.id,sha)
    return check(args.registry,args.id,sha)
