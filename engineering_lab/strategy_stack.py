"""Two-driver shared-box strategy; synthetic timing, not a physical pit lane."""
from dataclasses import dataclass
from itertools import product
import random
from . import registry as reg, strategy_window as window, strategy_duel as duel, strategy_tyre as tyre, strategy_research as base

SERVICE_MS=3000
H=window.H

@dataclass(frozen=True)
class Team:
    drivers:tuple
    service:tuple=(SERVICE_MS,SERVICE_MS)
    priority:int=0
    priority_weight:int=1

def validate(s):
    reg.require(isinstance(s,Team) and type(s.drivers) is tuple and len(s.drivers)==2,"team")
    plans=tuple(window.plans(d) for d in s.drivers)
    reg.require(s.drivers[0].prefix==s.drivers[1].prefix,"shared weather observation")
    reg.require(type(s.service) is tuple and len(s.service)==2 and
                all(type(x) is int and 1000<=x<=6000 for x in s.service),"service durations")
    reg.require(type(s.priority) is int and s.priority in (0,1) and
                type(s.priority_weight) is int and s.priority_weight in (1,2),"priority")
    return plans

def legal(plan,choices):
    return type(plan) is tuple and len(plan)==2 and (plan==window.NONE or
            (type(plan[0]) is int and isinstance(plan[1],str))) and plan in choices

def weather_paths(s):
    # Marginalize the irrelevant rival forecast; preserve exact integer weights.
    rows={}
    for path,_,w in window.forecasts(s.drivers[0]):
        rows[path]=rows.get(path,0)+w
    return tuple(rows.items())

def clean(d,p,path):
    """Absolute box arrival on a common clock and finish before queuing.
    Common pit entry transit is omitted from both arrival clocks; service
    is already included in the fixed pit loss and must not be added twice.
    """
    clock=d.duel_state.gap_ms;age=d.duel_state.own_age;compound=d.compound
    arrival=None
    for lap,wet in enumerate(path):
        if lap==p[0]:
            arrival=clock;clock+=base.PIT_MS;age=0;compound=p[1]
        clock+=tyre.lap_cost(compound,age,wet);age+=1
    return arrival,clock

def queue(arrivals,service,priority):
    reg.require(type(arrivals) is tuple and len(arrivals)==2 and
                all(x is None or type(x) is int for x in arrivals),"arrival times")
    reg.require(type(service) is tuple and len(service)==2 and
                all(type(x) is int and 1000<=x<=6000 for x in service),"service")
    reg.require(type(priority) is int and priority in (0,1),"priority")
    order=sorted((i for i in range(2) if arrivals[i] is not None),
                 key=lambda i:(arrivals[i],i!=priority))
    free=None;waits=[0,0];events=[]
    for i in order:
        start=arrivals[i] if free is None else max(arrivals[i],free)
        waits[i]=start-arrivals[i];free=start+service[i]
        events.append(dict(driver=i,arrival=arrivals[i],start=start,end=free,wait=waits[i]))
    return tuple(waits),events

def reference_queue(arrivals,service,priority):
    if None in arrivals:
        return (0,0)
    first=priority if arrivals[0]==arrivals[1] else int(arrivals[1]<arrivals[0])
    second=1-first
    waits=[0,0];waits[second]=max(0,service[first]-(arrivals[second]-arrivals[first]))
    return tuple(waits)

def result(s,plans,path):
    choices=validate(s)
    reg.require(type(plans) is tuple and len(plans)==2 and all(legal(p,c) for p,c in zip(plans,choices)),"legal team plans")
    reg.require(type(path) is tuple and len(path)==H and all(type(x) is bool for x in path)
                and path[0]==s.drivers[0].prefix[-1],"weather")
    return combine(s,plans,tuple(clean(d,p,path) for d,p in zip(s.drivers,plans)))

