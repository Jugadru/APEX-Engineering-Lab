"""Chronological partial pooling of recorded pit intervals.

Known 2012 holdout is now a development comparison, not a fresh test.
Empirical 80% prediction bands are conditional on another recorded stop.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from . import registry as reg, strategy_historical as h, racecraft_historical_reference as hist
from .racecraft_outline_evidence import git, check

# Frozen order breaks ties toward less specialization.
STRENGTHS=(None,32,8,0)

def fit(rounds,target):
    training=tuple(r for r in sorted(rounds) if r<target and r not in h.HOLDOUT)
    reg.require(bool(training),"past non-holdout training required")
    pooled={};teams={};all_values=[]
    for r in training:
        for _,team,k,_,gap in h.intervals(rounds[r])[0]:
            pooled.setdefault(k,[]).append(gap)
            teams.setdefault((team,k),[]).append(gap)
            all_values.append(gap)
    reg.require(bool(all_values),"empty training")
    return training,pooled,teams,all_values

def distribution(model,team,k,strength):
    reg.require(strength is None or (type(strength) is int and strength in STRENGTHS),"strength")
    _,pooled,teams,all_values=model
    g=pooled.get(k,all_values);t=teams.get((team,k),[])
    weights=Counter()
    if strength is None or not t:
        weights.update(g)
    else:
        # Team mass n/(n+strength); pooled mass strength/(n+strength).
        for v in t:
            weights[v]+=len(g)
        if strength:
            for v in g:
                weights[v]+=strength
    return tuple(sorted(weights.items()))

def quantile_x2(dist,pct):
    reg.require(type(pct) is int and 0<pct<100 and bool(dist),"quantile")
    reg.require(all(type(v) is int and 1<=v<=100 and type(w) is int and w>0 for v,w in dist)
                and all(a[0]<b[0] for a,b in zip(dist,dist[1:])),"distribution")
    total=sum(w for _,w in dist);cumulative=0
    for i,(v,w) in enumerate(dist):
        cumulative+=w
        if 100*cumulative>=pct*total:
            # Midpoint convention only for the median on exact mass boundary.
            if pct==50 and 100*cumulative==pct*total and i+1<len(dist):
                return v+dist[i+1][0]
            return 2*v
    raise AssertionError("unreachable quantile")

def prediction(model,team,k,strength):
    d=distribution(model,team,k,strength)
    return tuple(quantile_x2(d,p) for p in (10,50,90))

def select(rounds,target):
    """Nested rolling validation only within outer training rounds."""
    allowed=tuple(r for r in sorted(rounds) if r<target and r not in h.HOLDOUT)
    folds=allowed[1:];errors={k:0 for k in STRENGTHS};n=0
    for r in folds:
        model=fit(rounds,r)
        for _,team,k,_,gap in h.intervals(rounds[r])[0]:
            n+=1
            for strength in STRENGTHS:
                errors[strength]+=abs(prediction(model,team,k,strength)[1]-2*gap)
    best=min(STRENGTHS,key=errors.get)
    return best,folds,n,tuple(errors[k] for k in STRENGTHS)

def measures(band,actual):
    lo,mid,hi=band
    reg.require(lo<=mid<=hi,"ordered band")
    # 80% interval score, in twice-lap units; penalize misses by 2/alpha=10.
    return abs(mid-actual),int(lo<=actual<=hi),hi-lo,hi-lo+10*max(lo-actual,actual-hi,0)

def benchmark(rounds):
    reg.require(set(rounds)==set(range(1,21)),"complete 2012 calendar")
    old=h.benchmark(rounds)
    names=("pooled","team","refined")
    totals={name:[0,0,0,0] for name in names}
    details=[];per_round=[];count=0
    for target in h.HOLDOUT:
        model=fit(rounds,target);strength,folds,n_inner,inner_errors=select(rounds,target)
        sums={name:[0,0,0,0] for name in names};n=0
        for driver,team,k,prev,gap in h.intervals(rounds[target])[0]:
            n+=1;row=dict(round=target,driver=driver,team=team,stop=k,previous_lap=prev,target_lap=prev+gap)
            for name,s in zip(names,(None,0,strength)):
                band=prediction(model,team,k,s)
                metric=measures(band,2*gap)
                sums[name]=[a+b for a,b in zip(sums[name],metric)]
                row[name]=dict(lower_lap_x2=2*prev+band[0],median_lap_x2=2*prev+band[1],
                               upper_lap_x2=2*prev+band[2])
            details.append(row)
        reg.require(n>0,"empty development fold")
        count+=n
        for name in names:
            totals[name]=[a+b for a,b in zip(totals[name],sums[name])]
        per_round.append(dict(round=target,training_rounds=model[0],inner_validation_rounds=folds,
            inner_observations=n_inner,inner_abs_error_x2=dict(zip(("pooled","32","8","0"),inner_errors)),
            selected_strength=strength,observations=n,metrics=metrics(sums,n)))
    result=metrics(totals,count)
    reg.require(count==old["observations"] and result["pooled"]["mae_laps"]==old["baseline_mae_laps"]
                and result["team"]["mae_laps"]==old["team_mae_laps"],"prior baseline reconciliation")
    return dict(kind="HISTORICAL_DEVELOPMENT_REFINEMENT",status="PASS",observations=count,
        development_rounds=h.HOLDOUT,selection_strengths=STRENGTHS,nominal_coverage=0.8,
        metrics=result,round_results=per_round,predictions=details,
        refined_beats_pooled=result["refined"]["mae_laps"]<result["pooled"]["mae_laps"],
        fresh_holdout="NOT_RUN",promotion="NOT_AUTHORIZED",
        limitations="Previously examined 2012 rounds, conditional on next recorded pit. No censoring model. Empirical quantiles not guaranteed calibrated; coverage and interval score reported, no tuning on outer rounds. No compound, weather, SC or physical calibration. PASS is contract only.")

def metrics(sums,n):
    return {name:dict(mae_laps=v[0]/(2*n),coverage=v[1]/n,mean_width_laps=v[2]/(2*n),
                      interval_score_laps=v[3]/(2*n)) for name,v in sums.items()}

def run(root):
    reg.require(git(root,"rev-parse","HEAD")==hist.F1DB_SHA,"pinned source revision")
    reg.require(not git(root,"status","--porcelain","--untracked-files=all"),"clean source")
    check(root,"LICENSE","4ea99c213c5c0c005ae4e80df8e52169d06896ec")
    rounds={}
    for race,blob in h.PINS.items():
        path=f"src/data/seasons/2012/races/{race}/pit-stops.yml"
        check(root,path,blob)
        rounds[int(race[:2])]=h.parse((root/path).read_text(encoding="utf-8"))
    return dict(source_repo="https://github.com/f1db/f1db",source_sha=hist.F1DB_SHA,source_blobs=h.PINS,
        attribution="F1DB contributors, CC BY 4.0 repository notice; downstream rights not independently established.",
        **benchmark(rounds))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();x=run(a.source)
    reg.publish_once(a.output,x)
    print(json.dumps({k:v for k,v in x.items() if k!="predictions"},sort_keys=True))

if __name__=="__main__":
    main()
