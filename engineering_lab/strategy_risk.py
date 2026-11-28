"""Exact discrete risk preferences over the existing Safety Car policy class.

Regret is scenario cost minus the hindsight best legal policy cost.
The hindsight oracle is a scoring reference, not an executable controller.
All probabilities and costs are synthetic.
"""
from itertools import product
from fractions import Fraction
import random
from . import registry as reg, strategy_safety_car as sc, strategy_stack as stack

PROFILES=("conservative","balanced","aggressive")
TAIL=5  # one fifth of weighted probability mass

def distribution(values,weights):
    reg.require(type(values) in (tuple,list) and type(weights) in (tuple,list)
                and 1<=len(values)==len(weights)<=64,"distribution")
    reg.require(all(type(v) is int and v>=0 for v in values) and
                all(type(w) is int and w>0 for w in weights),"regret and weight")
    den=sum(weights)
    mean=sum(v*w for v,w in zip(values,weights))
    def tail(reverse):
        left=den;total=0
        for v,w in sorted(zip(values,weights),reverse=reverse):
            take=min(left,TAIL*w)
            total+=take*v;left-=take
            if not left:
                break
        return total
    low=tail(False);high=tail(True)
    return dict(den=den,mean=mean,low=low,high=high,worst=max(values),
                perfect=sum(w for v,w in zip(values,weights) if v==0))

def reference_distribution(values,weights):
    """Integrate the step quantile on fractional intervals, independently."""
    total=sum(weights);cursor=Fraction(0);low=Fraction(0);high=Fraction(0)
    for v,w in sorted(zip(values,weights)):
        end=cursor+Fraction(w,total)
        low+=v*max(Fraction(0),min(end,Fraction(1,5))-cursor)
        high+=v*max(Fraction(0),end-max(cursor,Fraction(4,5)))
        cursor=end
    return dict(den=total,mean=sum(v*w for v,w in zip(values,weights)),
                low=int(low*5*total),high=int(high*5*total),worst=max(values),
                perfect=sum(w for v,w in zip(values,weights) if v==0))

def objective(d,profile):
    reg.require(isinstance(profile,str) and profile in PROFILES,"profile")
    if profile=="conservative":
        return d["mean"]+d["high"]
    if profile=="aggressive":
        return d["mean"]+d["low"]
    return 2*d["mean"]

def matrix(s,reference=False):
    choices=sc.validate(s);scenarios=sc.scenarios(s);rows={}
    for mode in sc.MODES:
        cache=[{p:[(sc.reference_driver(d,p,w,c,mode) if reference else
                    sc.timeline(d,p,w,c,mode))[1] for w,c,_ in scenarios] for p in ps}
               for d,ps in zip(s.team.drivers,choices)]
        for p in product(*choices):
            rows[(mode,p)]=tuple(sc.weighted_score(s,(a,b),reference)
                                 for a,b in zip(cache[0][p[0]],cache[1][p[1]]))
    return rows,tuple(w for _,_,w in scenarios)

def summarize(rows,weights,reference=False):
    oracle=tuple(min(col) for col in zip(*rows.values()))
    stats={}
    for p,costs in rows.items():
        values=tuple(v-o for v,o in zip(costs,oracle))
        stats[p]=(reference_distribution if reference else distribution)(values,weights)
    return stats

def select(stats,profile):
    return min(stats,key=lambda p:objective(stats[p],profile))

def report(d):
    return dict(mean_regret_ms=d["mean"]/d["den"],best_tail_ms=d["low"]/d["den"],
                worst_tail_ms=d["high"]/d["den"],worst_regret_ms=d["worst"],
                optimal_probability=d["perfect"]/d["den"])

def choose(s):
    rows,weights=matrix(s);stats=summarize(rows,weights)
    out={}
    for profile in PROFILES:
        p=select(stats,profile)
        out[profile]=dict(mode=p[0],plans=p[1],**report(stats[p]))
    return out

