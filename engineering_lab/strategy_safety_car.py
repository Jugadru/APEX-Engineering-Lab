"""Causal Safety Car opportunity policy for a shared-box team.

Synthetic four-lap neutralization and weather paths; not a sporting rule
implementation, race-control system, physical bunching model or VSC.
"""
from itertools import product
from dataclasses import dataclass
import random
from . import registry as reg, strategy_stack as stack, strategy_window as window, strategy_tyre as tyre, strategy_research as base

H=window.H
SC_PIT_MS=12000
SC_LAP_MS=130000
START=100
STAY=600
MODES=("fixed","opportunity")

@dataclass(frozen=True)
class State:
    team:stack.Team
    active:bool

def validate(s):
    reg.require(isinstance(s,State) and type(s.active) is bool,"safety car state")
    return stack.validate(s.team)

def safety_paths(active):
    reg.require(type(active) is bool,"current neutralization")
    out=[]
    for tail in product((False,True),repeat=H-1):
        path=(active,)+tail;weight=1
        for a,b in zip(path,path[1:]):
            rate=STAY if a else START
            weight*=rate if b else 1000-rate
        out.append((path,weight))
    return tuple(out)

def scenarios(s):
    validate(s)
    return tuple((weather,sc,w*v) for weather,w in stack.weather_paths(s.team)
                 for sc,v in safety_paths(s.active))

def pit_cost(sc):
    return SC_PIT_MS if sc else base.PIT_MS

def lap_cost(compound,age,wet,sc):
    free=tyre.lap_cost(compound,age,wet)
    return SC_LAP_MS+(free-90000)//4 if sc else free

def actions(d,p,sc,mode):
    """Each action uses only the current neutralization, not its future duration."""
    chosen=False;rows=[]
    for i,active in enumerate(sc):
        stop=p[0] is not None and not chosen and (i==p[0] or
            (mode=="opportunity" and d.manual is None and d.earliest<=i<p[0] and active))
        rows.append(p[1] if stop else None)
        chosen=chosen or stop
    return tuple(rows)

def timeline(d,p,weather,sc,mode):
    acts=actions(d,p,sc,mode)
    clock=d.duel_state.gap_ms;age=d.duel_state.own_age;compound=d.compound
    arrival=None;actual=window.NONE
    for i,(wet,active,act) in enumerate(zip(weather,sc,acts)):
        if act is not None:
            arrival=clock;clock+=pit_cost(active);compound=act;age=0;actual=(i,act)
        clock+=lap_cost(compound,age,wet,active);age+=1
    return actual,(arrival,clock),acts

def valid_path(path,initial):
    return type(path) is tuple and len(path)==H and all(type(x) is bool for x in path) and path[0]==initial

def outcome(s,p,weather,sc,mode):
    choices=validate(s)
    reg.require(type(p) is tuple and len(p)==2 and all(stack.legal(a,c) for a,c in zip(p,choices)),"team plans")
    reg.require(isinstance(mode,str) and mode in MODES,"policy mode")
    reg.require(valid_path(weather,s.team.drivers[0].prefix[-1]) and valid_path(sc,s.active),"observed paths")
    rows=tuple(timeline(d,a,weather,sc,mode) for d,a in zip(s.team.drivers,p))
    actual=tuple(r[0] for r in rows)
    x=stack.combine(s.team,actual,tuple(r[1] for r in rows))
    return dict(x,actual=actual,actions=tuple(r[2] for r in rows),
                neutral_stops=sum(a[0] is not None and sc[a[0]] for a in actual))

