"""Bounded offline scenario contract. Freezes plans; does not simulate."""
from pathlib import Path
from . import registry as reg, experimental as exp

SOURCES=["REF-105","REF-106","IDEA-033","IDEA-041"]
MAX_TICKS=10000
MAX_DURATION_MS=600000
LIMITATIONS="Scenario and plan contract only; no simulated ticks, physics, race results, FPS or sporting authorization."

def integer(v,lo,hi):
    return type(v) is int and lo<=v<=hi

def normalize(s):
    reg.exact(s,"schema scenario_id rules seed tick_ms ticks track_length_mm initial_weather cars commands")
    reg.require(type(s["schema"]) is int and s["schema"]==1,"schema")
    reg.require(reg.match(s["scenario_id"],r"SCN-[A-Z0-9-]{1,48}") and s["rules"]=="2012-research-v1","scenario identity/rules")
    reg.require(integer(s["seed"],0,2**32-1) and integer(s["tick_ms"],1,1000)
                and integer(s["ticks"],1,MAX_TICKS) and s["ticks"]*s["tick_ms"]<=MAX_DURATION_MS,"bounded workload")
    length=s["track_length_mm"]
    reg.require(integer(length,1000000,10000000) and s["initial_weather"] in ("dry","wet"),"track/weather")
    cars=s["cars"];commands=s["commands"]
    reg.require(isinstance(cars,list) and 1<=len(cars)<=24,"roster")
    seen={}
    for c in cars:
        reg.exact(c,"car_id team_id progress_mm speed_mmps control")
        ident=c["car_id"]
        reg.require(integer(ident,1,99) and ident not in seen and reg.match(c["team_id"],r"[A-Z0-9-]{1,24}"),"car identity")
        reg.require(integer(c["progress_mm"],0,length-1) and integer(c["speed_mmps"],0,120000)
                    and c["control"] in ("manual","automatic"),"initial car state")
        seen[ident]=c["control"]
    reg.require(isinstance(commands,list) and len(commands)<=min(4096,s["ticks"]*len(cars)),"command count")
    keys=set()
    for c in commands:
        reg.exact(c,"tick car_id throttle_permille brake_permille")
        t,i=c["tick"],c["car_id"]
        reg.require(integer(t,0,s["ticks"]-1) and integer(i,1,99) and seen.get(i)=="manual","command target/tick")
        reg.require((t,i) not in keys,"duplicate tick/car command")
        keys.add((t,i))
        a,b=c["throttle_permille"],c["brake_permille"]
        reg.require(integer(a,0,1000) and integer(b,0,1000) and not(a and b),"pedal command domain")
    out=dict(s,cars=[dict(c) for c in sorted(cars,key=lambda c:c["car_id"])],
             commands=[dict(c) for c in sorted(commands,key=lambda c:(c["tick"],c["car_id"]))])
    reg.require(len(reg.canonical(out))+1<=reg.LIMIT,"scenario bytes")
    return out

def plan(s,ident,sha):
    s=normalize(s)
    reg.experiment_id(ident);reg.require(reg.sha40(sha),"revision")
    return dict(schema=1,id=ident,peer="foundation",
        hypothesis="A future bounded runner can execute every declared tick and preserve deterministic replay and state invariants.",
        scope="Unexecuted offline research scenario; scenario_sha256="+reg.digest(s),
        sources=list(SOURCES),repository=exp.REPO,candidate_sha=sha,lab_sha=sha,baseline_sha=sha,kind="simulation",
        workload=dict(environment="Python standard library; offline scenario contract v1; runner not implemented",
            scenario=s["scenario_id"],seed=s["seed"],ticks=s["ticks"],command_hash=reg.digest(s["commands"]),authorization="offline_only"),
        criteria={k:dict(op="eq",threshold=t,unit="count") for k,t in (
            ("ticks_executed",s["ticks"]),("invalid_commands",0),("replay_mismatches",0),("state_invariant_violations",0))})

def freeze(root,s,ident,sha):
    s=normalize(s);p=plan(s,ident,sha);reg.validate_plan(p)
    root.mkdir(mode=0o700)
    reg.publish_once(root/"scenario.json",s)
    reg.register_plan(root,p)
    return check(root,ident,sha)

def check(root,ident,sha):
    reg.valid_root(root);reg.experiment_id(ident)
    s=reg.read_json(root/"scenario.json")
    reg.require(s==normalize(s),"noncanonical scenario ordering")
    p=reg.read_json(root/(ident+".plan.json"))
    reg.require(p==plan(s,ident,sha),"scenario/plan/revision mismatch")
    ph=reg.validate_plan(p)
    reg.require(not (root/(ident+".result.json")).exists(),"foundation cannot validate executed results")
    return dict(reported_status="PASS",simulation_status="NOT_RUN",origin="SYNTHETIC_SCENARIO_CONTRACT",
                revision=sha,id=ident,scenario_sha256=reg.digest(s),plan_sha256=ph,
                command_sha256=p["workload"]["command_hash"],cars=len(s["cars"]),ticks_declared=s["ticks"],
                commands=len(s["commands"]),ticks_executed=0,promotion="NOT_AUTHORIZED",limitations=LIMITATIONS)

def add_commands(sub):
    for name in ("simulation-freeze","simulation-check"):
        p=sub.add_parser(name)
        p.add_argument("--registry",required=True,type=Path)
        p.add_argument("--id",required=True)
        if name=="simulation-freeze":
            p.add_argument("--scenario",required=True,type=Path)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    if args.action=="simulation-freeze":
        return freeze(args.registry,reg.read_json(args.scenario),args.id,sha)
    return check(args.registry,args.id,sha)