def evaluate(config):
    n=config["cases"];seed=config["seed"]
    reg.require(type(n) is int and 1<=n<=24 and type(seed) is int and 0<=seed<=2**32,"budget")
    m=dict(distribution_mismatches=0,tail_bounds=0,matrix_mismatches=0,
           optimum_violations=0,balanced_mismatches=0,illegal_actions=0,
           replay_mismatches=0,negative_regret=0)
    grid=[sc.State(stack.fixture(g,(a,a),wet,0),active)
          for g,a,wet,active in ((0,4,False,False),(0,18,True,True),
                                (4000,4,True,False),(4000,18,False,True))]
    for s in grid:
        rows,w=matrix(s);refs,rw=matrix(s,True)
        m["matrix_mismatches"]+=int(rows!=refs or w!=rw)
        stats=summarize(rows,w);expected=summarize(refs,rw,True)
        for p,d in stats.items():
            m["distribution_mismatches"]+=int(d!=expected[p])
            m["tail_bounds"]+=int(not 0<=d["low"]<=d["mean"]<=d["high"]<=d["worst"]*d["den"]
                                   or not 0<=d["perfect"]<=d["den"])
        for profile in PROFILES:
            pick=select(stats,profile)
            m["optimum_violations"]+=int(pick!=select(expected,profile))
        baseline=min(rows,key=lambda p:sum(v*weight for v,weight in zip(rows[p],w)))
        m["balanced_mismatches"]+=int(select(stats,"balanced")!=baseline)
    rng=random.Random(seed);cases=[]
    totals={p:0 for p in PROFILES};regrets=dict(totals);waits=dict(totals);wins=dict(totals)
    disagreements=0
    for i in range(n):
        wet=bool(rng.randrange(2))
        s=sc.State(stack.fixture(rng.randrange(-5000,5001),(rng.randrange(4,21),rng.randrange(4,21)),
             wet,i%2,manual=(2,None) if i%6==0 else (None,None),required=(True,bool(i%2)),weight=1+i%2),bool(i%3==0))
        picks=choose(s);m["replay_mismatches"]+=int(picks!=choose(s))
        disagreements+=int(len({(p["mode"],p["plans"]) for p in picks.values()})>1)
        w=[wet];c=[s.active];rate=(100,600,900)[i%3]
        for _ in range(sc.H-1):
            w.append(w[-1] ^ (rng.randrange(1000)<rate))
            c.append(rng.randrange(1000)<(800 if c[-1] else 200))
        w=tuple(w);c=tuple(c)
        oracle=min(sc.weighted_score(s,tuple(sc.reference_driver(d,a,w,c,"fixed")[1]
                      for d,a in zip(s.team.drivers,p)),True) for p in product(*sc.validate(s)))
        row=dict(case=i,weather=w,safety_car=c,rate=rate)
        choices=sc.validate(s)
        for profile,p in picks.items():
            x=sc.outcome(s,p["plans"],w,c,p["mode"])
            m["illegal_actions"]+=int(any(not stack.legal(a,ps) for a,ps in zip(x["actual"],choices)))
            regret=x["score"]-oracle;m["negative_regret"]+=int(regret<0)
            totals[profile]+=x["score"];regrets[profile]+=regret;waits[profile]+=sum(x["waits"]);wins[profile]+=int(regret==0)
            row[profile]=dict(p,actual=x["actual"],realized_regret_ms=regret,
                              realized_score_ms=x["score"],wait_ms=sum(x["waits"]))
        cases.append(row)
    return dict(metrics=m,observations=dict(grid_states=len(grid),forecast_paths=64,sampled_cases=n,
        profile_disagreement_cases=disagreements,mean_score_ms={p:v/n for p,v in totals.items()},
        mean_regret_ms={p:v/n for p,v in regrets.items()},mean_wait_ms={p:v/n for p,v in waits.items()},
        hindsight_optimal_counts=wins,rows=cases,
        limitations="Synthetic model-conditional probabilities and exact weighted regret tails. Conservative minimizes equal blend of mean and worst fifth; aggressive blends mean and best fifth, not a promise of gains. Balanced matches expected elapsed optimization. Hindsight oracle is a reference only. No calibrated risk, championship points, dynamic risk appetite, physical traffic or sporting integration. Holdout ranking exploratory."))

def spec(c):
    keys=("distribution_mismatches","tail_bounds","matrix_mismatches","optimum_violations",
          "balanced_mismatches","illegal_actions","replay_mismatches","negative_regret")
    return dict(hypothesis="Exact weighted regret tails match an independent quantile integral; risk profiles minimize their declared objective over identical legal policies, with balanced equal to mean-cost choice.",
                sources=["REF-106","IDEA-041","IDEA-045","IDEA-048"],
                config=dict(seed=20261207,cases=24),criteria={k:c("eq",0) for k in keys},evaluate=evaluate)