def reference_driver(d,p,weather,sc,mode):
    """Independent resolved stop plus segment sum, no timeline/actions call."""
    k,new=p
    if k is not None and mode=="opportunity" and d.manual is None:
        eligible=[i for i in range(d.earliest,k) if sc[i]]
        k=min(eligible+[k])
    before=H if k is None else k
    initial=d.duel_state.gap_ms
    def cost(compound,age,i):
        raw=tyre.lap_cost(compound,age,weather[i])
        return 130000+(raw-90000)//4 if sc[i] else raw
    arrival=initial+sum(cost(d.compound,d.duel_state.own_age+i,i) for i in range(before))
    if k is None:
        return window.NONE,(None,arrival)
    finish=arrival+(12000 if sc[k] else base.PIT_MS)+sum(cost(new,i-k,i) for i in range(k,H))
    return (k,new),(arrival,finish)

def weighted_score(s,rows,reference=False):
    arrivals=tuple(r[0] for r in rows)
    if reference:
        waits=stack.reference_queue(arrivals,s.team.service,s.team.priority)
    else:
        waits=stack.queue(arrivals,s.team.service,s.team.priority)[0]
    return sum((r[1]+waits[i]-s.team.drivers[i].duel_state.gap_ms)*
               (s.team.priority_weight if i==s.team.priority else 1) for i,r in enumerate(rows))

def search(s,reference=False):
    choices=validate(s);sc=scenarios(s)
    scores={}
    for mode in MODES:
        cache=[]
        for d,ps in zip(s.team.drivers,choices):
            cache.append({p:[(reference_driver(d,p,w,c,mode) if reference else timeline(d,p,w,c,mode))[1]
                             for w,c,_ in sc] for p in ps})
        for p in product(*choices):
            scores[(mode,p)]=sum(weight*weighted_score(s,(a,b),reference)
                for a,b,(_,_,weight) in zip(cache[0][p[0]],cache[1][p[1]],sc))
    return scores,sum(x[2] for x in sc)

def choose(s):
    scores,den=search(s)
    mode,p=min(scores,key=scores.get)
    prior=stack.choose(s.team)["plans"]
    return dict(mode=mode,plans=p,baseline=prior,expected_score_ms=scores[(mode,p)]/den,
                expected_gain_ms=(scores[("fixed",prior)]-scores[(mode,p)])/den)

def audit(s,p,w,c,mode,x,m,prefixes):
    ref=tuple(reference_driver(d,a,w,c,mode) for d,a in zip(s.team.drivers,p))
    actual=tuple(r[0] for r in ref);rows=tuple(r[1] for r in ref)
    waits=stack.reference_queue(tuple(r[0] for r in rows),s.team.service,s.team.priority)
    finish=tuple(r[1]+v for r,v in zip(rows,waits))
    m["timing_mismatches"]+=int(x["actual"]!=actual or x["arrivals"]!=tuple(r[0] for r in rows) or
        x["waits"]!=waits or x["finishes"]!=finish or x["score"]!=weighted_score(s,rows,True))
    m["overlaps"]+=sum(a["end"]>b["start"] for a,b in zip(x["events"],x["events"][1:]))
    choices=validate(s)
    for i,(d,a,acts) in enumerate(zip(s.team.drivers,actual,x["actions"])):
        stops=[(j,v) for j,v in enumerate(acts) if v is not None]
        m["invalid_actions"]+=int(not stack.legal(a,choices[i]) or stops!=([] if a==window.NONE else [a]))
        for j,v in enumerate(acts):
            key=(i,p[i],mode,w[:j+1],c[:j+1])
            m["causality_violations"]+=int(prefixes.setdefault(key,v)!=v)
    m["timing_mismatches"]+=int(x["neutral_stops"]!=sum(a[0] is not None and c[a[0]] for a in actual))

