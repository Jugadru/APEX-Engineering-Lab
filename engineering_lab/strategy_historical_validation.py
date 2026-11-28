"""Frozen temporal pit-event hazard benchmark: train 2012, test 2013.

Predict recorded pit event conditional on an observed completed lap.
No weather, compound, future endpoint or causal optimal strategy inference.
"""
import argparse
import hashlib
import json
import math
import random
from collections import Counter
from pathlib import Path
from . import registry as reg, strategy_historical as h, strategy_historical_data as d
from . import racecraft_historical_reference as hist
from .racecraft_outline_evidence import check

MODELS=("M0","M1","M2","M3")
CANDIDATES=("M2","M3")
BINS=(0.,.01,.025,.05,.10,.20,.40,.60,.80,1.)
AGE_PRIOR=40
TRACK_PRIOR=100
TEAM_PRIOR=100
FIRST_VALIDATION=6
BOOTSTRAPS=2000
SEED=20120313
DEVELOPMENT_DIGEST="10701744b33f1f94b67894f96bf3e04f1d25dc4ce6b99ca96c0c1d8c093146e2"

def features(row):
    _,team,track,lap,age,ordinal,_=row
    layout,typ,metres,turns=track
    reg.require(1<=age<=lap<=100 and ordinal>=1,"feature domain")
    # Completed-lap label and retrospective terminal endpoint not inputs.
    a=(min((age-1)//3,19),min(ordinal,4))
    geometry=(typ,metres//1500,turns//5)
    return a,(geometry,a),(team,geometry,a)

def fit(rows):
    counts=[Counter() for _ in range(4)]
    for row in rows:
        y=row[-1]
        reg.require(type(y) is int and y in (0,1),"binary label")
        for c,key in zip(counts,((),)+features(row)):
            c[(key,0)]+=1;c[(key,1)]+=y
    reg.require(counts[0][((),0)]>0,"empty training")
    return tuple(counts)

def smooth(c,key,parent,strength):
    return (c[(key,1)]+strength*parent)/(c[(key,0)]+strength)

def predict(model,row):
    a,g,t=features(row)
    p0=(model[0][((),1)]+1)/(model[0][((),0)]+2)
    p1=smooth(model[1],a,p0,AGE_PRIOR)
    p2=smooth(model[2],g,p1,TRACK_PRIOR)
    p3=smooth(model[3],t,p2,TEAM_PRIOR)
    result=(p0,p1,p2,p3)
    reg.require(all(0<p<1 and math.isfinite(p) for p in result),"probability bounds")
    return result

def fingerprint(model):
    raw=json.dumps([sorted(c.items()) for c in model],separators=(",",":"))
    return hashlib.sha256(raw.encode()).hexdigest()

def loss(p,y):
    return (p-y)**2, -(math.log(p) if y else math.log1p(-p))

def rows_of(data):
    out={};counts=Counter();issues=[]
    for rnd,(results,pits,track) in sorted(data.items()):
        rows,m,bad=d.risk_set(results,pits,track)
        reg.require(bool(rows),"empty race risk set")
        out[rnd]=rows;counts.update(m)
        issues.extend(dict(round=rnd,**x) for x in bad)
    return out,dict(counts),issues

def select(train):
    reg.require(set(train)==set(range(1,21)),"complete development season")
    totals=[0.]*4;folds=[]
    for rnd in range(FIRST_VALIDATION,21):
        model=fit(row for r in range(1,rnd) for row in train[r])
        sums=[0.]*4
        for row in train[rnd]:
            for i,p in enumerate(predict(model,row)):
                sums[i]+=loss(p,row[-1])[1]
        totals=[a+b for a,b in zip(totals,sums)]
        folds.append(dict(round=rnd,training_rounds=list(range(1,rnd)),observations=len(train[rnd]),
                          log_loss=dict(zip(MODELS,[x/len(train[rnd]) for x in sums]))))
    # Select only on 2012 rolling folds; simpler M2 wins ties.
    selected=min(CANDIDATES,key=lambda n:totals[MODELS.index(n)])
    return selected,dict(zip(MODELS,totals)),folds

def bin_index(p):
    return next(i for i in range(len(BINS)-1) if BINS[i]<=p<BINS[i+1])

def summarize(rows,model):
    n=len(rows);reg.require(n>0,"empty evaluation")
    sums=[[0.,0.,0.,0.] for _ in MODELS]
    bins=[[[0,0.,0] for _ in range(len(BINS)-1)] for _ in MODELS]
    for row in rows:
        y=row[-1]
        for i,p in enumerate(predict(model,row)):
            b,ll=loss(p,y);s=sums[i]
            s[0]+=b;s[1]+=ll;s[2]+=p;s[3]+=y
            cell=bins[i][bin_index(p)]
            cell[0]+=1;cell[1]+=p;cell[2]+=y
    metrics={}
    for i,name in enumerate(MODELS):
        b,ll,ps,ys=sums[i]
        cells=[dict(lower=BINS[j],upper=BINS[j+1],n=c[0],
                    mean_probability=c[1]/c[0] if c[0] else None,
                    observed_rate=c[2]/c[0] if c[0] else None) for j,c in enumerate(bins[i])]
        ece=sum(abs(c[1]-c[2]) for c in bins[i])/n
        metrics[name]=dict(brier=b/n,log_loss=ll/n,ece=ece,mean_probability=ps/n,
                           observed_rate=ys/n,reliability=cells)
    return metrics

def bootstrap(round_metrics,selected):
    # Paired race-cluster resampling, weighted by observed laps.
    rng=random.Random(SEED);values={"brier":[],"log_loss":[]}
    rows=list(round_metrics)
    for _ in range(BOOTSTRAPS):
        sample=[rows[rng.randrange(len(rows))] for _ in rows]
        n=sum(r["observations"] for r in sample)
        for metric in values:
            gain=sum(r["observations"]*(r["metrics"]["M1"][metric]-r["metrics"][selected][metric]) for r in sample)/n
            values[metric].append(gain)
    return {k:[sorted(v)[int(.025*BOOTSTRAPS)],sorted(v)[int(.975*BOOTSTRAPS)-1]] for k,v in values.items()}

def gate(metrics,selected,intervals,round_metrics,counts):
    m=metrics[selected]
    tests={
        "beats_M0_brier":m["brier"]<metrics["M0"]["brier"],
        "beats_M0_log_loss":m["log_loss"]<metrics["M0"]["log_loss"],
        "beats_M1_brier":m["brier"]<metrics["M1"]["brier"],
        "beats_M1_log_loss":m["log_loss"]<metrics["M1"]["log_loss"],
        "ece_at_most_0_02":m["ece"]<=.02,
        "ece_not_materially_worse_than_M1":m["ece"]<=metrics["M1"]["ece"]+.005,
        "majority_races_log_loss":sum(r["metrics"][selected]["log_loss"]<r["metrics"]["M1"]["log_loss"] for r in round_metrics)>len(round_metrics)/2,
        "paired_brier_lower_positive":intervals["brier"][0]>0,
        "paired_log_loss_lower_positive":intervals["log_loss"][0]>0,
        "no_quarantined_pits":counts.get("excluded_pits",0)==0,
    }
    return tests,"PASS" if all(tests.values()) else "INCONCLUSIVE"

def evaluate(model,selected,test,counts):
    reg.require(set(test)==set(range(1,20)),"complete reserved season")
    before=fingerprint(model)
    round_metrics=[dict(round=r,observations=len(rows),metrics=summarize(rows,model)) for r,rows in sorted(test.items())]
    metrics=summarize([row for r in sorted(test) for row in test[r]],model)
    intervals=bootstrap(round_metrics,selected)
    criteria,status=gate(metrics,selected,intervals,round_metrics,counts)
    reg.require(before==fingerprint(model),"model mutated during evaluation")
    return dict(status="PASS",scientific_status=status,selected=selected,metrics=metrics,
                round_metrics=round_metrics,paired_95pct_gain_vs_M1=intervals,criteria=criteria,
                model_sha256=before,observations=sum(len(x) for x in test.values()),
                promotion="NOT_AUTHORIZED")

def load_reserved(root,pins):
    reserved=pins["reserved_2013"]
    races=sorted({p.rsplit("/",1)[0] for p in reserved})
    expected={r+"/"+f+".yml" for r in races for f in ("race","race-results","pit-stops")}
    reg.require(len(races)==19 and expected==set(reserved),"complete reserved pins")
    for path,blob in reserved.items():
        check(root,path,blob)
    data={}
    for prefix in races:
        rnd=int(prefix.rsplit("/",1)[1][:2])
        reg.require(rnd not in data,"duplicate round")
        data[rnd]=(d.parse_results((root/(prefix+"/race-results.yml")).read_text(encoding="utf-8")),
                   h.parse((root/(prefix+"/pit-stops.yml")).read_text(encoding="utf-8")),
                   d.parse_track((root/(prefix+"/race.yml")).read_text(encoding="utf-8"),rnd))
    return data

def run(root,pins):
    dev=d.load(root,pins)
    reg.require(d.audit(dev)["row_sha256"]==DEVELOPMENT_DIGEST,"development dataset changed")
    train,train_counts,train_issues=rows_of(dev)
    selected,inner,folds=select(train)
    model=fit(row for r in sorted(train) for row in train[r])
    frozen=fingerprint(model)
    # Reserved payload is first read only after model and choice frozen.
    test,test_counts,test_issues=rows_of(load_reserved(root,pins))
    result=evaluate(model,selected,test,test_counts)
    reg.require(frozen==result["model_sha256"],"frozen model mismatch")
    return dict(kind="TEMPORAL_OBSERVED_PIT_HAZARD",source_sha=hist.F1DB_SHA,
        source_repo="https://github.com/f1db/f1db",attribution="F1DB contributors, CC BY 4.0 repository notice; downstream rights not independently established.",
        training_year=2012,test_year=2013,training_counts=train_counts,test_counts=test_counts,
        training_issues=train_issues,test_issues=test_issues,selection_log_loss_sums=inner,selection_folds=folds,
        limitations="Same source, temporal holdout not independent provider. Observed completed laps only; informative retirement and pit recording possible. Geometry proxy, no weather, tyres, SC, traffic, causal optimal strategy, prospective trial or sporting calibration. 2013 tyre/race domain shift. Cluster intervals exploratory with 19 races, not independent laps. PASS contract separate from scientific gate.",
        **result)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--source",type=Path,required=True);p.add_argument("--pins",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    a=p.parse_args();x=run(a.source,reg.read_json(a.pins))
    reg.publish_once(a.output,x)
    summary={k:v for k,v in x.items() if k not in ("round_metrics","selection_folds")}
    print(json.dumps(summary,sort_keys=True))

if __name__=="__main__":
    main()