def combine(s,plans,rows):
    arrivals=tuple(x[0] for x in rows)
    waits,events=queue(arrivals,s.service,s.priority)
    finishes=tuple(x[1]+w for x,w in zip(rows,waits))
    elapsed=tuple(f-d.duel_state.gap_ms for f,d in zip(finishes,s.drivers))
    weighted=sum(x*(s.priority_weight if i==s.priority else 1) for i,x in enumerate(elapsed))
    same_lap=plans[0][0] is not None and plans[0][0]==plans[1][0]
    return dict(arrivals=arrivals,waits=waits,finishes=finishes,elapsed=elapsed,score=weighted,
                same_lap=same_lap,queued=any(waits),events=events)

def choose(s):
    choices=validate(s);sc=weather_paths(s);den=sum(w for _,w in sc)
    # Precompute each driver's clean timeline once per candidate and weather.
    cache=[{p:[clean(d,p,path) for path,_ in sc] for p in ps} for d,ps in zip(s.drivers,choices)]
    independent=tuple(min(ps,key=lambda p:sum(w*x[1] for x,(_,w) in zip(cache[i][p],sc)))
                      for i,ps in enumerate(choices))
    scores={};waiting={};queued={}
    for p in product(*choices):
        rows=[combine(s,p,(cache[0][p[0]][i],cache[1][p[1]][i])) for i in range(len(sc))]
        scores[p]=sum(w*x["score"] for x,(_,w) in zip(rows,sc))
        waiting[p]=sum(w*sum(x["waits"]) for x,(_,w) in zip(rows,sc))
        queued[p]=sum(w for x,(_,w) in zip(rows,sc) if x["queued"])
    best=min(scores,key=scores.get)
    return dict(plans=best,baseline=independent,expected_score_ms=scores[best]/den,
                expected_wait_ms=waiting[best]/den,queue_probability=queued[best]/den,
                predicted_gain_ms=(scores[independent]-scores[best])/den)

def reference_clean(d,p,path):
    k,new=p;before=H if k is None else k;initial=d.duel_state.gap_ms
    entry=initial+sum(tyre.lap_cost(d.compound,d.duel_state.own_age+i,path[i]) for i in range(before))
    if k is None:
        return None,entry
    return entry,entry+base.PIT_MS+sum(tyre.lap_cost(new,i-k,path[i]) for i in range(k,H))

def reference_score(s,p,path):
    rows=tuple(reference_clean(d,plan,path) for d,plan in zip(s.drivers,p))
    waits=reference_queue(tuple(x[0] for x in rows),s.service,s.priority)
    finishes=tuple(x[1]+w for x,w in zip(rows,waits))
    score=sum((f-d.duel_state.gap_ms)*(s.priority_weight if i==s.priority else 1)
              for i,(f,d) in enumerate(zip(finishes,s.drivers)))
    return waits,finishes,score

def audit(s,p,path,x,m):
    waits,finishes,score=reference_score(s,p,path)
    m["queue_mismatches"]+=int(x["waits"]!=waits)
    m["accounting_mismatches"]+=int(x["finishes"]!=finishes or x["score"]!=score)
    events=x["events"]
    m["overlaps"]+=sum(a["end"]>b["start"] for a,b in zip(events,events[1:]))
    m["invalid_waits"]+=sum(not 0<=w<=max(s.service) for w in x["waits"])
    m["invalid_plans"]+=int(any(not legal(a,c) for a,c in zip(p,validate(s))))
    m["accounting_mismatches"]+=int(len(events)!=sum(a[0] is not None for a in p))
    for e in events:
        m["accounting_mismatches"]+=int(e["end"]-e["start"]!=s.service[e["driver"]] or e["start"]-e["arrival"]!=e["wait"])

def fixture(gap,ages,wet,priority,manual=(None,None),required=(True,True),service=(3000,3000),weight=1):
    ds=tuple(window.State(duel.Snapshot(offset,age,0,()),"wet" if wet else "medium",(wet,),req,manual=lock)
             for offset,age,req,lock in zip((0,gap),ages,required,manual))
    return Team(ds,service,priority,weight)