def evaluate(config):
    n=config["cases"];seed=config["seed"]
    reg.require(type(n) is int and 1<=n<=24 and type(seed) is int and 0<=seed<=2**32,"budget")
    m=dict(timing_mismatches=0,overlaps=0,invalid_actions=0,causality_violations=0,
           weight_mismatches=0,optimum_violations=0,replay_mismatches=0,negative_regret=0)
    grid=[State(stack.fixture(g,(a,a),False,0),active) for g,a,active in product((0,4000),(4,18),(False,True))]
    for s in grid:
        paths=scenarios(s)
        m["weight_mismatches"]+=int(sum(w for _,w in safety_paths(s.active))!=1000**(H-1))
        scores,den=search(s);refs,rden=search(s,True);pick=choose(s)
        m["optimum_violations"]+=int(scores!=refs or den!=rden or (pick["mode"],pick["plans"])!=min(refs,key=refs.get) or pick["expected_gain_ms"]<0)
        prefixes={}
        for w,c,_ in paths:
            for mode,p in (("fixed",pick["baseline"]),(pick["mode"],pick["plans"])):
                x=outcome(s,p,w,c,mode);audit(s,p,w,c,mode,x,m,prefixes)
    rng=random.Random(seed);rows=[]
    sums={k:0 for k in ("prior","aware")};waits=dict(sums);regrets=dict(sums);neutral=dict(sums)
    for i in range(n):
        wet=bool(rng.randrange(2))
        s=State(stack.fixture(rng.randrange(-5000,5001),(rng.randrange(4,21),rng.randrange(4,21)),wet,i%2,
                manual=(2,None) if i%6==0 else (None,None),required=(True,bool(i%2)),weight=1+i%2),bool(i%3==0))
        pick=choose(s);m["replay_mismatches"]+=int(pick!=choose(s))
        w=[wet];c=[s.active];rate=(100,600,900)[i%3]
        for _ in range(H-1):
            w.append(w[-1] ^ (rng.randrange(1000)<rate))
            c.append(rng.randrange(1000)<(800 if c[-1] else 200))
        w=tuple(w);c=tuple(c)
        # Hindsight lower bound over all legal fixed plans, not a controller.
        oracle=min(weighted_score(s,tuple(reference_driver(d,a,w,c,"fixed")[1]
                    for d,a in zip(s.team.drivers,p)),True) for p in product(*validate(s)))
        row=dict(case=i,weather=w,safety_car=c,rate=rate,manual=tuple(d.manual for d in s.team.drivers))
        prefixes={}
        for policy,mode,p in (("prior","fixed",pick["baseline"]),("aware",pick["mode"],pick["plans"])):
            x=outcome(s,p,w,c,mode);audit(s,p,w,c,mode,x,m,prefixes)
            regret=x["score"]-oracle;m["negative_regret"]+=int(regret<0)
            sums[policy]+=x["score"];waits[policy]+=sum(x["waits"]);regrets[policy]+=regret;neutral[policy]+=x["neutral_stops"]
            row[policy]=dict(mode=mode,nominal=p,actual=x["actual"],score_ms=x["score"],regret_ms=regret,wait_ms=sum(x["waits"]))
        rows.append(row)
    return dict(metrics=m,observations=dict(grid_states=len(grid),forecast_paths=64,sampled_cases=n,
        mean_weighted_ms={k:v/n for k,v in sums.items()},mean_wait_ms={k:v/n for k,v in waits.items()},
        mean_regret_ms={k:v/n for k,v in regrets.items()},neutral_stops=neutral,rows=rows,
        limitations="Synthetic Safety Car only, independent weather/neutralization priors, four-lap joint nominal plans and causal early-stop trigger. No physical bunching, race-control rules, closed pit lane, safety-car train, temperature, VSC, live sport or calibrated costs. Ranking exploratory; out-of-prior sample."))

def spec(c):
    keys=("timing_mismatches","overlaps","invalid_actions","causality_violations","weight_mismatches",
          "optimum_violations","replay_mismatches","negative_regret")
    return dict(hypothesis="Safety Car opportunity planning preserves legal stops, prefix causality and shared-box accounting, and minimizes exact expected cost over the declared policy class.",
                sources=["REF-106","IDEA-041","IDEA-045","IDEA-048"],
                config=dict(seed=20261206,cases=24),criteria={k:c("eq",0) for k in keys},evaluate=evaluate)
