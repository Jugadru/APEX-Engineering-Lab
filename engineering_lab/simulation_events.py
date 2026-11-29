"""Frozen event calendar over the synthetic multi-agent runner; no sporting race control."""
from pathlib import Path
from . import registry as reg, simulation_foundation as base, simulation_runner as runner, simulation_agents as agents, experimental as exp

MODEL="scheduled-race-events-v1"
LIMITATIONS=agents.LIMITATIONS+" Scripted weather and global automatic speed caps only; no VSC, real Safety Car formation, flags enforcement, dynamic grip or race-control rules."
VALUES={"weather":("dry","wet"),"flag":("green","yellow","safety_car")}
MAX_EVENTS=128

def normalize(calendar,s):
    agents.validate(s)
    reg.exact(calendar,"schema events")
    reg.require(type(calendar["schema"]) is int and calendar["schema"]==1,"event schema")
    rows=calendar["events"]
    reg.require(isinstance(rows,list) and len(rows)<=MAX_EVENTS,"event count")
    keys=set()
    for e in rows:
        reg.exact(e,"tick kind value")
        reg.require(base.integer(e["tick"],0,s["ticks"]-1) and isinstance(e["kind"],str) and e["kind"] in VALUES,"event tick/kind")
        reg.require(e["value"] in VALUES[e["kind"]],"event value")
        key=(e["tick"],e["kind"])
        reg.require(key not in keys,"duplicate event channel/tick")
        keys.add(key)
    rows=sorted((dict(e) for e in rows),key=lambda e:(e["tick"],e["kind"]))
    state={"weather":s["initial_weather"],"flag":"green"}
    for e in rows:
        reg.require(e["value"]!=state[e["kind"]],"redundant transition")
        state[e["kind"]]=e["value"]
    return dict(schema=1,events=rows)

def timeline(s,c):
    """Streaming causal cursor: consume only the current tick."""
    rows=c["events"];i=0;weather=s["initial_weather"];flag="green"
    for tick in range(s["ticks"]):
        applied=[]
        while i<len(rows) and rows[i]["tick"]==tick:
            e=rows[i];i+=1
            if e["kind"]=="weather":weather=e["value"]
            else:flag=e["value"]
            applied.append([e["kind"],e["value"]])
        yield weather,flag,applied

def reference_timeline(s,c):
    """Independent prefix scan, no use of candidate cursor."""
    for tick in range(s["ticks"]):
        states={}
        applied=[]
        for e in c["events"]:
            if e["tick"]<=tick:states[e["kind"]]=e["value"]
            if e["tick"]==tick:applied.append([e["kind"],e["value"]])
        yield states.get("weather",s["initial_weather"]),states.get("flag","green"),applied

class Profile:
    MODEL=MODEL
    HYPOTHESIS="Scripted weather and flags are applied exactly once at their declared tick, with causal simultaneous dynamics, manual control preserved and exact independent replay."
    LIMITATIONS=LIMITATIONS
    CRITERIA=agents.CRITERIA | {k:dict(op="eq",threshold=0,unit="count") for k in
                               ("event_state_mismatches","event_count_mismatches","flag_cap_violations")}
    def __init__(self,s,calendar):
        self.configuration=normalize(calendar,base.normalize(s))
    def validate(self,s):
        reg.require(self.configuration==normalize(self.configuration,s),"event configuration binding")
    def evaluate(self,s):
        s=base.normalize(s);self.validate(s)
        obs=agents.evaluate(s,timeline(s,self.configuration),reference_timeline(s,self.configuration),len(self.configuration["events"]))
        obs["calendar"]=self.configuration
        obs["diagnostics"]["calendar_sha256"]=reg.digest(self.configuration)
        return obs

def add_commands(sub):
    for name in ("simulation-events","simulation-events-check"):
        p=sub.add_parser(name);p.add_argument("--registry",type=Path,required=True)
        p.add_argument("--id",required=True);p.add_argument("--calendar",type=Path,required=True)
        if name=="simulation-events":
            p.add_argument("--source",type=Path,required=True);p.add_argument("--source-id",required=True)

def run(args):
    sha,checkout=exp.revision()
    reg.require(not args.registry.resolve().is_relative_to(checkout),"registry must be outside checkout")
    source=args.source if args.action=="simulation-events" else args.registry
    reg.require(not source.resolve().is_relative_to(checkout),"source must be outside checkout")
    s=reg.read_json(source/"scenario.json")
    profile=Profile(s,reg.read_json(args.calendar))
    if args.action=="simulation-events":
        return runner.execute(source,args.source_id,args.registry,args.id,sha,profile)
    return runner.check(args.registry,args.id,sha,profile)