def evaluate(config):
    seed=config["seed"];n=config["cases"]
    reg.require(type(seed) is int and 0<=seed<=2**32 and type(n) is int and 1<=n<=48,"budget")
    m=dict(queue_mismatches=0,accounting_mismatches=0,overlaps=0,invalid_waits=0,invalid_plans=0,
           optimum_violations=0,replay_mismatches=0,negative_regret=0)
    grid=[fixture(g,(a,a),wet,priority,weight=2) for g,a,wet,priority in
          product((0,4000),(4,18),(False,True),(0,1))]
    for s in grid:
        choices=validate(s);sc=weather_paths(s);scores={}
        for p in product(*choices):
            scores[p]=0
            for path,w in sc:
                x=result(s,p,path);audit(s,p,path,x,m)
                scores[p]+=w*reference_score(s,p,path)[2]
        c=choose(s)
        m["optimum_violations"]+=int(c["plans"]!=min(scores,key=scores.get) or c["predicted_gain_ms"]<0)
    rng=random.Random(seed);rows=[]
    sums={k:0 for k in ("independent","joint")};waits=dict(sums);regrets=dict(sums);stacks=dict(sums);queues=dict(sums)
    for i in range(n):
        wet=bool(rng.randrange(2))
        s=fixture(rng.randrange(-5000,5001),(rng.randrange(4,21),rng.randrange(4,21)),wet,i%2,
                  manual=(1,1) if i%8==0 else (None,None),required=(True,bool(i%2)),
                  service=(rng.randrange(2000,5001),rng.randrange(2000,5001)),weight=1+i%2)
        c=choose(s);m["replay_mismatches"]+=int(c!=choose(s))
        rate=(100,600,900)[i%3];path=[wet]
        for _ in range(H-1):
            path.append(path[-1] ^ (rng.randrange(1000)<rate))
        path=tuple(path);oracle=min(reference_score(s,p,path)[2] for p in product(*validate(s)))
        row=dict(case=i,weather=path,rate=rate,priority=s.priority,weight=s.priority_weight,service=s.service)
        for policy,p in (("independent",c["baseline"]),("joint",c["plans"])):
            x=result(s,p,path);audit(s,p,path,x,m);regret=x["score"]-oracle
            m["negative_regret"]+=int(regret<0)
            sums[policy]+=x["score"];waits[policy]+=sum(x["waits"]);regrets[policy]+=regret
            stacks[policy]+=int(x["same_lap"]);queues[policy]+=int(x["queued"])
            row[policy]=dict(plans=p,score_ms=x["score"],wait_ms=sum(x["waits"]),regret_ms=regret,
                             same_lap=x["same_lap"],queued=x["queued"])
        rows.append(row)
    return dict(metrics=m,observations=dict(grid_states=len(grid),forecast_paths=8,sampled_cases=n,
        mean_weighted_ms={k:v/n for k,v in sums.items()},mean_wait_ms={k:v/n for k,v in waits.items()},
        mean_regret_ms={k:v/n for k,v in regrets.items()},same_lap_counts=stacks,queue_counts=queues,rows=rows,
        limitations="One shared box, two drivers, at most one service each, common clock and synthetic service durations included in fixed pit loss. Priority never overtakes an earlier arrival. Open-loop weather-weighted joint choice; no physical pit lane, other teams, traffic on track, inventory or game integration. Sample ranking exploratory."))

def spec(c):
    keys=("queue_mismatches","accounting_mismatches","overlaps","invalid_waits","invalid_plans",
          "optimum_violations","replay_mismatches","negative_regret")
    return dict(hypothesis="Joint legal plans minimize expected weighted team elapsed cost with a non-overlapping shared box and independently reconciled waiting and timing.",
                sources=["REF-106","IDEA-041","IDEA-045","IDEA-048"],
                config=dict(seed=20261205,cases=48),criteria={k:c("eq",0) for k in keys},evaluate=evaluate)
